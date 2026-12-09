# SPDX-License-Identifier: GPL-3.0-or-later
"""End to end on a real GPU: the installed extension sews a two-piece tube skirt on the bundled avatar.

    blender -b --python-exit-code 1 --python ac9_cloth_sim/tests/linux_smoke.py -- <out dir>
    blender --python ac9_cloth_sim/tests/linux_smoke.py -- <out dir>        # a window: Simulate / Stop, twice

Background mode runs the staged sew-and-drape (mode START). With a window it presses Simulate (mode LIVE, the
long-running solver session), watches the cloth move, stops it, presses it again and quits by itself.

The extension must be installed and enabled in the Blender user folder this run reads (set BLENDER_USER_RESOURCES to
a scratch folder to leave your own settings alone). Writes <out dir>/skirt.blend and <out dir>/result.json."""
import importlib
import json
import os
import sys
import time
from pathlib import Path

import bpy
import numpy as np

OUT = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
MODULE = next(a.module for a in bpy.context.preferences.addons if a.module.endswith('.ac9_cloth_sim'))


def module(name):
    return importlib.import_module(f'{MODULE}.{name}')


store, PV, S, D, dress = (module(n) for n in ('store', 'pattern_view', 'core.spec', 'core.draft', 'dress'))

if bpy.app.background:
    bpy.ops.wm.read_homefile(use_empty=True)
else:
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'skirt.blend'))
assert bpy.ops.ac9_cloth_sim.add_avatar() == {'FINISHED'}
ctx = bpy.context
spec = S.new_spec('Skirt')
front = D.add_polygon(spec, [[0, 0], [400, 0], [400, 450], [0, 450]], name='Front')
back = D.add_polygon(spec, [[500, 0], [900, 0], [900, 450], [500, 450]], name='Back')
store.new_text(ctx, spec['name'])
store.put(ctx, spec)
PV.rebuild(ctx, *store.get(ctx))
assert bpy.ops.ac9_cloth_sim.detect_guides() == {'FINISHED'}
spec = store.get(ctx)[0]
torso = spec['guides']['torso']
width, height = 400, 450      # mm
for sid, a, b in (('s1', front, back), ('s2', back, front)):
    spec['seams'].append({'id': sid, 'enabled': True, 'check': '',
                          'a': {'piece': a, 'from': ['E2', 0.0], 'to': ['E2', 1.0], 'dir': 1},
                          'b': {'piece': b, 'from': ['E4', 1.0], 'to': ['E4', 0.0], 'dir': -1}})
waist = 0.3 * torso['h1']
for name, theta, x in ((front, 90.0, 200.0), (back, -90.0, 700.0)):
    spec.setdefault('placement', {})[name] = {'guide': 'torso', 'theta': theta, 'h': waist - height / 2,
                                              'anchor': [x, height / 2]}
store.put(ctx, spec)
PV.rebuild(ctx, *store.get(ctx))
# the adjusted 3D shapes, made as the Place tool makes them
print('SMOKE placed:', module('placement').rebuild_placement(ctx, store.get(ctx)[0], [front, back]), flush=True)


def vertices():
    garment = dress.garment(store.get(ctx)[0])
    if garment is None:
        return None
    out = np.empty(len(garment.data.vertices) * 3)
    garment.data.vertices.foreach_get('co', out)
    return out.reshape(-1, 3)


print('SMOKE torso radius', torso['r'], 'h', torso['h0'], torso['h1'], flush=True)
print('SMOKE solver python:', dress.newton_python(ctx), flush=True)


def shape_report():
    shape = vertices()
    out = {'vertices': 0 if shape is None else len(shape)}
    if shape is not None:
        out.update(finite=bool(np.isfinite(shape).all()), z_min=float(shape[:, 2].min()),
                   z_max=float(shape[:, 2].max()), x_span=float(np.ptp(shape[:, 0])),
                   y_span=float(np.ptp(shape[:, 1])))
    return out


def finish(report):
    bpy.ops.wm.save_mainfile()
    (OUT / 'result.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('SMOKE', 'OK' if report['passed'] else 'FAILED', report, flush=True)


def staged():
    started = time.time()
    result = bpy.ops.ac9_cloth_sim.dress(mode='START')
    report = {'operator': sorted(result), 'seconds': round(time.time() - started, 1), **shape_report()}
    report['passed'] = result == {'FINISHED'} and bool(report.get('finite')) and report['vertices'] > 100
    finish(report)
    if not report['passed']:
        raise SystemExit(1)


def live():
    """Press Simulate, wait, press it again; two rounds. Driven by a timer so the window keeps drawing."""
    window = bpy.context.window_manager.windows[0]
    area = max((a for a in window.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width * a.height)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    running = dress.AC9_OT_SimDress.running
    report = {'rounds': [], 'passed': False}
    state = {'step': 'press', 't': time.time(), 'last': None, 'moves': 0, 'first': None}
    deadline = time.time() + 270

    def press():
        with bpy.context.temp_override(window=window, area=area, region=region):
            return sorted(bpy.ops.ac9_cloth_sim.dress('INVOKE_DEFAULT', mode='LIVE'))

    def quit_now(code):
        finish(report)
        sys.stdout.flush()
        dress.standby_end()
        if code:
            os._exit(code)
        bpy.ops.wm.quit_blender()

    def tick():
        try:
            if time.time() > deadline:
                report['error'] = 'watchdog: ' + state['step']
                quit_now(2)
                return None
            now = time.time()
            if state['step'] == 'press':
                state.update(step='run', t=now, last=None, moves=0, first=None, result=press())
            elif state['step'] == 'run':
                shape = vertices()
                if shape is not None and state['last'] is not None and len(shape) == len(state['last']):
                    if np.abs(shape - state['last']).max() > 1e-5:
                        state['moves'] += 1
                        state['first'] = state['first'] or round(now - state['t'], 1)
                state['last'] = shape
                if os.environ.get('AC9_SMOKE_CRASH') and state['moves'] > 3:
                    # a Blender that dies mid-run: the caller then looks for solver processes left behind
                    print('SMOKE crashing now', os.getpid(), flush=True)
                    os.kill(os.getpid(), 9)
                # long enough to see updates; a first press also builds the GPU programs
                if (state['first'] and now - state['t'] > state['first'] + 15) or not running():
                    if not report['rounds']:
                        bpy.ops.screen.screenshot(filepath=str(OUT / 'window.png'))
                    state.update(step='stop', was_running=running())
                    if running():
                        press()
                    state['t'] = now
            elif state['step'] == 'stop' and not running() and now - state['t'] > 2:
                report['rounds'].append({'press': state['result'], 'first_update_s': state['first'],
                                         'updates': state['moves'], 'ran_until_stopped': state['was_running'],
                                         'status': ctx.scene.ac9_cloth_sim.dress_status, **shape_report()})
                if len(report['rounds']) == 2:
                    report['passed'] = all(r['ran_until_stopped'] and r['updates'] > 3 and r.get('finite')
                                           for r in report['rounds'])
                    quit_now(0 if report['passed'] else 1)
                    return None
                state['step'] = 'press'
            return 0.5
        except Exception:                                  # noqa: BLE001 - a hung window is worse than a failure
            import traceback
            report['error'] = traceback.format_exc()[-1500:]
            quit_now(1)
            return None

    bpy.app.timers.register(tick, first_interval=3.0)


if bpy.app.background:
    staged()
else:
    live()
