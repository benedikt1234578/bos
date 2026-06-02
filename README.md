# BOS — Benedikt Operating System

Custom x86 operating system built from scratch. No Linux, no GRUB, no HTTP.

## Features

- Real-mode bootloader with USB installer
- 32-bit protected mode kernel
- VGA Mode 0x13 (320x200, 256 colors)
- Retro games included

## Minimum Hardware

- 2010+ PC
- USB boot support or SATA/IDE disk
- PS/2 keyboard

## Build and Run

```
git clone https://github.com/benedikt1234578/bos.git
cd bos
python3 bos.py
```

This produces `bos.iso` (2 GB) — a bootable CD/USB image with boot manager, kernel, and ext4 filesystem.

## Download

Pre-built images available at your local server.
