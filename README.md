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
git clone https://github.com/benedikt/bos.git
cd bos
python3 bos.py
python3 bos.py run
```

This produces `bos.img` (1 GB) — a bootable disk image with boot manager, kernel, and ext4 filesystem.

## Installation

1. Boot `bos.img` from USB (e.g. `dd if=bos.img of=/dev/sdX`)
2. Select **Install** from the boot menu
3. Choose target disk
4. Confirm — BOS is written to the disk

## Download

Pre-built images available at [bos.benedikt.is](https://bos.benedikt.is) (or your local server).
