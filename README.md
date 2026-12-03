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

### Примеры в меню «Открыть примеры»

Входные переключатели меняются по Ctrl + ЛКМ (или Ctrl + ПКМ). Числовые
клавиши также работают по обычному ЛКМ, когда не выбран инструмент.
Пробел — один такт; Enter — пуск/пауза. Входы и результат расположены
на одном компактном поле, а подписи — непосредственно рядом со схемой.

| Пример | Ввод и результат |
|---|---|
| Сумматор | A, B от 0 до 15; результат 0–30. |
| Вычитатель | A, B от 0 до 15; модуль разности и лампа минуса. |
| Умножитель | A, B от 0 до 15; результат 0–225. |
| Делитель | A, B от 0 до 15; целая часть, при B = 0 — ноль и лампа ошибки. |
| Калькулятор | Две независимые клавиатуры 0–10, отдельный ряд 1 (+), 2 (−), 3 (×), 4 (÷). Четыре арифметические ветви и маски выбора, знаковый результат и лампа ошибки деления. |
| Семисегментный дисплей | Четыре входа 1, 2, 4, 8; цифры 0–9, при 10–15 сегменты гаснут. Сохранены семь исходных редактируемых функций Segment_a…Segment_g. |
| Четырёхбитный счётчик | Тактовый генератор, память, инкремент и маска 15; циклический счёт 0–15. |

В арифметических примерах четыре клавиши 1, 2, 4, 8 независимы: число равно
сумме активных весов. DEC — десятичный результат, BIN — двоичный (не менее
четырёх разрядов; для отрицательных результатов калькулятора используется
знак и двоичный модуль). Для калькулятора в каждом ряду активна одна клавиша.
Выбор операции управляет видимыми блоками маскирования, а не скрытым вычислителем.

### Текстовые комментарии

Выберите блок `T` в группе **Annotations**, поставьте несколько клеток рядом
или выделите прямоугольник Shift + ЛКМ и нажмите ЛКМ внутри выделения с активным
инструментом `T`. Заполняются только пустые клетки. Ctrl + ПКМ (или Ctrl + ЛКМ)
на любой клетке комментария открывает многострочный редактор.

Соседние клетки образуют общий прямоугольник без внутренних границ; перенос
строк рассчитывается по его ширине. Равные горизонтальные ряды объединяются
вертикально. Непрямоугольные фигуры разбиваются на прямоугольники, чтобы
не закрывать провода или другие блоки. Если текст не помещается по высоте,
добавьте ещё ряды. Текст хранится в верхней левой клетке прямоугольника:
при её удалении или копировании только части блока текст не сохраняется.
Обычные операции копирования, вставки, отмены и сохранения .lg поддерживаются.

Геометрия комментариев кешируется по отдельной ревизии; при неизменном тексте
и расположении повторно объединять клетки не нужно. Комментарии не участвуют
в графе вычислений, а правка текста не сбрасывает состояние симуляции.

### Воспроизведение примеров и проверки

Из корня репозитория: `python -m tools.generate_examples` (существующий файл
семисегментного дисплея нужен как источник его редактируемых функций).
`python -m unittest tests.test_compact_examples` проверяет комбинации входов,
операции, ошибки деления, сегменты, счётчик и группировку комментариев.

### Матричный экран (Displays)

`Pixel` принимает верхний и левый сигналы и передаёт их без изменений вниз и вправо соответственно. Точка загорается только при двух значениях **ровно 1**. Соседние клетки образуют единое поле без рамок; размер задаётся количеством клеток. `Pixel: 16-tick persistence` сохраняет зажжённую точку ещё 16 тактов после отключения входов для построчной развёртки. Длительность зависит от скорости симуляции; для экрана с более чем 16 строками потребуется другой режим или дополнительная логика.

Выберите блок в группе Displays, Shift+ЛКМ выделите прямоугольник, затем ЛКМ внутри выделения заполните пустые клетки. Сверху подайте сигналы столбцов, слева — строк. Пример «Матричный экран» (8×8) содержит готовые переключатели (Ctrl+ПКМ), пробел — один такт, Enter — пуск/пауза. При повороте блока направления портов также поворачиваются. Состояния пикселей не меняют ревизию схемы и не вызывают перекомпиляцию; обновляются только изменившиеся клетки. Каждый пиксель пока остаётся отдельным узлом графа, а не одним вычислительным узлом на весь экран.

### Числовой регистр и текстуры индикаторов

В группе **Sequential** появился `Register uint32` (R) — числовая память
с индикацией значения на корпусе. Использует те же 32-битные сигналы и
тактовую модель, что и прежний блок Memory. В стандартном повороте снизу
поступает число D, справа — разрешение записи WE, сверху выходит Q.
При WE ≠ 0 число записывается в конце такта и доступно на следующем такте;
при WE = 0 сохраняется предыдущее значение. Начальное значение — 0.
Для сброса подайте D = 0 и WE = 1 на один такт. Пауза сохраняет состояние,
но перекомпиляция схемы или повторное открытие файла сбрасывает его, как и
у старой памяти. На корпусе отображается Q текущего такта, а не вход D.

Числовые индикаторы и регистр используют чёткий пиксельный шрифт вместо
системного шрифта. Синий экран — десятичный, зелёный — двоичный, жёлтый —
регистр; у знаковых индикаторов есть жёлтая отметка. При сильном уменьшении
длинные числа помечаются многоточием; увеличьте масштаб для полного числа.
У обычных пикселей теперь салатовая подсветка, у пикселей с послесвечением —
бирюзовая. Оригинальные лампы и остальные старые текстуры не изменены.

`python -m unittest tests.test_register tests.test_pixels -v` проверяет
память, повороты, вывод регистра, генерацию Wasm и пиксельные текстуры без
Pygame. При наличии Wasmtime те же проверки памяти выполняются и на Wasm.
