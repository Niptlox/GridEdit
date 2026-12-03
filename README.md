https://sourceforge.net/projects/gridedit/

**Keyboard shortcuts:** 


[space] - advance the circuit by one tick</br>
[left button] - put a cell</br>
[right button] - delete cell</br>
[center button] - move the field</br>
[ctrl+O] - open file</br>
[ctrl+S] - save file</br>
[ctrl+shift+S] - save file as</br>
[shift+left button] - select an area</br>
[ctrl+left button] - switch the input state</br>

### Sequential blocks

Select a block in the **Sequential** group. Ports below refer to its unrotated orientation. Connect the top output to a lamp and press Space to see each tick.

| Tile property | Behavior |
| --- | --- |
| `"delay": 2` | Samples the bottom input every tick. An input seen on tick 1 reaches the output on tick 3. Initially off. |
| `"clock": 1` | Outputs on, off, on, off starting on the first tick. The number sets the length of each phase in ticks. |
| `"memory": true` | When the right input is on, stores the bottom input for the next tick. Otherwise holds its value. Initially off. |

Use one of these properties per tile. Ordinary gates and wires propagate within the same tick. Switching an input preserves the simulation state. Changing the layout or reopening the file starts a new simulation.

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
