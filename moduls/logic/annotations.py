"""Text lives in ordinary cells, so stamps, undo and .lg files preserve it."""
from collections import defaultdict


def is_comment(key):
    return key == 'comment' or key.startswith('comment:')


def comment_text(key):
    return key.partition(':')[2]


def rectangles(field):
    """Join equal horizontal runs vertically; never cover a non-comment cell."""
    rows = defaultdict(list)
    for (key, rotation), positions in field.tile_locations.items():
        if is_comment(key):
            for x, y in positions:
                rows[y].append(x)
    result = []
    active = {}
    last = None
    for y in sorted(rows):
        if last is None or y != last + 1:
            result.extend(active.values())
            active = {}
        runs = []
        for x in sorted(rows[y]):
            if runs and x == runs[-1][1]:
                runs[-1] = (runs[-1][0], x + 1)
            else:
                runs.append((x, x + 1))
        next_active = {}
        for left, right in runs:
            old = active.pop((left, right), None)
            next_active[left, right] = (left, old[1] if old else y, right-left, (old[3] if old else 0)+1)
        result.extend(active.values())
        active = next_active
        last = y
    result.extend(active.values())
    return result


def wrap_text(text, font, width):
    for paragraph in text.split('\n'):
        line = ''
        for word in paragraph.split():
            if line and font.size(line + ' ' + word)[0] > width:
                yield line
                line = ''
            if line:
                line += ' '
            for char in word:
                if line and font.size(line + char)[0] > width:
                    yield line
                    line = ''
                line += char
        yield line
