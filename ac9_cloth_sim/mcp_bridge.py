# SPDX-License-Identifier: GPL-3.0-or-later
"""Local bridge for an MCP client (tools/ac9_mcp_server.py is the stdio server a client starts).

Off by default. It is switched on by the add-on preference "MCP Bridge" or by AC9_MCP=1 in the environment of a
Blender that starts. It listens on 127.0.0.1 only, on a free port, and every request carries a random token; both
are written to <Blender config folder>/ac9_mcp.json (readable by this user only) and the file goes when the bridge
stops. Requests are one JSON line each: {"id", "token", "tool", "arguments"}, answered by {"id", "ok", "result" |
"error"}. A tool runs on Blender's main thread (a timer in a window; serve() in a background Blender), because
operators and scene data are not thread safe.

What a client can do is what the buttons do: the add-on's own operators are called by id with their properties
(ac9_call_operator), and the drawing, seam and placement steps that need the mouse have data-level tools. Nothing
here reaches outside the add-on's operators and the garment's data, and deleting or resetting needs confirm=true."""
import json
import os
import queue
import secrets
import socket
import threading
import time
import traceback
from pathlib import Path

import bpy

from . import mcp_schema

CONFIG_NAME = 'ac9_mcp.json'
MAX_LINE = 1 << 20
_STATE = globals().get('_STATE') or {'server': None, 'queue': queue.Queue(), 'timer': False, 'config': None}


class ToolError(Exception):
    """A refusal or failure to show the client as it is (not a crash)."""


def config_path():
    return Path(bpy.utils.user_resource('CONFIG')) / CONFIG_NAME


def running():
    return _STATE['server'] is not None


# ---------------------------------------------------------------- the socket (a thread; it only moves lines)

def _serve_connection(conn, token, jobs):
    with conn:
        conn.settimeout(None)
        stream = conn.makefile('rwb')
        for line in stream:
            if len(line) > MAX_LINE:
                break
            try:
                request = json.loads(line)
            except ValueError:
                continue
            if not isinstance(request, dict) or not secrets.compare_digest(str(request.get('token', '')), token):
                reply = {'id': request.get('id') if isinstance(request, dict) else None, 'ok': False,
                         'error': 'bad token'}
            else:
                done, slot = threading.Event(), {}
                jobs.put((request, done, slot))
                if done.wait(timeout=float(request.get('timeout', 600))):
                    reply = dict(slot, id=request.get('id'))
                else:
                    reply = {'id': request.get('id'), 'ok': False, 'error': 'timed out waiting for Blender'}
            try:
                stream.write((json.dumps(reply, default=str) + '\n').encode('utf8'))
                stream.flush()
            except OSError:
                break


def _accept_loop(listener, token, jobs):
    while _STATE.get('server') is listener:
        try:
            conn, _ = listener.accept()
        except OSError:
            return
        threading.Thread(target=_serve_connection, args=(conn, token, jobs), daemon=True).start()


def start():
    """Listen and write the config file. Returns the port. A second call changes nothing."""
    if running():
        return _STATE['config']['port']
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(('127.0.0.1', int(os.environ.get('AC9_MCP_PORT', '0'))))
    listener.listen(4)
    config = {'port': listener.getsockname()[1], 'token': secrets.token_hex(16), 'pid': os.getpid(),
              'protocol': mcp_schema.PROTOCOL, 'background': bool(bpy.app.background)}
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf8') as stream:
        json.dump(config, stream)
    os.chmod(path, 0o600)
    _STATE.update(server=listener, config=config)
    threading.Thread(target=_accept_loop, args=(listener, config['token'], _STATE['queue']), daemon=True).start()
    if not bpy.app.background and not _STATE['timer']:
        _STATE['timer'] = True
        bpy.app.timers.register(_tick, first_interval=0.05, persistent=True)
    return config['port']


def stop():
    listener, _STATE['server'] = _STATE['server'], None
    if listener is not None:
        try:
            listener.close()
        except OSError:
            pass
    try:
        config = _STATE.get('config')
        path = config_path()
        if config and path.is_file() and json.loads(path.read_text(encoding='utf8')).get('pid') == config['pid']:
            path.unlink()
    except (OSError, ValueError):
        pass
    _STATE['config'] = None


