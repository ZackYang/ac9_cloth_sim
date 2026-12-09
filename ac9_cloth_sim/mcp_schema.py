# SPDX-License-Identifier: GPL-3.0-or-later
"""The tools the MCP server offers: names, descriptions and JSON schemas. Plain Python (no Blender): the stdio
server (tools/ac9_mcp_server.py) lists them and the bridge inside Blender (mcp_bridge.py) runs them, so the two
cannot drift apart. tests/test_mcp_schema.py checks that every tool has a handler."""

PROTOCOL = 1

_STR = {'type': 'string'}
_NUM = {'type': 'number'}
_POINT = {'type': 'array', 'items': _NUM, 'minItems': 2, 'maxItems': 2}


def _tool(name, description, properties=None, required=(), **extra):
    schema = {'type': 'object', 'properties': properties or {}, 'additionalProperties': False}
    if required:
        schema['required'] = list(required)
    return dict(name=name, description=description, inputSchema=schema, **extra)


TOOLS = [
    _tool('ac9_status',
          'The garment being worked on: pieces, seams, placement, the guides of the body, the avatar, whether a '
          'simulation is running and the last status line. Read this first and after every change.'),
    _tool('ac9_list_operators',
          'List the add-on\'s Blender operators (ac9_cloth_sim.*) with their label, tooltip, properties and whether '
          'they need the mouse (interactive: cannot be called, use the data tools instead). Every button of the '
          'add-on is one of these.',
          {'filter': dict(_STR, description='Only operators whose id, label or tooltip contains this text'),
           'include_interactive': {'type': 'boolean', 'description': 'Also list the mouse-driven ones (default false)'}}),
    _tool('ac9_describe_operator', 'One operator in full: tooltip, every property with type, default and choices, '
          'and whether it can run in the current state (poll).',
          {'id': dict(_STR, description="e.g. 'ac9_cloth_sim.add_avatar'")}, ['id']),
    _tool('ac9_call_operator',
          'Run one operator by id with the given properties, as its button does (EXEC_DEFAULT). Mouse-driven '
          'operators are refused. Operators that delete or reset need confirm=true. Returns what the operator '
          'ended with and the status line.',
          {'id': dict(_STR, description="e.g. 'ac9_cloth_sim.add_avatar'"),
           'properties': {'type': 'object', 'description': 'Operator properties by name'},
           'confirm': {'type': 'boolean', 'description': 'Needed for operators that delete or reset'}}, ['id']),
    _tool('ac9_add_piece',
          'Add a straight-edged pattern piece from corner points in millimeters (pattern plane, any winding). '
          'Creates the garment first when there is none. Edges are named E1, E2, ... in point order, E1 from the '
          'first point to the second.',
          {'name': _STR, 'points_mm': {'type': 'array', 'items': _POINT, 'minItems': 3},
           'garment': dict(_STR, description='Name for a new garment (only used when there is none yet)'),
           'fabric': _STR}, ['name', 'points_mm']),
    _tool('ac9_add_seam',
          'Sew one whole edge of a piece to one whole edge of another (or the same) piece. Set reverse=true when the '
          'two edges run the same way, false (default) when they run opposite ways, as the side seams of a tube do.',
          {'piece_a': _STR, 'edge_a': dict(_STR, description="e.g. 'E2'"), 'piece_b': _STR, 'edge_b': _STR,
           'reverse': {'type': 'boolean'}}, ['piece_a', 'edge_a', 'piece_b', 'edge_b']),
    _tool('ac9_detect_guides', 'Measure the avatar and make the placement guides (torso, neck, arms, legs). '
          'Needed before placing a piece round the body. Add the avatar first (ac9_cloth_sim.add_avatar).'),
    _tool('ac9_place_piece',
          'Place a piece round a guide of the body, or lay it flat. guide is torso, neck, arm_L, arm_R, leg_L or '
          'leg_R (theta degrees round the guide: 90 front, -90 back; h mm along it, see ac9_status for each '
          'guide\'s range), or "flat" (origin_mm: [x, y, z] of the piece center).',
          {'piece': _STR, 'guide': _STR, 'theta': _NUM, 'h': _NUM,
           'origin_mm': {'type': 'array', 'items': _NUM, 'minItems': 3, 'maxItems': 3}}, ['piece', 'guide']),
    _tool('ac9_simulate',
          'Start the simulation (the Simulate button). In a Blender window it runs until ac9_simulate_stop and '
          'returns at once; follow it with ac9_simulate_status. In a background Blender it runs the staged '
          'sew-and-drape to the end and returns the result. Starting uses the GPU.',
          {'mode': {'type': 'string', 'enum': ['LIVE', 'START', 'CONTINUE'],
                    'description': 'LIVE = the Simulate button, START = sew and drape from the placement'}}),
    _tool('ac9_simulate_status', 'Is a simulation running, how long, the status line and the shape of the garment '
          '(vertex count, bounding box, whether the numbers are finite).'),
    _tool('ac9_simulate_stop', 'Stop the running simulation and keep the shape it reached (the Stop button).'),
    _tool('ac9_save_garment_mesh',
          'Write the dressed garment as a Wavefront OBJ file (world meters).',
          {'path': dict(_STR, description='Absolute path of the .obj file to write')}, ['path']),
]

# operators that delete or reset: ac9_call_operator wants confirm=true for these
CONFIRM = frozenset({
    'ac9_cloth_sim.delete_cache', 'ac9_cloth_sim.clean_up_runs', 'ac9_cloth_sim.reset', 'ac9_cloth_sim.clear_placement',
    'ac9_cloth_sim.unplace', 'ac9_cloth_sim.delete_piece', 'ac9_cloth_sim.interlining_remove',
    'ac9_cloth_sim.fabric_remove', 'ac9_cloth_sim.unpair', 'ac9_cloth_sim.unlink_pair',
})
