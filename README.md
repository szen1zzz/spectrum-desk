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

See [installation instructions](docs/installation.md) for Arch Linux, Manjaro, Debian, Ubuntu, Parrot OS and NixOS. Download source distributions or Python wheels from [Releases](https://github.com/szen1zzz/spectrum-desk/releases). This is beta software. Distribution jobs verify packages and imports; real desktop integration still requires testing.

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
