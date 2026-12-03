"""Playback controls shared by the keyboard and the bottom toolbar."""
from time import perf_counter

import pygame as pg


class SimulationBar:
    height = 36

    def __init__(self, app, interval):
        self.app = app
        self.interval = max(1, interval)
        self.active = False
        self.next_tick = 0
        self.font = pg.font.Font(None, 23)
        self.buttons = {}
        self.help_open = False
        self.rate_since = 0
        self.rate_count = 0
        self.ticks_per_second = 0.0

    def toggle(self):
        self.active = not self.active
        self.next_tick = pg.time.get_ticks()
        self.rate_since = self.next_tick
        self.rate_count = 0
        self.ticks_per_second = 0.0

    def advance(self, now):
        if not self.active:
            return
        # Service all due ticks within a small frame budget, then repaint once.
        deadline = perf_counter() + 0.006
        while now >= self.next_tick:
            if not self.app.grid.run():
                self.active = False
                break
            self.rate_count += 1
            self.next_tick += self.interval
            if perf_counter() >= deadline:
                self.next_tick = max(self.next_tick, now + 1)
                break
        self.app.grid.refresh_simulation()
        elapsed = now - self.rate_since
        if elapsed >= 1000:
            self.ticks_per_second = self.rate_count * 1000 / elapsed
            self.rate_since = now
            self.rate_count = 0

    def set_interval(self, change):
        self.interval = max(1, self.interval + change)
        self.next_tick = pg.time.get_ticks() + self.interval

    def pg_event(self, event):
        if event.type == pg.KEYDOWN and event.key == pg.K_F1:
            self.help_open = not self.help_open
            return True
        if self.help_open:
            if event.type == pg.MOUSEBUTTONDOWN or (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE):
                self.help_open = False
            return True
        if event.type == pg.KEYDOWN:
            if event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                if not getattr(event, "repeat", False):
                    self.toggle()
                return True
            if self.active and event.key == pg.K_SPACE:
                return True
        if event.type == pg.MOUSEBUTTONDOWN and event.pos[1] >= self.app.rect.h - self.height:
            if event.button == pg.BUTTON_LEFT:
                for action, rect in self.buttons.items():
                    if rect.collidepoint(event.pos):
                        if action == "run":
                            self.toggle()
                        elif action == "help":
                            self.help_open = True
                        elif action == "examples":
                            self.app.examples.open(self.app.tileset.file_extension)
                        else:
                            self.set_interval(action)
                        break
            return True
        return False

    def draw(self, surface):
        y = surface.get_height() - self.height
        pg.draw.rect(surface, "#263246", (0, y, surface.get_width(), self.height))
        x = 8
        self.buttons.clear()
        processor = getattr(self.app.grid.field, "_processor", None)
        tick = processor.tick if processor and processor.revision == self.app.grid.field.revision else 0
        items = [("examples", "Открыть примеры"), ("run", "Pause [Enter]" if self.active else "Run [Enter]"),
                 (-50, " - "), (None, f"{self.interval} ms"), (50, " + "), (None, f"{self.ticks_per_second if self.active else 0:.1f} ticks/s"), (None, f"Tick {tick}")]
        if processor and processor.revision == self.app.grid.field.revision:
            items.append((None, processor.backend))
        items.append(("help", "F1 ?"))
        for action, label in items:
            font = self.app.examples.font if action == "examples" else self.font
            text = font.render(label, True, "white")
            rect = pg.Rect(x, y + 4, text.get_width() + 12, self.height - 8)
            if action is not None:
                self.buttons[action] = rect
                color = "#32724d" if action == "run" and self.active else "#475569"
                pg.draw.rect(surface, color, rect, border_radius=4)
            surface.blit(text, text.get_rect(center=rect.center))
            x = rect.right + 5

        if self.help_open:
            lines = (
                "Управление",
                "Колёсико: взять блок. Удерживать и тянуть: двигать карту.",
                "Shift + ЛКМ: выделить область. Колёсико внутри: взять область.",
                "ЛКМ: поставить образец. Esc: снять выделение или образец.",
                "Ctrl + C / X / V: копировать, вырезать, вставить.",
                "Ctrl + Z / Ctrl + Shift + Z: отменить, повторить.",
                "Ctrl + колёсико: масштаб. Enter: пуск / пауза. Пробел: один такт.",
                "Числовые клавиши: ЛКМ (без инструмента) или Ctrl + ЛКМ.",
                "Comment: Shift + ЛКМ выделить, ЛКМ заполнить, Ctrl + ПКМ — текст.",
                "Pixel: Shift + ЛКМ выделить, ЛКМ заполнить экран.",
                "F1 или Esc: закрыть подсказку.",
            )
            font = self.app.examples.font
            labels = [font.render(line, True, "white") for line in lines]
            spacing = font.get_linesize() + 5
            panel = pg.Rect(0, 0, max(label.get_width() for label in labels) + 24,
                            len(lines) * spacing + 20)
            panel.center = surface.get_rect().center
            pg.draw.rect(surface, "#263246", panel, border_radius=6)
            for i, label in enumerate(labels):
                surface.blit(label, (panel.x + 12, panel.y + 10 + i * spacing))
