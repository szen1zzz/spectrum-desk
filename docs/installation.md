# Installation

Supported distribution targets match Spotify Block Lyrics: Arch Linux, Manjaro, Debian 13, Ubuntu 24.04 and 26.04, Parrot OS, and NixOS. Distribution container jobs verify installation, imports, and tests. Containers do not validate desktop sessions, audio hardware, Bluetooth, or X11 behavior. Check the latest Actions results before relying on a particular target.

## Debian, Ubuntu and Parrot OS

```sh
sudo apt update
sudo apt install python3 python3-venv pipx pulseaudio-utils ffmpeg rxvt-unicode
pipx install ./dist/spectrum_desk-0.1.0-py3-none-any.whl
spectrum-desk
```

Download the wheel from Releases first. PipeWire must expose its PulseAudio compatibility service. FFmpeg must support PulseAudio and azmq.

## Arch Linux and Manjaro

```sh
sudo pacman -Syu
sudo pacman -S --needed python python-pipx libpulse ffmpeg rxvt-unicode
pipx install ./dist/spectrum_desk-0.1.0-py3-none-any.whl
spectrum-desk
```

## NixOS

```sh
nix-build
./result/bin/spectrum-desk
```

Run inside your graphical session. A working PulseAudio compatible session is required. Run directly in a UTF-8 terminal, or install urxvt for automatic terminal launching.

## Source installation

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
spectrum-desk
```

## Removal

```sh
pipx uninstall spectrum-desk
```

User preferences remain until explicitly removed. Quit Spectrum Desk before removal so it can restore audio routing.
