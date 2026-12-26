#!/usr/bin/env python3
"""Character based playback spectrum and equalizer."""

import curses
import json
import os
import shutil
import signal
import sys
from pathlib import Path

import numpy as np
try:
    from .appearance import ColorMenu, color_attribute, load_color, save_color
except ImportError:
    from appearance import ColorMenu, color_attribute, load_color, save_color
try:
    from .audio import FREQUENCIES, Capture, Equalizer, pactl, safe_gains, sinks
except ImportError:
    from audio import FREQUENCIES, Capture, Equalizer, pactl, safe_gains, sinks

SETTINGS = Path.home() / ".config/spectrum-desk/settings.json"
PRESETS = {
    "Flat": [0] * 10,
    "Bass": [6, 5, 3, 1, 0, 0, 0, 0, 0, 0],
    "Voice": [-3, -2, -1, 1, 3, 4, 3, 1, 0, -1],
    "Warm": [3, 2, 1, 0, 0, -1, -2, -3, -3, -3],
}


def load_settings():
    try:
        value = json.loads(SETTINGS.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def band_range(selected, count):
    count = max(1, min(10, count))
    start = max(0, min(10 - count, selected - count // 2))
    return range(start, start + count)


def put(screen, y, x, text, attribute=0):
    height, width = screen.getmaxyx()
    if y < 0 or y >= height or x >= width - 1:
        return
    try:
        screen.addnstr(
            y, max(0, x), str(text), max(0, width - max(0, x) - 1), attribute
        )
    except curses.error:
        pass


def draw(
    screen, levels, gains, selected, output, active, status, color, character, preset, visualizer_only=False
):
    screen.bkgd(" ", color)
    screen.erase()
    height, width = screen.getmaxyx()
    minimum = (24, 8) if visualizer_only else (64, 20)
    if width < minimum[0] or height < minimum[1]:
        put(screen, 0, 0, f"Spectrum Desk: minimum {minimum[0]} x {minimum[1]}.", color)
        screen.refresh()
        return
    if visualizer_only:
        plot_top = 1
        plot_height = height - 4
        rows = 0
    else:
        put(screen, 0, 1, "+ " + "SPECTRUM DESK BETA".center(width - 7, "-") + " +", color | curses.A_BOLD)
        put(screen, 1, 2, "OUTPUT: " + output, color)
        mode = "EQUALIZER ACTIVE" if active else "MONITOR ONLY  [E enables audio processing]"
        put(screen, 2, 2, "MODE: " + mode, color)
        put(screen, 3, 1, "-" * (width - 3), color | curses.A_DIM)
        put(screen, 4, 2, "LIVE OUTPUT SPECTRUM", color | curses.A_BOLD)
        rows = min(10, max(3, height - 24))
        plot_height = max(3, height - 13 - rows)
        plot_top = 5
    bars = min(64, (width - 8) // 3)
    groups = np.array_split(np.clip(np.nan_to_num(levels), 0, 1), bars)
    values = [float(group.max()) for group in groups]
    left = max(2, (width - bars * 3) // 2)
    for index, value in enumerate(values):
        length = round(value * plot_height)
        for row in range(length):
            put(screen, plot_top + plot_height - 1 - row, left + index * 3, character, color)
    frequency_row = plot_top + plot_height + 1
    put(screen, frequency_row, left, "25 Hz", color | curses.A_DIM)
    put(screen, frequency_row, width // 2 - 3, "1 kHz", color | curses.A_DIM)
    put(screen, frequency_row, width - 9, "18 kHz", color | curses.A_DIM)
    if visualizer_only:
        # The engine and keyboard handler keep running; only drawing changes.
        screen.refresh()
        return
    band_title = frequency_row + 2
    put(
        screen,
        band_title,
        2,
        f"EQUALIZER  [-12 to +12 dB]  Preset: {preset}",
        color | curses.A_BOLD,
    )
    slider_width = max(16, min(52, width - 29))
    for row, index in enumerate(band_range(selected, rows)):
        position = round((gains[index] + 12) / 24 * (slider_width - 1))
        line = ["-"] * slider_width
        line[position] = "|"
        label = (
            f"{FREQUENCIES[index]} Hz"
            if FREQUENCIES[index] < 1000
            else f"{FREQUENCIES[index] // 1000} kHz"
        )
        text = f"{'>' if index == selected else ' '} {label:>7} [{''.join(line)}] {gains[index]:+5.1f} dB"
        put(
            screen,
            band_title + 1 + row,
            2,
            text,
            color | (curses.A_BOLD if index == selected else 0),
        )
    put(
        screen,
        height - 3,
        2,
        "V: hide/show controls   E: EQ on/off   W/S: band   A/D: gain",
        color,
    )
    put(
        screen,
        height - 2,
        2,
        "C: colors   B: blocks   O: output   P: preset   0: flat   Q: exit",
        color,
    )
    put(screen, height - 1, 2, status, color | curses.A_DIM)
    screen.refresh()


def main(screen):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    if curses.has_colors():
        curses.start_color()
        curses.use_default_colors()
    screen.timeout(40)
    color = color_attribute(load_color())
    menu = ColorMenu()
    preferences = load_settings()
    try:
        gains = safe_gains(preferences.get("gains", [0] * 10))
    except (TypeError, ValueError):
        gains = [0.0] * 10
    engine = Equalizer()
    capture = None
    selected = 0
    preset = "Flat" if gains == [0] * 10 else "Custom"
    bar = 0
    characters = ["██", "▓▓", "■■"]
    visualizer_only = bool(preferences.get("visualizer_only", False))
    status = "Monitoring playback. Press E to activate the equalizer."
    current = ""
    description = ""
    available = []
    levels = np.zeros(64)
    try:
        available = sinks()
        if not available:
            raise RuntimeError("No playback outputs were found.")
        preferred = preferences.get("output") or pactl("get-default-sink")
        index = next(
            (i for i, item in enumerate(available) if item["name"] == preferred), 0
        )
        current = available[index]["name"]
        description = available[index].get("description", current)
        capture = Capture(current)
        if "--eq" in sys.argv:
            engine.start(current, gains)
            status = "Equalizer restored. V hides controls without disabling processing."
        while True:
            if capture:
                target = capture.levels
                levels += (target - levels) * np.where(target > levels, 0.5, 0.18)
                if capture.error:
                    status = capture.error
            if engine.active and (
                engine.error or (engine.process and engine.process.poll() is not None)
            ):
                status = (
                    engine.error or "The audio engine stopped."
                ) + " Routing restored."
                engine.stop()
            if menu.active:
                menu.draw(screen, color)
            else:
                draw(
                    screen,
                    levels,
                    gains,
                    selected,
                    description,
                    engine.active,
                    status,
                    color,
                    characters[bar],
                    preset,
                    visualizer_only,
                )
            key = screen.getch()
            if menu.active:
                chosen = menu.handle(key)
                if chosen:
                    color = color_attribute(chosen)
                    try:
                        save_color(chosen)
                    except OSError:
                        status = "Color applied; preference could not be saved."
                continue
            if key in [ord("q"), ord("Q"), 27]:
                break
            if key in [ord("c"), ord("C")]:
                menu.active = True
                continue
            if key in [ord("v"), ord("V")]:
                visualizer_only = not visualizer_only
            if key in [ord("b"), ord("B")]:
                bar = (bar + 1) % len(characters)
            if key in [curses.KEY_UP, ord("k"), ord("w"), ord("W")]:
                selected = (selected - 1) % 10
            if key in [curses.KEY_DOWN, ord("j"), ord("s"), ord("S")]:
                selected = (selected + 1) % 10
            if key in [curses.KEY_LEFT, ord("h"), ord("a"), ord("A")]:
                gains[selected] = max(-12, gains[selected] - 0.5)
                preset = "Custom"
            if key in [curses.KEY_RIGHT, ord("l"), ord("d"), ord("D")]:
                gains[selected] = min(12, gains[selected] + 0.5)
                preset = "Custom"
            if key == ord("0"):
                gains = [0.0] * 10
                preset = "Flat"
            if key in [ord("p"), ord("P")]:
                names = list(PRESETS)
                preset = (
                    names[(names.index(preset) + 1) % len(names)]
                    if preset in names
                    else names[0]
                )
                gains = list(PRESETS[preset])
            engine.set_gains(gains)
            if key in [ord("e"), ord("E")]:
                try:
                    if engine.active:
                        engine.stop()
                        status = "Equalizer disabled. Normal output routing restored."
                    else:
                        engine.start(current, gains)
                        status = (
                            "Equalizer active. Arrow keys change the selected band."
                        )
                except Exception as error:
                    status = (
                        "Audio engine error: " + str(error).replace("\n", " ")[:180]
                    )
            if key in [ord("o"), ord("O")]:
                try:
                    engine.stop()
                    available = sinks()
                    if not available:
                        raise RuntimeError("No playback outputs were found.")
                    index = (
                        next(
                            (
                                i
                                for i, item in enumerate(available)
                                if item["name"] == current
                            ),
                            -1,
                        )
                        + 1
                    ) % len(available)
                    if capture:
                        capture.close()
                    current = available[index]["name"]
                    description = available[index].get("description", current)
                    capture = Capture(current)
                    levels = np.zeros(64)
                    status = (
                        "Output changed. Press E to enable processing for this output."
                    )
                except Exception as error:
                    status = "Output error: " + str(error)
    except Exception as error:
        put(screen, 0, 0, "Spectrum Desk: " + str(error))
        put(screen, 2, 0, "Press any key to close.")
        screen.refresh()
        screen.timeout(-1)
        screen.getch()
    finally:
        engine.stop()
        if capture:
            capture.close()
        try:
            SETTINGS.parent.mkdir(parents=True, exist_ok=True)
            import tempfile

            with tempfile.NamedTemporaryFile(
                mode="w", dir=SETTINGS.parent, delete=False
            ) as handle:
                temporary = Path(handle.name)
                json.dump({"gains": gains, "output": current, "visualizer_only": visualizer_only}, handle)
            temporary.replace(SETTINGS)
        except OSError:
            pass


def launch():
    if "--version" in sys.argv:
        print("spectrum-desk 0.1.0")
        return
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        terminal = shutil.which("urxvt") or shutil.which("xterm")
        if not terminal:
            raise SystemExit("Open Spectrum Desk inside a terminal.")
        command = [
            terminal,
            "-title",
            "Spectrum Desk",
            "-geometry",
            "112x36",
            "-bg",
            "#0c0e12",
            "-fg",
            "#e6e6e6",
        ]
        if Path(terminal).name == "urxvt":
            command += ["+sb", "-fn", "xft:Noto Sans Mono:size=11"]
        command += ["-e", sys.executable, str(Path(__file__).absolute()), *sys.argv[1:]]
        os.execv(terminal, command)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    launch()