# ---------------------------------------------------------------- the main thread

def pump(budget=0.05):
    """Run the waiting requests (up to `budget` seconds of starting new ones). Called by the timer, or in a loop."""
    end = time.monotonic() + budget
    while time.monotonic() < end:
        try:
            request, done, slot = _STATE['queue'].get_nowait()
        except queue.Empty:
            return
        try:
            slot.update(ok=True, result=call(request.get('tool'), request.get('arguments') or {}))
        except ToolError as exc:
            slot.update(ok=False, error=str(exc))
        except Exception as exc:                       # noqa: BLE001 - the client gets the reason, Blender goes on
            slot.update(ok=False, error=f'{type(exc).__name__}: {exc}', trace=traceback.format_exc()[-1500:])
        done.set()


def _tick():
    if not running():
        _STATE['timer'] = False
        return None
    pump()
    return 0.05


def serve(seconds=None):
    """Background Blender: serve until stop() (or `seconds` pass). Blocks."""
    start()
    end = None if seconds is None else time.monotonic() + seconds
    try:
        while running() and (end is None or time.monotonic() < end):
            pump()
            time.sleep(0.02)
    finally:
        stop()


def call(tool, arguments):
    handler = HANDLERS.get(tool)
    if handler is None:
        raise ToolError(f'unknown tool {tool!r}')
    try:
        return handler(bpy.context, **arguments)
    except TypeError as exc:
        if 'argument' in str(exc):
            raise ToolError(f'bad arguments for {tool}: {exc}') from exc
        raise


# ---------------------------------------------------------------- helpers

def _context_override():
    """A window, 3D area and region for operators that read them (none in a background Blender)."""
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                region = next((r for r in area.regions if r.type == 'WINDOW'), None)
                if region is not None:
                    return dict(window=window, area=area, region=region)
    return {}


def _modules():
    import importlib
    base = __package__
    return {name: importlib.import_module(f'{base}.{name}') for name in
            ('store', 'pattern_view', 'placement', 'dress', 'core.spec', 'core.draft')}


def _spec(context):
    """A copy: store.get() hands out its cache, and write() checks the saved document against that cache."""
    import copy
    spec = _modules()['store'].get(context)[0]
    return copy.deepcopy(spec) if spec is not None else None


def _need(value, what):
    if value is None:
        raise ToolError(what)
    return value


def _piece(spec, name):
    for piece in spec['pieces']:
        if piece['name'] == name:
            return piece
    raise ToolError(f'no piece named {name!r} (pieces: {[p["name"] for p in spec["pieces"]]})')


def _operator_classes():
    return {cls.bl_idname: cls for cls in bpy.types.Operator.__subclasses__()
            if str(getattr(cls, 'bl_idname', '')).startswith('ac9_cloth_sim.')}


def _operator_ids():
    return sorted(f'ac9_cloth_sim.{name}' for name in dir(bpy.ops.ac9_cloth_sim))


def _op(idname):
    if not idname.startswith('ac9_cloth_sim.') or idname not in _operator_ids():
        raise ToolError(f'no operator {idname!r} (see ac9_list_operators)')
    return getattr(bpy.ops.ac9_cloth_sim, idname.split('.', 1)[1])


def _interactive(idname):
    cls = _operator_classes().get(idname)
    return bool(cls is not None and hasattr(cls, 'modal') and idname != 'ac9_cloth_sim.dress')


def _property(prop):
    out = {'name': prop.identifier, 'type': prop.type, 'description': prop.description[:200]}
    if prop.type == 'ENUM':
        out['choices'] = [item.identifier for item in prop.enum_items]
    if prop.type in ('BOOLEAN', 'INT', 'FLOAT', 'STRING', 'ENUM') and not getattr(prop, 'is_array', False):
        try:
            out['default'] = prop.default
        except (TypeError, AttributeError):
            pass
    elif getattr(prop, 'is_array', False):
        out['default'] = list(prop.default_array)
    return out


