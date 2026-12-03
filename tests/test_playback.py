from unittest import TestCase
from unittest.mock import Mock, patch

import pygame as pg
from libs.SimulationBar import SimulationBar


class PlaybackTests(TestCase):
    def test_enter_pause_resume_and_interval(self):
        pg.font.init()
        app = Mock()
        app.grid.run.return_value = True
        bar = SimulationBar(app, 200)
        enter = pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN)
        with patch("pygame.time.get_ticks", return_value=0):
            bar.pg_event(enter)
        for now in (0, 1, 199, 200):
            bar.advance(now)
        self.assertEqual(app.grid.run.call_count, 2)
        bar.pg_event(enter)
        bar.advance(900)
        self.assertEqual(app.grid.run.call_count, 2)
        with patch("pygame.time.get_ticks", return_value=900):
            bar.pg_event(enter)
            bar.advance(900)
            bar.set_interval(-50)
        bar.advance(1049)
        self.assertEqual(app.grid.run.call_count, 3)
        bar.advance(1050)
        self.assertEqual(app.grid.run.call_count, 4)

    def test_due_ticks_share_a_frame_and_report_observed_rate(self):
        pg.font.init()
        app = Mock()
        app.grid.run.return_value = True
        bar = SimulationBar(app, 10)
        with patch("pygame.time.get_ticks", return_value=0), patch("libs.SimulationBar.perf_counter", return_value=0):
            bar.toggle()
            for now in range(0, 1001, 20):
                bar.advance(now)
        self.assertEqual(app.grid.run.call_count, 101)
        self.assertEqual(app.grid.refresh_simulation.call_count, 51)
        self.assertEqual(bar.ticks_per_second, 101)
        bar.toggle()
        self.assertEqual(bar.ticks_per_second, 0)
