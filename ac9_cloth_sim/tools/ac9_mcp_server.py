#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""MCP server (stdio) for AC9 Cloth Sim. Plain Python 3, no packages.

Register it with an MCP client, for example Claude Code:

    claude mcp add ac9 -- python3 /path/to/ac9_cloth_sim/tools/ac9_mcp_server.py

It does not start Blender. It talks to the bridge inside a running Blender (add-on preference "MCP Bridge", or
AC9_MCP=1 in the environment of that Blender; mcp_bridge.py says how the two find each other). Environment:
AC9_MCP_CONFIG = the bridge's ac9_mcp.json when it is not in the Blender config folder."""
import glob
import json
import os
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mcp_schema  # noqa: E402  (plain module: no Blender needed)

NAME, VERSION = 'ac9-cloth-sim', '0.1'
LATEST = '2025-06-18'


def candidates():
    if os.environ.get('AC9_MCP_CONFIG'):
        return [os.environ['AC9_MCP_CONFIG']]
    roots = [os.environ['BLENDER_USER_RESOURCES']] if os.environ.get('BLENDER_USER_RESOURCES') else []
    roots += glob.glob(os.path.expanduser('~/.config/blender/*'))
    found = [os.path.join(r, 'config', 'ac9_mcp.json') for r in roots] + \
            [os.path.join(r, 'ac9_mcp.json') for r in roots]
    return sorted((p for p in found if os.path.isfile(p)), key=os.path.getmtime, reverse=True)


def read_config():
    for path in candidates():
        try:
            config = json.load(open(path, encoding='utf8'))
            os.kill(int(config['pid']), 0)           # the file of a Blender that is gone is not an answer
            return config
        except (OSError, ValueError, KeyError):
            continue
    return None


def ask_blender(tool, arguments, timeout=600):
    config = read_config()
    if config is None:
        raise RuntimeError('No Blender with the AC9 bridge is running. Start Blender with AC9_MCP=1 in its '
                           'environment, or turn on "MCP Bridge" in the add-on preferences.')
    request = {'id': 1, 'token': config['token'], 'tool': tool, 'arguments': arguments, 'timeout': timeout}
    with socket.create_connection(('127.0.0.1', int(config['port'])), timeout=10) as connection:
        connection.settimeout(timeout + 5)
        connection.sendall((json.dumps(request) + '\n').encode('utf8'))
        line = connection.makefile('rb').readline()
    if not line:
        raise RuntimeError('Blender closed the connection')
    reply = json.loads(line)
    if not reply.get('ok'):
        raise RuntimeError(reply.get('error', 'failed'))
    return reply['result']


def respond(request_id, result=None, error=None):
    message = {'jsonrpc': '2.0', 'id': request_id}
    message.update(error=error) if error else message.update(result=result)
    sys.stdout.write(json.dumps(message, ensure_ascii=False) + '\n')
    sys.stdout.flush()


def handle(message):
    method, request_id, params = message.get('method'), message.get('id'), message.get('params') or {}
    if request_id is None:
        return                                       # a notification (initialized, cancelled ...)
    if method == 'initialize':
        asked = params.get('protocolVersion')
        respond(request_id, {'protocolVersion': asked or LATEST, 'capabilities': {'tools': {}},
                             'serverInfo': {'name': NAME, 'version': VERSION}})
    elif method == 'ping':
        respond(request_id, {})
    elif method == 'tools/list':
        respond(request_id, {'tools': mcp_schema.TOOLS})
    elif method == 'tools/call':
        name, arguments = params.get('name'), params.get('arguments') or {}
        if name not in {t['name'] for t in mcp_schema.TOOLS}:
            respond(request_id, error={'code': -32602, 'message': f'unknown tool {name}'})
            return
        try:
            result = ask_blender(name, arguments)
            respond(request_id, {'content': [{'type': 'text', 'text': json.dumps(result, ensure_ascii=False, indent=1)}]})
        except (OSError, RuntimeError, ValueError) as exc:
            respond(request_id, {'content': [{'type': 'text', 'text': str(exc)}], 'isError': True})
    else:
        respond(request_id, error={'code': -32601, 'message': f'method not found: {method}'})


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            handle(json.loads(line))
        except ValueError:
            respond(None, error={'code': -32700, 'message': 'parse error'})


if __name__ == '__main__':
    main()
