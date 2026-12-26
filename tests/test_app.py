import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "spectrum_desk"))
import json
import tempfile
from pathlib import Path
import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import audio
import numpy as np
import app
from app import band_range, draw
from audio import safe_gains


class Screen:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.lines = []
        self.attributes = []

    def getmaxyx(self):
        return self.height, self.width

    def bkgd(self, char, attr):
        self.background = attr

    def erase(self):
        pass

    def refresh(self):
        pass

    def addnstr(self, y, x, text, n, attribute):
        assert 0 <= y < self.height and 0 <= x < self.width
        self.lines.append(text[:n])
        self.attributes.append(attribute)


class ApplicationTests(unittest.TestCase):
    def test_gain_validation(self):
        self.assertEqual(safe_gains([20] * 10), [12.0] * 10)
        with self.assertRaises(ValueError):
            safe_gains([math.nan] * 10)

    def test_responsive_terminal_layout(self):
        for width, height in [(64, 20), (80, 24), (112, 36), (160, 50)]:
            screen = Screen(width, height)
            draw(
                screen,
                np.ones(64) * 0.5,
                [0.0] * 10,
                9,
                "Synthetic output",
                False,
                "Test",
                0,
                "|",
                "Flat",
            )
            self.assertTrue(any("SPECTRUM DESK" in line for line in screen.lines))
            self.assertTrue(any("16 kHz" in line for line in screen.lines))

    def test_visualizer_view_hides_controls_and_fits_small_windows(self):
        for width, height in [(24, 8), (80, 24), (160, 50)]:
            screen = Screen(width, height)
            draw(screen, np.ones(64), [0.] * 10, 0, "Output", True, "", 256, "█", "Flat", True)
            self.assertTrue(any("█" in line for line in screen.lines))
            self.assertFalse(any("EQUALIZER" in line or "dB" in line for line in screen.lines))
            self.assertEqual(screen.background, 256)

    def test_color_covers_gain_labels_and_controls(self):
        screen = Screen(112, 36)
        draw(screen, np.ones(64), [0.] * 10, 2, "Output", True, "Ready", 256, "█", "Flat")
        for line, attribute in zip(screen.lines, screen.attributes):
            if "dB" in line or "colors" in line:
                self.assertTrue(attribute & 256)

    def test_hidden_controls_keep_processing_and_gain_keys_active(self):
        screen = Screen(112, 36)
        keys = iter(map(ord, "vdwdvq"))
        screen.getch = lambda: next(keys)
        screen.timeout = lambda _: None
        engine = SimpleNamespace(active=False, error="", process=None)
        engine.stop = unittest.mock.Mock()
        engine.set_gains = unittest.mock.Mock()
        def start(*args):
            engine.active = True
        engine.start = unittest.mock.Mock(side_effect=start)
        capture = SimpleNamespace(levels=np.ones(64), error="", close=lambda: None)
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(app, "SETTINGS", Path(directory) / "settings.json"),
            patch.object(app, "load_settings", return_value={}),
            patch.object(app, "Equalizer", return_value=engine),
            patch.object(app, "Capture", return_value=capture),
            patch.object(app, "sinks", return_value=[{"name": "PHYSICAL"}]),
            patch.object(app, "pactl", return_value="PHYSICAL"),
            patch.object(app.curses, "has_colors", return_value=False),
            patch.object(app.curses, "curs_set"),
            patch.object(app.sys, "argv", ["app.py", "--eq"]),
        ):
            app.main(screen)
            saved = json.loads(app.SETTINGS.read_text())
        engine.start.assert_called_once()
        engine.stop.assert_called_once()
        self.assertEqual(saved["gains"][0], .5)
        self.assertEqual(saved["gains"][9], .5)
        self.assertFalse(saved["visualizer_only"])

    def test_dsp_output_is_pinned_without_moving_other_clients(self):
        engine = audio.Equalizer()
        engine.process = SimpleNamespace(pid=123)
        engine.target = "PHYSICAL"
        streams = [
            {"index": 8, "sink": 99, "properties": {"application.process.id": "123"}},
            {
                "index": 9,
                "sink": 99,
                "properties": {
                    "application.process.id": "456",
                    "application.name": "SpectrumDesk",
                    "media.name": "Spectrum Desk DSP",
                },
            },
        ]
        with (
            patch.object(
                audio, "sinks", return_value=[{"name": "PHYSICAL", "index": 54}]
            ),
            patch.object(audio, "pactl", return_value=json.dumps(streams)) as command,
        ):
            engine.pin_output()
        self.assertEqual(command.call_args.args, ("move-sink-input", 8, "PHYSICAL"))
        self.assertEqual(command.call_count, 2)
        self.assertFalse(engine.is_dsp_stream(streams[1]))

    def test_all_bands_remain_accessible(self):
        for selected in range(10):
            self.assertIn(selected, band_range(selected, 3))


if __name__ == "__main__":
    unittest.main()
