# Spectrum Desk

[![Tests](https://github.com/szen1zzz/spectrum-desk/actions/workflows/tests.yml/badge.svg)](https://github.com/szen1zzz/spectrum-desk/actions/workflows/tests.yml)
[![Security checks](https://github.com/szen1zzz/spectrum-desk/actions/workflows/security.yml/badge.svg)](https://github.com/szen1zzz/spectrum-desk/actions/workflows/security.yml)
![License](https://img.shields.io/badge/license-MIT-silver)
![Platform](https://img.shields.io/badge/platform-Linux-black)

A terminal audio visualizer and ten band equalizer for Linux.

## Demonstration

![Animated application demonstration](assets/demo.gif)

The animation uses a generated test signal. It demonstrates solid block bars, hiding the equalizer controls while the processing state remains active, and changing the interface color. It contains no captured audio or music.

## Features

Solid block spectrum bars, ten equalizer bands, live gain adjustment, presets, a visualizer only view, and saved colors. Press V to hide controls while the equalizer continues processing. W/S select a band; A/D adjust gain; E toggles processing; C opens colors; Q restores normal routing and exits.

## Screenshots

| Equalizer and spectrum | Visualizer only view |
| :---: | :---: |
| ![Spectrum Desk with equalizer controls](assets/screenshot.png) | ![Spectrum Desk with the equalizer controls hidden](assets/visualizer-only.png) |

The images use the application's terminal layout renderer with synthetic values. They demonstrate the interface rather than a hardware benchmark.

## Installation

Supported distribution targets match Spotify Block Lyrics: Arch Linux, Manjaro, Debian 13, Ubuntu 24.04 and 26.04, Parrot OS, and NixOS. Distribution container jobs verify installation, imports, and tests. Containers do not validate desktop sessions, audio hardware, Bluetooth, or X11 behavior. Check the latest Actions results before relying on a particular target.

### Debian, Ubuntu and Parrot OS

```sh
sudo apt update
sudo apt install python3 python3-venv pipx pulseaudio-utils ffmpeg rxvt-unicode
pipx install ./spectrum_desk-0.1.0-py3-none-any.whl
spectrum-desk
```

Download the wheel from Releases first. PipeWire must expose its PulseAudio compatibility service. FFmpeg must support PulseAudio and azmq.

### Arch Linux and Manjaro

```sh
sudo pacman -Syu
sudo pacman -S --needed python python-pipx libpulse ffmpeg rxvt-unicode
pipx install ./spectrum_desk-0.1.0-py3-none-any.whl
spectrum-desk
```

### NixOS

```sh
nix-build
./result/bin/spectrum-desk
```

Run inside your graphical session. A working PulseAudio compatible session is required. Run directly in a UTF-8 terminal, or install urxvt for automatic terminal launching.

### Source installation

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
spectrum-desk
```

### Removal

```sh
pipx uninstall spectrum-desk
```

User preferences remain until explicitly removed. Quit Spectrum Desk before removal so it can restore audio routing.

## Security and privacy

See [security and verification](docs/security.md), [security policy](SECURITY.md), and the current Actions results. No independent audit is claimed. Checksums and provenance attestations accompany automated releases. Runtime access is limited to the current user's desktop session and documented functionality.

## Contributors

| Contributor | Role |
| :--- | :--- |
| [szen1zzz](https://github.com/szen1zzz) | Project direction, requirements, testing and maintenance |
| [ChatGPT and Codex](https://openai.com/codex/) by OpenAI | AI assistance with implementation, documentation and tests |

See [CONTRIBUTORS.md](CONTRIBUTORS.md). AI acknowledgement is separate from GitHub's automatic contributor statistics.

## License

MIT. See [LICENSE](LICENSE).
