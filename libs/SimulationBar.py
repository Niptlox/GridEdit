"""Playback controls shared by the keyboard and the bottom toolbar."""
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

    def toggle(self):
        self.active = not self.active
        self.next_tick = pg.time.get_ticks()

    def advance(self, now):
        if self.active and now >= self.next_tick:
            self.active = self.app.grid.run()
            self.next_tick = now + self.interval
            self.app.grid.update_display()

    def set_interval(self, change):
        self.interval = max(1, self.interval + change)
        self.next_tick = pg.time.get_ticks() + self.interval

    def pg_event(self, event):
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
                 (-50, " - "), (None, f"{self.interval} ms"), (50, " + "), (None, f"Tick {tick}")]
        if processor and processor.revision == self.app.grid.field.revision:
            items.append((None, processor.backend))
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