def _describe(idname):
    rna = _op(idname).get_rna_type()
    props = [_property(p) for p in rna.properties if p.identifier != 'rna_type' and not p.is_hidden]
    return {'id': idname, 'label': rna.name, 'description': rna.description,
            'interactive': _interactive(idname), 'properties': props}


def _status_line(context):
    props = context.scene.ac9_cloth_sim
    try:
        from . import messages
        return messages.render(messages.current_message(props))
    except Exception:                                   # noqa: BLE001 - the raw property is still an answer
        return str(getattr(props, 'dress_status', ''))


def _garment_shape(context):
    import numpy as np
    dress = _modules()['dress']
    spec = _spec(context)
    garment = dress.garment(spec) if spec is not None else None
    if garment is None:
        return None
    count = len(garment.data.vertices)
    co = np.empty(count * 3)
    garment.data.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    return garment, co


# ---------------------------------------------------------------- tools

def tool_status(context):
    M = _modules()
    S = M['core.spec']
    spec = _spec(context)
    props = context.scene.ac9_cloth_sim
    out = {'scene': context.scene.name, 'file': bpy.data.filepath or None,
           'avatar': props.body.name if props.body else None, 'garment': None,
           'simulation': {'running': bool(M['dress'].AC9_OT_SimDress.running()), 'status': _status_line(context)},
           'blender': {'version': bpy.app.version_string, 'background': bool(bpy.app.background)}}
    if spec is None:
        return out
    placed = spec.get('placement', {})
    pieces = []
    for piece in spec['pieces']:
        xs = [p[0] for e in piece['edges'] for p in e['pts']]
        ys = [p[1] for e in piece['edges'] for p in e['pts']]
        pieces.append({'name': piece['name'], 'enabled': piece.get('enabled', True), 'role': piece.get('role'),
                       'fabric': piece.get('fabric', ''), 'edges': [e['id'] for e in piece['edges']],
                       'bbox_mm': [min(xs), min(ys), max(xs), max(ys)] if xs else None,
                       'placed': piece['name'] in placed,
                       'placement': placed.get(piece['name'])})
    out['garment'] = {'name': spec.get('name'), 'pieces': pieces,
                      'seams': [{'id': s['id'], 'a': s['a'], 'b': s['b'], 'enabled': s.get('enabled', True)}
                                for s in spec.get('seams', [])],
                      'guides': {k: {'r_mm': round(float(g['r']), 1), 'h0_mm': round(float(g['h0']), 1),
                                     'h1_mm': round(float(g['h1']), 1)}
                                 for k, g in (spec.get('guides') or {}).items()},
                      'flat_pieces': sum(1 for p in placed.values() if S.is_flat(p))}
    return out


def tool_list_operators(context, filter='', include_interactive=False):
    needle = filter.lower()
    rows = []
    for idname in _operator_ids():
        interactive = _interactive(idname)
        if interactive and not include_interactive:
            continue
        rna = _op(idname).get_rna_type()
        if needle and needle not in f'{idname} {rna.name} {rna.description}'.lower():
            continue
        rows.append({'id': idname, 'label': rna.name, 'description': rna.description[:160],
                     'interactive': interactive,
                     'properties': [p.identifier for p in rna.properties
                                    if p.identifier != 'rna_type' and not p.is_hidden]})
    return {'count': len(rows), 'operators': rows}


def tool_describe_operator(context, id):
    out = _describe(id)
    override = _context_override()
    try:
        with context.temp_override(**override):
            out['can_run_now'] = bool(_op(id).poll())
    except Exception as exc:                            # noqa: BLE001
        out['can_run_now'] = False
        out['poll_error'] = str(exc)[:200]
    return out


