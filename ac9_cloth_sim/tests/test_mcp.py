# SPDX-License-Identifier: GPL-3.0-or-later
"""The MCP server without Blender: every tool has a handler, and the stdio protocol works against a fake bridge."""
import ast
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON))
import mcp_schema  # noqa: E402


def handler_names():
    tree = ast.parse((ADDON / 'mcp_bridge.py').read_text(encoding='utf8'))
    table = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                 and any(getattr(t, 'id', None) == 'HANDLERS' for t in n.targets))
    return {k.value: v.id for k, v in zip(table.keys, table.values)}


class SchemaTests(unittest.TestCase):
    def test_every_tool_has_a_handler_and_back(self):
        handlers = handler_names()
        self.assertEqual({t['name'] for t in mcp_schema.TOOLS}, set(handlers))
        defined = {n.name for n in ast.walk(ast.parse((ADDON / 'mcp_bridge.py').read_text(encoding='utf8')))
                   if isinstance(n, ast.FunctionDef)}
        self.assertTrue(set(handlers.values()) <= defined)

    def test_handler_arguments_match_the_schema(self):
        tree = ast.parse((ADDON / 'mcp_bridge.py').read_text(encoding='utf8'))
        functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for tool in mcp_schema.TOOLS:
            function = functions[handler_names()[tool['name']]]
            names = [a.arg for a in function.args.args][1:]                   # without context
            self.assertEqual(set(names), set(tool['inputSchema']['properties']), tool['name'])
            required = set(tool['inputSchema'].get('required', []))
            optional = set(names[len(names) - len(function.args.defaults):])
            self.assertEqual(required, set(names) - optional, tool['name'])

    def test_confirm_list_names_real_operators(self):
        source = ''.join(p.read_text(encoding='utf8') for p in ADDON.glob('*.py'))
        for idname in mcp_schema.CONFIRM:
            self.assertIn(idname.split('.', 1)[1], source, idname)


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.listener = socket.socket()
        self.listener.bind(('127.0.0.1', 0))
        self.listener.listen(2)
        self.seen = []
        threading.Thread(target=self.fake_bridge, daemon=True).start()
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.config = Path(self.directory.name) / 'ac9_mcp.json'
        self.config.write_text(json.dumps({'port': self.listener.getsockname()[1], 'token': 't0k', 'pid': os.getpid()}))
        self.addCleanup(self.listener.close)

    def fake_bridge(self):
        try:
            while True:
                conn, _ = self.listener.accept()
                with conn:
                    request = json.loads(conn.makefile('rb').readline())
                    self.seen.append(request)
                    ok = request['token'] == 't0k' and request['tool'] != 'ac9_simulate'
                    reply = {'id': request['id'], 'ok': ok, **({'result': {'echo': request['arguments']}} if ok else
                                                               {'error': 'refused'})}
                    conn.sendall((json.dumps(reply) + '\n').encode())
        except OSError:
            pass

    def talk(self, messages, config=None):
        env = dict(os.environ, AC9_MCP_CONFIG=str(config or self.config))
        run = subprocess.run([sys.executable, str(ADDON / 'tools' / 'ac9_mcp_server.py')], input=''.join(
            json.dumps(m) + '\n' for m in messages), capture_output=True, text=True, timeout=30, env=env)
        return [json.loads(line) for line in run.stdout.splitlines()]

    def test_initialize_list_and_call(self):
        out = self.talk([
            {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-03-26'}},
            {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call',
             'params': {'name': 'ac9_status', 'arguments': {'x': 1}}},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call', 'params': {'name': 'ac9_simulate', 'arguments': {}}},
            {'jsonrpc': '2.0', 'id': 5, 'method': 'tools/call', 'params': {'name': 'nope', 'arguments': {}}},
            {'jsonrpc': '2.0', 'id': 6, 'method': 'bogus'}])
        by_id = {m['id']: m for m in out}
        self.assertEqual(by_id[1]['result']['protocolVersion'], '2025-03-26')
        self.assertEqual({t['name'] for t in by_id[2]['result']['tools']}, {t['name'] for t in mcp_schema.TOOLS})
        self.assertEqual(json.loads(by_id[3]['result']['content'][0]['text']), {'echo': {'x': 1}})
        self.assertTrue(by_id[4]['result']['isError'])
        self.assertIn('error', by_id[5])
        self.assertEqual(by_id[6]['error']['code'], -32601)
        self.assertEqual(len(out), 6)                                           # the notification got no answer

    def test_no_blender_is_said_plainly(self):
        stale = Path(self.directory.name) / 'stale.json'
        stale.write_text(json.dumps({'port': 1, 'token': 'x', 'pid': 2 ** 22 + 12345}))
        out = self.talk([{'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                          'params': {'name': 'ac9_status', 'arguments': {}}}], config=stale)
        self.assertTrue(out[0]['result']['isError'])
        self.assertIn('No Blender', out[0]['result']['content'][0]['text'])


if __name__ == '__main__':
    unittest.main()
