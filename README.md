https://sourceforge.net/projects/gridedit/

**Keyboard shortcuts:** 


[Enter] - run or pause the circuit</br>
[space] - advance one tick while paused</br>
[left button] - put a cell</br>
[right button] - delete cell</br>
[center button] - move the field</br>
[ctrl+O] - open file</br>
[ctrl+S] - save file</br>
[ctrl+shift+S] - save file as</br>
[shift+left button] - select an area</br>
[ctrl+left button] - switch the input state</br>

### Sequential blocks

Select a block in the **Sequential** group. Ports below refer to its unrotated orientation. Connect the top output to a lamp and press Enter to start or pause.

| Tile property | Behavior |
| --- | --- |
| `"delay": 2` | Samples the bottom input every tick. An input seen on tick 1 reaches the output on tick 3. Initially off. |
| `"clock": 1` | Outputs on, off, on, off starting on the first tick. The number sets the length of each phase in ticks. |
| `"memory": "set_reset"` | Top sets, bottom resets, right outputs the stored bit. Both inputs off hold the bit. Reset wins when both are on. The result is visible next tick. |
| `"memory": true` | When the right input is on, stores the bottom input for the next tick. Otherwise holds its value. Initially off. |

Use one of these properties per tile. Ordinary gates and wires propagate within the same tick. Switching an input preserves the simulation state. Changing the layout or reopening the file starts a new simulation.

### Running the clock counter

Click **Открыть примеры** on the bottom toolbar, select **Двухбитный счётчик**,
and press Enter to run. The menu lists schemes in `examples/` matching the
current module’s file extension. Use ↑/↓ and Enter to choose, or Esc to cancel.
Ctrl+S saves an edited example as a separate file. The upper
lamp on the right is bit 0 and the lower lamp is bit 1. The clock drives two
write-enabled memory cells per bit in opposite phases. After startup the
counter increments every two ticks and wraps from 3 to 0.

The bottom toolbar shows the current tick and interval. Click Run/Pause or
press Enter to pause and resume from the same state. Space steps once while
paused. The – and + buttons adjust the interval by 50 ms. Set
`[simulation] tick_ms = 200` in `settings.ini` for the startup interval.
The editor advances at most once per rendered frame.

### Window and palette

Drag the window border or maximize the window to resize the editor. Edit
`settings.ini` next to `main.py` (next to GridEdit.exe for a packaged build)
and restart GridEdit to apply changes.

- `columns = 8` sets the preferred number of tiles per row within each group.
  Use `4` for four columns. Narrow windows reduce the tile size and then wrap the row.
- `show_rotations = no` shows one entry per block. Select it, then turn the mouse
  wheel over the grid to rotate the block before placing it. The selected
  palette icon shows its orientation. Over the palette, the wheel scrolls.
- `show_rotations = yes` lists all four orientations. Alt + wheel rotates the
  selection in either mode. Ctrl + wheel zooms the grid.

### Testing modules

From the repository root, with the project's requirements installed:

```sh
python -m tests.module_suite logic       # one module, with block names in the report
python -m tests.module_suite             # all installed modules
python -m unittest discover -s tests -b  # module contracts and runner regressions
```

Each directory under `moduls/` containing `tileset.res` or `contracts.py` is
discovered. To add optional tests, provide `moduls/<name>/contracts.py` with these two exports:

- `block_ids()` reads the actual inventory from the module's registry or
  resources. Include a template once and exercise an instance from its factory.
- `CHECKS` maps a tested inventory key to a callable receiving that key. A check
  constructs a fresh fixture, exercises the real block, and raises an assertion
  on unexpected output. Several block types can share a parameterized check.
  Uncovered blocks, obsolete keys and modules without contracts produce warnings. A failing behavioral check still fails the suite.

For example, a text-processing module can supply this entire contract:

```python
from .blocks import BLOCKS  # maps public block names to callables

def block_ids():
    return BLOCKS.keys()

def check_uppercase(key):
    assert BLOCKS[key]("aB3") == "AB3"

CHECKS = {"uppercase": check_uppercase}
```

Run it with `python -m tests.module_suite text` if its directory is
`moduls/text`. Additional `unittest.TestCase` classes defined in or imported
by the contract run alongside the individual block checks. In `logic`,
`contracts.py` contains truth tables, wiring and bus checks, function port
checks, and tick sequences. `test_ticks.py` covers multi-block regressions.

### Compiled simulation

Install the branch dependencies and launch from the repository root:

```sh
python -m pip install -r requirements.txt
python main.py
```