def tool_call_operator(context, id, properties=None, confirm=False):
    operator = _op(id)
    if _interactive(id):
        raise ToolError(f'{id} is driven by the mouse; use the data tools (ac9_add_piece, ac9_add_seam, '
                        f'ac9_place_piece) or another operator')
    if id in mcp_schema.CONFIRM and not confirm:
        raise ToolError(f'{id} deletes or resets: call again with confirm=true if that is what is wanted')
    override = _context_override()
    with context.temp_override(**override):
        if not operator.poll():
            raise ToolError(f'{id} cannot run now (poll failed); see ac9_describe_operator for what it needs')
        try:
            ended = operator('EXEC_DEFAULT', **(properties or {}))
        except TypeError as exc:
            raise ToolError(f'bad properties for {id}: {exc}') from exc
        except RuntimeError as exc:
            raise ToolError(str(exc).strip()) from exc
    return {'ended': sorted(ended), 'status': _status_line(context)}


def _write(context, spec, new=()):
    """Save, then bring the piece objects and the lists in line (the order the drafting tools use)."""
    M = _modules()
    store = M['store']
    store.write(context, spec)
    saved, outlines = store.get(context)
    if new:
        M['pattern_view'].update_pieces(context, saved, outlines, list(new))
    else:
        M['pattern_view'].rebuild(context, saved, outlines)
    store.refresh(context, saved)


def tool_add_piece(context, name, points_mm, garment='Garment', fabric=''):
    M = _modules()
    S, D = M['core.spec'], M['core.draft']
    spec = _spec(context)
    created = spec is None
    if created:
        spec = S.new_spec(garment)
    try:
        actual = D.add_polygon(spec, points_mm, name=name, fabric=fabric)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc
    if created:
        M['store'].new_text(context, spec['name'])
    _write(context, spec, new=[actual])
    return {'piece': actual, 'edges': [e['id'] for e in _piece(_spec(context), actual)['edges']],
            'garment_created': created}


def tool_add_seam(context, piece_a, edge_a, piece_b, edge_b, reverse=False):
    spec = _need(_spec(context), 'no garment yet: add a piece first')
    sides = []
    for name, edge in ((piece_a, edge_a), (piece_b, edge_b)):
        piece = _piece(spec, name)
        if edge not in [e['id'] for e in piece['edges']]:
            raise ToolError(f'{name} has no edge {edge!r} (edges: {[e["id"] for e in piece["edges"]]})')
        sides.append((name, edge))
    taken = {s['id'] for s in spec['seams']}
    number = len(taken) + 1
    while f's{number}' in taken:
        number += 1
    (pa, ea), (pb, eb) = sides
    spec['seams'].append({
        'id': f's{number}', 'enabled': True, 'check': '',
        'a': {'piece': pa, 'from': [ea, 0.0], 'to': [ea, 1.0], 'dir': 1},
        'b': ({'piece': pb, 'from': [eb, 0.0], 'to': [eb, 1.0], 'dir': 1} if reverse else
              {'piece': pb, 'from': [eb, 1.0], 'to': [eb, 0.0], 'dir': -1})})
    _write(context, spec)
    return {'seam': f's{number}'}


def tool_detect_guides(context):
    result = tool_call_operator(context, 'ac9_cloth_sim.detect_guides')
    guides = (_spec(context) or {}).get('guides') or {}
    return dict(result, guides=sorted(guides))


def tool_place_piece(context, piece, guide, theta=90.0, h=None, origin_mm=None):
    M = _modules()
    S = M['core.spec']
    spec = _need(_spec(context), 'no garment yet: add a piece first')
    chosen = _piece(spec, piece)
    xs = [p[0] for e in chosen['edges'] for p in e['pts']]
    ys = [p[1] for e in chosen['edges'] for p in e['pts']]
    center = [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2]
    if guide == 'flat':
        if origin_mm is None:
            raise ToolError('flat placement needs origin_mm [x, y, z]')
        entry = {'guide': S.FLAT, 'flat': {'o': [float(v) for v in origin_mm], 'R': [[1, 0, 0], [0, 1, 0], [0, 0, 1]]},
                 'anchor': center}
    else:
        guides = spec.get('guides') or {}
        if guide not in guides:
            raise ToolError(f'no guide {guide!r} (guides: {sorted(guides)}); add the avatar and run ac9_detect_guides')
        g = guides[guide]
        if h is None:
            h = (float(g['h0']) + float(g['h1'])) / 2
        entry = {'guide': guide, 'theta': float(theta), 'h': float(h), 'anchor': center}
    spec.setdefault('placement', {})[piece] = entry
    _write(context, spec)
    M['placement'].rebuild_placement(context, _spec(context), [piece])
    return {'piece': piece, 'placement': entry}


