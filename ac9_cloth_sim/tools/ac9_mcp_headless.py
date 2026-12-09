# SPDX-License-Identifier: GPL-3.0-or-later
"""Serve the MCP bridge from a background Blender (no window):

    blender -b --python ac9_cloth_sim/tools/ac9_mcp_headless.py [-- <seconds>]

The add-on must be installed and enabled. Runs until stopped (Ctrl+C) or the given number of seconds."""
import importlib
import sys

import bpy

seconds = float(sys.argv[sys.argv.index('--') + 1]) if '--' in sys.argv else None
module = next(a.module for a in bpy.context.preferences.addons if a.module.endswith('.ac9_cloth_sim'))
bridge = importlib.import_module(f'{module}.mcp_bridge')
bpy.ops.wm.read_homefile(use_empty=True)
print('AC9 MCP bridge on port', bridge.start(), flush=True)
bridge.serve(seconds)
