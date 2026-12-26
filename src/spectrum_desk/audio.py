"""Local PipeWire/PulseAudio capture and FFmpeg equalization."""

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
import zmq
try:
    from .audio_guard import pactl, restore
except ImportError:
    from audio_guard import pactl, restore

FREQUENCIES = [31, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]


def sinks():
    return [
        item
        for item in json.loads(pactl("-f", "json", "list", "sinks"))
        if not item["name"].startswith("spectrum_desk_")
    ]


def safe_gains(values):
    if len(values) != 10:
        raise ValueError("Ten equalizer values are required.")
    result = [float(value) for value in values]
    if not all(math.isfinite(value) for value in result):
        raise ValueError("Equalizer values must be finite.")
    return [max(-12.0, min(12.0, value)) for value in result]


class Capture:
    def __init__(self, sink):
        self.levels = np.zeros(64)
        self.error = ""
        self.stopped = threading.Event()
        self.process = subprocess.Popen(
            [
                "parec",
                "--format=float32le",
                "--rate=48000",
                "--channels=2",
                "--latency-msec=30",
                "--device=" + sink + ".monitor",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def read(self):
        window = np.hanning(4096)[:, None]
        history = np.zeros((4096, 2))
        edges = np.geomspace(25, 18000, 65)
        indices = np.clip(np.round(edges / 48000 * 4096).astype(int), 1, 2047)
        try:
            while not self.stopped.is_set():
                raw = self.process.stdout.read(1024 * 2 * 4)
                if not raw:
                    if not self.stopped.is_set():
                        self.error = (
                            "Audio monitor disconnected. Refresh the output device."
                        )
                    break
                raw = raw[: len(raw) // 8 * 8]
                samples = np.frombuffer(raw, dtype="<f4").reshape(-1, 2)
                samples = np.nan_to_num(samples, copy=True, nan=0, posinf=0, neginf=0)
                count = min(len(samples), len(history))
                history = np.roll(history, -count, axis=0)
                history[-count:] = samples[-count:]
                spectrum = (
                    np.sqrt(
                        np.mean(
                            np.abs(np.fft.rfft(history * window, axis=0)) ** 2, axis=1
                        )
                    )
                    * 2
                    / window.sum()
                )
                values = np.array(
                    [
                        spectrum[indices[i] : max(indices[i] + 1, indices[i + 1])].max()
                        for i in range(64)
                    ]
                )
                decibels = 20 * np.log10(np.maximum(values, 1e-8))
                self.levels = np.clip((decibels + 72) / 66, 0, 1)
        except (OSError, ValueError) as error:
            self.error = str(error)

    def close(self):
        self.stopped.set()
        self.process.terminate()
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.kill()
        self.thread.join(timeout=1)
        if self.process.stdout:
            self.process.stdout.close()


class Equalizer:
    def __init__(self):
        self.module = None
        self.process = None
        self.guardian = None
        self.runtime = None
        self.gains = [0.0] * 10
        self.target = self.original = self.bus = ""
        self.error = ""
        self.stopped = threading.Event()
        self.controller = None
        self.log = None

    @property
    def active(self):
        return self.module is not None

    def set_gains(self, values):
        self.gains = safe_gains(values)

    def start(self, target, values, route=True):
        if self.active:
            return
        self.set_gains(values)
        self.error = ""
        self.stopped.clear()
        self.original = pactl("get-default-sink")
        self.target = target
        self.bus = "spectrum_desk_" + str(os.getpid())
        runtime = os.environ.get("XDG_RUNTIME_DIR")
        self.runtime = Path(
            tempfile.mkdtemp(
                prefix="spectrum-desk-",
                dir=runtime if runtime and Path(runtime).is_dir() else None,
            )
        )
        os.chmod(self.runtime, 0o700)
        self.endpoint = "ipc://" + str(self.runtime / "control.sock")
        try:
            self.module = pactl(
                "load-module",
                "module-null-sink",
                "sink_name=" + self.bus,
                "sink_properties=device.description=Spectrum_Desk_EQ",
                "rate=48000",
                "channels=2",
            )
            filters = [
                f"equalizer@band{i}=f={frequency}:t=o:w=1:g={self.gains[i]:.3f}"
                for i, frequency in enumerate(FREQUENCIES)
            ]
            headroom = 10 ** (-max(0, max(self.gains)) / 20)
            filters += [
                f"volume@headroom=volume={headroom:.8f}",
                "alimiter=limit=0.98:level=0:latency=1",
                "azmq=bind_address='" + self.endpoint.replace(":", "\\:") + "'",
            ]
            cache = Path.home() / ".cache/spectrum-desk"
            cache.mkdir(parents=True, exist_ok=True)
            self.log_path = cache / "engine.log"
            self.log = self.log_path.open("w")
            arguments = [
                "ffmpeg",
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "warning",
                "-f",
                "pulse",
                "-sample_rate",
                "48000",
                "-channels",
                "2",
                "-fragment_size",
                "4096",
                "-i",
                self.bus + ".monitor",
                "-af",
                ",".join(filters),
                "-ac",
                "2",
                "-ar",
                "48000",
                "-c:a",
                "pcm_f32le",
                "-f",
                "pulse",
                "-name",
                "SpectrumDesk",
                "-device",
                target,
                "-stream_name",
                "Spectrum Desk DSP",
                "-buffer_duration",
                "30",
                "-prebuf",
                "0",
                "Spectrum Desk DSP",
            ]
            self.process = subprocess.Popen(
                arguments,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=self.log,
                start_new_session=True,
            )
            for _ in range(40):
                if self.process.poll() is not None:
                    raise RuntimeError(
                        self.log_path.read_text()[-1500:] or "The audio engine stopped."
                    )
                if (self.runtime / "control.sock").exists():
                    break
                time.sleep(0.075)
            else:
                raise RuntimeError("The equalizer control socket was not ready.")
            marker = self.runtime / "active"
            marker.touch()
            self.guardian = subprocess.Popen(
                [
                    sys.executable,
                    str(Path(__file__).with_name("audio_guard.py")),
                    str(os.getpid()),
                    str(self.process.pid),
                    str(marker),
                    self.bus,
                    str(self.module),
                    self.original,
                    target,
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            if route:
                own_stream = None
                for _ in range(30):
                    for item in json.loads(pactl("-f", "json", "list", "sink-inputs")):
                        if self.is_dsp_stream(item):
                            own_stream = item["index"]
                            break
                    if own_stream is not None:
                        break
                    time.sleep(0.05)
                if own_stream is None:
                    raise RuntimeError("The processed output stream was not created.")
                # Default-device policy can move even explicitly connected streams.
                pactl("set-sink-input-mute", own_stream, "1")
                pactl("set-default-sink", self.bus)
                target_index = next(
                    item["index"] for item in sinks() if item["name"] == target
                )
                for item in json.loads(pactl("-f", "json", "list", "sink-inputs")):
                    if self.is_dsp_stream(item):
                        pactl("move-sink-input", item["index"], target)
                    elif item["sink"] == target_index:
                        pactl("move-sink-input", item["index"], self.bus, check=False)
                time.sleep(0.1)
                self.pin_output()
                pactl("set-sink-input-mute", own_stream, "0")
            self.controller = threading.Thread(target=self.control, daemon=True)
            self.controller.start()
        except Exception:
            self.stop()
            raise

    def is_dsp_stream(self, item):
        properties = item.get("properties", {})
        return self.process is not None and str(
            properties.get("application.process.id")
        ) == str(self.process.pid)

    def pin_output(self):
        target_index = next(
            item["index"] for item in sinks() if item["name"] == self.target
        )
        for item in json.loads(pactl("-f", "json", "list", "sink-inputs")):
            if self.is_dsp_stream(item) and item["sink"] != target_index:
                pactl("move-sink-input", item["index"], self.target)

    def control(self):
        context = zmq.Context()
        socket = context.socket(zmq.REQ)
        socket.setsockopt(zmq.LINGER, 0)
        socket.setsockopt(zmq.RCVTIMEO, 600)
        socket.setsockopt(zmq.SNDTIMEO, 600)
        socket.connect(self.endpoint)
        sent = list(self.gains)
        last_route_check = 0.0
        try:
            while not self.stopped.wait(0.08):
                if time.monotonic() - last_route_check > 0.5:
                    self.pin_output()
                    last_route_check = time.monotonic()
                current = list(self.gains)
                for index, value in enumerate(current):
                    if abs(value - sent[index]) < 0.001:
                        continue
                    socket.send_string(f"equalizer@band{index} gain {value:.3f}")
                    reply = socket.recv_string()
                    if not reply.startswith("0 "):
                        raise RuntimeError(
                            "The equalizer rejected a band adjustment: " + reply
                        )
                if current != sent:
                    value = 10 ** (-max(0, max(current)) / 20)
                    socket.send_string(f"volume@headroom volume {value:.8f}")
                    reply = socket.recv_string()
                    if not reply.startswith("0 "):
                        raise RuntimeError(
                            "The equalizer rejected a headroom adjustment."
                        )
                    sent = current
        except (
            zmq.ZMQError,
            RuntimeError,
            StopIteration,
            OSError,
            subprocess.SubprocessError,
        ) as error:
            if not self.stopped.is_set():
                self.error = "Equalizer control failed: " + str(error)
        finally:
            socket.close()
            context.term()

    def stop(self):
        self.stopped.set()
        if self.module is not None:
            restore(
                self.bus,
                self.module,
                self.original,
                self.target,
                self.process.pid if self.process else None,
            )
        if self.process:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
            self.process = None
        if self.controller and self.controller is not threading.current_thread():
            self.controller.join(timeout=2)
        if self.runtime:
            shutil.rmtree(self.runtime, ignore_errors=True)
            self.runtime = None
        if self.guardian:
            try:
                self.guardian.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.guardian.terminate()
            self.guardian = None
        if self.log:
            self.log.close()
            self.log = None
        self.module = None
