{
  "source_type": "tileset",
  "file_extension": ".lg",
  "preview_": {
    "load_type": "grid",
    "path": "logicGridElemnets8x.png",
    "tile_side": 8
  },
  "tiles": {
    "load_type": "grid",
    "path": "logicGridElemnets16x.png",
    "tile_side": 16
  },
  "properties": [
    ["path_+", {"label": "path +", "input": [0, 1, 2, 3], "output": [0, 1, 2, 3], "path": true}],
    ["path_I", {"label": "path |", "input": [0, 2], "output": [0, 2], "path": true}],
    ["bridge_+", {"label": "bridge +", "input": [0, 1, 2, 3], "output": [0, 1, 2, 3], "paths": {"0": [2], "2": [0], "1": [3], "3": [1]}, "path": true}],
    ["path_L", {"label": "path L", "input": [0, 1], "output": [0, 1], "path": true}],
    ["diod", {"label": "diod", "input": [2], "output": [0], "op": "copy"}],
    ["lamp_on", {"label": "lamp on"}],
    ["lamp_off", {"label": "lamp off"}],
    ["not", {"label": "not", "input": [2], "output": [0], "op": "not"}],
    ["xor", {"label": "xor", "input": [1, 2], "output": [0], "op": "xor"}],
    ["and_2_u", {"label": "and", "input": [1, 2], "output": [0], "op": "and"}],
    ["and_2_r", {"label": "and", "input": [0, 2], "output": [1], "op": "and"}],
    ["and_3_u", {"label": "and", "input": [1, 2, 3], "output": [0], "op": "and"}],
    ["or_2_u", {"label": "or", "input": [1, 2], "output": [0], "op": "or"}],
    ["or_2_r", {"label": "or", "input": [0, 2], "output": [1], "op": "or"}],
    ["or_3_u", {"label": "or", "input": [1, 2, 3], "output": [0], "op": "or"}],
    ["input_on", {"label": "input 1"}],
    ["input_off", {"label": "input 0"}],
    ["function_in_0", {"label": "function input top", "input": [], "output": [2], "op": "argument", "port": 0}],
    ["function_in_3", {"label": "function input left", "input": [], "output": [2], "op": "argument", "port": 3}],
    ["function_out_2", {"label": "function output bottom", "input": [2], "output": [], "op": "result", "port": 2}],
    ["function_out_1", {"label": "function output right", "input": [2], "output": [], "op": "result", "port": 1}],
    ["function", {"label": "function", "input": [0, 3], "output": [1, 2]}],
    ["packer3to1", {"label": "packer 3 to 1", "input": [0, 3, 2], "output": [1], "op": "pack"}],
    ["unpacker1to3", {"label": "unpacker 1 to 3", "input": [3], "output": [0, 1, 2], "op": "unpack"}],
    ["delay_2", {"label": "Delay (2 ticks)", "input": [2], "output": [0], "delay": 2}],
    ["clock_1", {"label": "Clock (1 tick)", "input": [], "output": [0], "clock": 1}],
    ["memory", {"label": "Memory (data below, write right)", "input": [2, 1], "output": [0], "memory": true}],
    ["memory_sr", {"label": "Set/reset (set above, reset below)", "input": [0, 2], "output": [1], "memory": "set_reset"}],
    ["add_u32", {"label": "Add (uint32)", "input": [2, 3], "output": [0], "op": "add"}],
    ["sub_u32", {"label": "Subtract A - B (A below, B left)", "input": [2, 3], "output": [0], "op": "i32.sub"}],
    ["mul_u32", {"label": "Multiply A × B (A below, B left)", "input": [2, 3], "output": [0], "op": "i32.mul"}],
    ["eq_u32", {"label": "Equal A = B (A below, B left)", "input": [2, 3], "output": [0], "op": "i32.eq"}],
    ["lt_u32", {"label": "Unsigned A < B (A below, B left)", "input": [2, 3], "output": [0], "op": "i32.lt_u"}],
    ["and_u32", {"label": "Bitwise AND (A below, B left)", "input": [2, 3], "output": [0], "op": "i32.and"}],
    ["or_u32", {"label": "Bitwise OR (A below, B left)", "input": [2, 3], "output": [0], "op": "i32.or"}],
    ["xor_u32", {"label": "Bitwise XOR (A below, B left)", "input": [2, 3], "output": [0], "op": "i32.xor"}],
    ["not_u32", {"label": "Bitwise NOT (input below)", "input": [2], "output": [0], "op": "bit_not"}],
    ["popcount_u32", {"label": "Count set bits (input below)", "input": [2], "output": [0], "op": "i32.popcnt"}],
    ["shl_u32", {"label": "Shift left (word below, count left)", "input": [2, 3], "output": [0], "op": "i32.shl"}],
    ["shr_u32", {"label": "Logical shift right (word below, count left)", "input": [2, 3], "output": [0], "op": "i32.shr_u"}],
    ["rotl_u32", {"label": "Rotate left (word below, count left)", "input": [2, 3], "output": [0], "op": "i32.rotl"}],
    ["mux_u32", {"label": "MUX: right selects bottom (0) or left (nonzero)", "input": [2, 3, 1], "output": [0], "op": "mux"}],
    ["demux_u32", {"label": "DEMUX: right selects top (0) or left (nonzero)", "input": [2, 1], "output": [0, 3], "op": "demux"}],
    ["delay_1", {"label": "Delay one tick (input below)", "input": [2], "output": [0], "delay": 1}]
  ],
  "groups": [
    {
      "title": "Paths",
      "tiles": [
        "path_+",
        "path_I",
        "bridge_+",
        "path_L"
      ]
    },
    {
      "title": "Inputs",
      "tiles": [
        "input_on",
        "input_off"
      ]
    },
    {
      "title": "Outputs",
      "tiles": [
        "lamp_off"
      ]
    },
    {
      "title": "Operands",
      "tiles": [
        "diod",
        "not",
        "xor",
        "and_2_u",
        "and_2_r",
        "and_3_u",
        "or_2_u",
        "or_2_r",
        "or_3_u"
      ]
    },
    {
      "title": "Function operators",
      "tiles": [
        "function_in_0",
        "function_in_3",
        "function_out_1",
        "function_out_2"
      ]
    },
    {
      "title": "Data bus",
      "tiles": [
        "packer3to1",
        "unpacker1to3",
        "add_u32"
      ]
    },
    {"title": "Word arithmetic", "tiles": ["sub_u32", "mul_u32", "eq_u32", "lt_u32"]},
    {"title": "Bit operations", "tiles": ["and_u32", "or_u32", "xor_u32", "not_u32", "popcount_u32"]},
    {"title": "Shifts", "tiles": ["shl_u32", "shr_u32", "rotl_u32"]},
    {"title": "Routing", "tiles": ["mux_u32", "demux_u32"]},
    {
      "title": "Sequential",
      "tiles": [
        "delay_1",
        "delay_2",
        "clock_1",
        "memory",
        "memory_sr"
      ]
    },
    {
      "title": "Functions",
      "tiles": []
    }
  ],
  "processing": {
    "path": "processing.py",
    "type": "py",
    "run": "main"
  },
  "state_families": [
    {
      "op": "source",
      "states": [
        "input_off",
        "input_on"
      ],
      "input": [],
      "output": [
        0
      ],
      "toggle": true
    },
    {
      "op": "indicator",
      "states": [
        "lamp_off",
        "lamp_on"
      ],
      "input": [
        0
      ],
      "output": []
    }
  ],
  "magic_line": {"junction": "path_+", "bridge": "bridge_+", "straight": "path_I"},
  "functions": {
    "template": "function",
    "group": "Functions",
    "colors": {
      "path": "function_colors.png",
      "tile_side": 4
    },
    "offset": [
      6,
      6
    ]
  }
}