Open the clock counter from **Открыть примеры** and press Enter. After the
first tick the toolbar shows **Wasm** or **Python**. In the default
`[simulation]` mode `backend = auto`, GridEdit generates one WebAssembly
function from the connected circuit. The Python wasmtime package
compiles it for the host CPU. The function and its state are reused across
ticks, pauses, speed changes and input switches. Layout edits rebuild the plan.

Gates, wires, bridges, lamps, clocks, delays, both memory cells, pack/unpack and uint32 addition are supported.
User-defined functions compile to direct Wasm calls, including nested calls.
Each placement has its own delay and memory cells. Editing a compiled function
body rebuilds the native plan and restarts its clock and memory on the next tick.
A custom Python-only operation anywhere in the circuit or a missing wasmtime
package selects the Python runner. Set `backend = python` to force it.

### Configuring a compatible module

Set `[simulation] tileset` in `settings.ini` to the directory containing
the module's `tileset.res`. The property list follows sprite-sheet order.
Use `op` to select a built-in operation for both backends.

For example, add two named sprites to the property list, expose the initial
sprite in a palette group, and add this entry to `state_families`:

```json
{"op":"indicator","states":["relay_open","relay_closed"],"input":[3],"output":[]}
```

Zero selects the first sprite, any other word selects the second. Both inherit
the same ports. Use `source` with one output and `toggle: true` for a switch.

The optional `functions` section names the template tile, palette group, color
atlas and overlay offset. Its template's input/output arrays define the call
signature in connector order (0 top, 1 right, 2 bottom, 3 left). Body tiles
with `op: "argument"` read the corresponding `port`; tiles with
`op: "result"` write it. Use the add-function tool to create the body,
Escape to return, and Ctrl-click a function in the palette to edit it.

### Numeric signals

A wire carries one unsigned 32-bit word. Values wrap modulo 2^32.
The Add block (inputs below and left, output above) adds two words:
0xffffffff + 1 produces 0. Wires, diodes, delays, and the data input of a
write-enabled memory cell preserve the whole word. On shared wires the first
nonzero driver in the processor’s existing ordering supplies the word.

Lamps, logical gates and control pins interpret zero as off and any other word
as on. Logical AND/OR/XOR/NOT produce a single 0 or 1. No converter is needed.
The three-input packer places its top, left and bottom inputs into bits 0, 1
and 2 respectively. The unpacker exposes bits 0, 1 and 2 on its top, right
and bottom outputs. Other bits stay on the original wire.

### Sampling and placing blocks

Click the middle mouse button to pick a block with its rotation. Drag the same
button to pan. Shift-drag with the left button to select cells in any direction.
The blue frame shows the selection dimensions. Middle-click inside it to take
the whole rectangle as a stamp. The green placement frame follows the cursor,
anchored at the sampled cell. Left-click places another copy, including empty
cells. Escape cancels the stamp. One undo reverses one placement.

During playback the toolbar shows the requested interval in milliseconds and
the measured number of completed ticks per second. F1 opens the controls.

### Арифметика и дисплей в меню «Открыть примеры»

Переключайте входы через Ctrl + ЛКМ. Пробел пересчитывает схему один раз,
Enter запускает или приостанавливает симуляцию. У готовых примеров лампы
сразу показывают результат для начальных положений переключателей.

В арифметических схемах слева расположены две пары переключателей. Верхняя
пара задаёт A, следующая — B. В каждой паре верхний переключатель имеет вес 1,
нижний — 2. Операнды принимают значения от 0 до 3. Справа лампы результата
расположены сверху вниз с весами 1, 2, 4 и, для умножителя и калькулятора, 8.
Начальные значения A = 3, B = 2.

| Пример | Как читать результат |
|---|---|
| Сумматор | A + B, от 0 до 6. |
| Вычитатель | Лампы результата показывают модуль A − B. Отдельная нижняя лампа горит при отрицательном результате. |
| Умножитель | A × B, от 0 до 9. |
| Делитель | Целая часть A / B. При B = 0 результат равен 0 и горит отдельная нижняя лампа ошибки. |
| Калькулятор | Третья пара переключателей слева задаёт операцию. Сумма их весов: 0 — сложение, 1 — вычитание, 2 — умножение, 3 — деление. Отдельная лампа показывает минус для вычитания или ошибку для деления. |
| Семисегментный дисплей | Четыре переключателя слева имеют веса 1, 2, 4, 8 сверху вниз. Справа загорается десятичная цифра. При кодах 10–15 все семь сегментов погашены. |

Цветные функциональные блоки можно открыть через Ctrl + ЛКМ по блоку в палитре.
Например, в дисплее функции Segment_a … Segment_g отвечают за отдельные сегменты.
