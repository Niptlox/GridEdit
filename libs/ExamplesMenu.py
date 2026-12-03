
import pygame as pg


class ExamplesMenu:
    row_height = 36

    def __init__(self, directory, on_select):
        self.directory = directory
        self.on_select = on_select
        self.font = pg.font.SysFont("dejavusans,arial", 17)
        self.visible = False
        self.paths = []
        self.selected = 0
        self.first = 0

    def open(self, suffix):
        self.paths = sorted((p for p in self.directory.glob("*")
                             if p.is_file() and p.suffix.casefold() == suffix.casefold()),
                            key=lambda p: p.name.casefold())
        self.first = self.selected = 0
        self.visible = True

    def layout(self, screen):
        count = max(1, min(len(self.paths), (screen.h - 44) // self.row_height))
        box = pg.Rect(0, 0, min(400, screen.w), min(screen.h, 44 + count * self.row_height))
        box.center = screen.center
        self.first = max(0, min(self.first, self.selected, len(self.paths) - count))
        self.first = max(self.first, self.selected - count + 1)
        return box, count

    def choose(self):
        self.visible = False
        if self.paths:
            self.on_select(self.paths[self.selected])

    def pg_event(self, event, screen):
        box, count = self.layout(screen)
        if event.type == pg.KEYDOWN:
            if event.key == pg.K_ESCAPE:
                self.visible = False
            elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                self.choose()
            elif event.key in (pg.K_UP, pg.K_DOWN):
                self.move(1 if event.key == pg.K_DOWN else -1)
        elif event.type == pg.MOUSEBUTTONDOWN:
            if event.button in (4, 5):
                self.move(1 if event.button == 5 else -1)
            elif event.button == pg.BUTTON_LEFT:
                if not box.collidepoint(event.pos):
                    self.visible = False
                else:
                    row = (event.pos[1] - box.y - 40) // self.row_height
                    if 0 <= row < count and self.first + row < len(self.paths):
                        self.selected = self.first + row
                        self.choose()

    def move(self, delta):
        if self.paths:
            self.selected = max(0, min(len(self.paths) - 1, self.selected + delta))

    def draw(self, surface):
        box, count = self.layout(surface.get_rect())
        pg.draw.rect(surface, "#202c40", box, border_radius=6)
        pg.draw.rect(surface, "#8494a9", box, 1, border_radius=6)
        def label(text, y):
            surface.blit(self.font.render(text, True, "white"), (box.x + 14, y))
        previous = surface.get_clip()
        surface.set_clip(box)
        label("Открыть примеры", box.y + 9)
        if not self.paths:
            label("Нет примеров для этого модуля", box.y + 43)
        for row, path in enumerate(self.paths[self.first:self.first + count]):
            y = box.y + 40 + row * self.row_height
            if self.first + row == self.selected:
                pg.draw.rect(surface, "#465e78", (box.x + 5, y, box.w - 10, self.row_height - 2))
            name = {"clock-counter-2bit.lg": "Двухбитный счётчик",
                    "clock-counter-4bit.lg": "Четырёхбитный счётчик"}.get(path.name, path.stem.replace("-", " "))
            label(name, y + 5)
        surface.set_clip(previous)