def tool_simulate(context, mode='LIVE'):
    dress = _modules()['dress']
    if dress.AC9_OT_SimDress.running():
        raise ToolError('a simulation is already running (ac9_simulate_status, ac9_simulate_stop)')
    override = _context_override()
    with context.temp_override(**override):
        if not bpy.ops.ac9_cloth_sim.dress.poll():
            raise ToolError('Simulate cannot run now: the garment needs placed pieces (ac9_status shows which)')
        try:
            ended = bpy.ops.ac9_cloth_sim.dress('EXEC_DEFAULT' if bpy.app.background else 'INVOKE_DEFAULT', mode=mode)
        except RuntimeError as exc:
            raise ToolError(str(exc).strip()) from exc
    return dict(tool_simulate_status(context), ended=sorted(ended))


def tool_simulate_status(context):
    dress = _modules()['dress']
    out = {'running': bool(dress.AC9_OT_SimDress.running()), 'status': _status_line(context)}
    shape = _garment_shape(context)
    if shape is not None:
        import numpy as np
        co = shape[1]
        out['garment'] = {'vertices': int(len(co)), 'finite': bool(np.isfinite(co).all()),
                          'bbox_min_m': [round(float(v), 4) for v in co.min(axis=0)],
                          'bbox_max_m': [round(float(v), 4) for v in co.max(axis=0)]}
    return out


def tool_simulate_stop(context):
    dress = _modules()['dress']
    if not dress.AC9_OT_SimDress.running():
        return {'stopped': False, 'reason': 'nothing is running'}
    dress.AC9_OT_SimDress.request_stop(context)
    return {'stopped': True}


def tool_save_garment_mesh(context, path):
    target = Path(path)
    if not target.is_absolute() or target.suffix.lower() != '.obj':
        raise ToolError('path must be an absolute path ending in .obj')
    shape = _need(_garment_shape(context), 'no dressed garment yet: run the simulation first')
    garment, local = shape
    matrix = garment.matrix_world
    mesh = garment.data
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'w', encoding='utf8') as stream:
        stream.write(f'# AC9 garment {garment.name}\n')
        for vertex in mesh.vertices:
            x, y, z = matrix @ vertex.co
            stream.write(f'v {x:.6f} {y:.6f} {z:.6f}\n')
        for polygon in mesh.polygons:
            stream.write('f ' + ' '.join(str(i + 1) for i in polygon.vertices) + '\n')
    return {'path': str(target), 'vertices': len(mesh.vertices), 'faces': len(mesh.polygons)}


HANDLERS = {
    'ac9_status': tool_status, 'ac9_list_operators': tool_list_operators,
    'ac9_describe_operator': tool_describe_operator, 'ac9_call_operator': tool_call_operator,
    'ac9_add_piece': tool_add_piece, 'ac9_add_seam': tool_add_seam, 'ac9_detect_guides': tool_detect_guides,
    'ac9_place_piece': tool_place_piece, 'ac9_simulate': tool_simulate,
    'ac9_simulate_status': tool_simulate_status, 'ac9_simulate_stop': tool_simulate_stop,
    'ac9_save_garment_mesh': tool_save_garment_mesh,
}


def _autostart():
    """Once Blender is up: the preference (on this computer, not per file) switches the bridge on."""
    try:
        prefs = bpy.context.preferences.addons[__package__].preferences
        if prefs.mcp_bridge and not running():
            start()
    except (KeyError, AttributeError, OSError) as exc:
        print('AC9 MCP bridge could not start:', exc)
    return None


def register():
    if os.environ.get('AC9_MCP') == '1':
        try:
            start()
        except OSError as exc:
            print('AC9 MCP bridge could not start:', exc)
    elif not bpy.app.background:
        bpy.app.timers.register(_autostart, first_interval=1.0, persistent=True)


def unregister():
    stop()
