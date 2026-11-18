#!/usr/bin/env python3
"""Minimal ST7789 (240x320, SPI) panel test program for the Oz64.

Drives the panel in userspace over /dev/spidev3.0 with DC on gpiochip0
line 18 (pad A18) and RST on line 19 (pad A19) -- note the device tree
node claims reset = pad A28, but this board is wired to A19, so override
with --rst if needed. All pins are on gpiochip0 == 3020000.gpio (DT
phandle 7). SPI3 data/clock/CS are on pads B13/B14/B15/B16.

The device tree sets `spi-cpha` + `spi-cpol`, i.e. SPI mode 3.

No framebuffer driver is used: spidev is bound to spi3.0 and this script
bit-bangs the controller directly. `spidev` is built into the kernel and
its modalias matcher rejects the `sitronix,st7789x` compatible, so if the
device node has no driver bound, force it with:

    echo spidev | sudo tee /sys/bus/spi/devices/spi3.0/driver_override
    echo spi3.0 | sudo tee /sys/bus/spi/drivers/spidev/bind

Examples:
    sudo python3 st7789.py fill red
    sudo python3 st7789.py bars
    sudo python3 st7789.py text "Hello Oz64"
"""

import argparse
import time

try:
    import spidev
except ImportError:
    raise SystemExit("missing python3-spidev (apt install python3-spidev)")

try:
    import gpiod
except ImportError:
    raise SystemExit("missing python3-libgpiod (apt install python3-libgpiod)")

_GPIOCHIP = "/dev/gpiochip0"  # 3020000.gpio == DT phandle 7 (the SPI panel's bank)
_DC = 18   # pad A18 (DT: dc = <7 18 0>)
_RST = 19  # pad A19 (wired here; DT says 28 == pad A28)
_SPI_BUS, _SPI_DEV = 3, 0

WIDTH, HEIGHT = 240, 320
OFFSET_X, OFFSET_Y = 0, 0  # 240x320 panel: no visible-RAM offset needed


def _open_gpiochip():
    return gpiod.Chip(_GPIOCHIP)


class ST7789:
    def __init__(self, speed_hz=24_000_000, rotate=0, dc=_DC, rst=_RST, mode=3,
                 controller="st7789"):
        self._dc = dc
        self._rst = rst
        self._controller = controller
        self.spi = spidev.SpiDev()
        self.spi.open(_SPI_BUS, _SPI_DEV)
        self.spi.max_speed_hz = speed_hz
        self.spi.mode = mode  # DT sets spi-cpha + spi-cpol -> mode 3

        self.chip = _open_gpiochip()
        settings = gpiod.LineSettings(direction=gpiod.line.Direction.OUTPUT)
        self.lines = self.chip.request_lines(
            consumer="st7789",
            config={dc: settings, rst: settings},
            output_values={dc: gpiod.line.Value.INACTIVE,
                           rst: gpiod.line.Value.INACTIVE},
        )
        self._rotate = rotate
        self._reset()
        self._init_panel()

    def _set_dc(self, high):
        self.lines.set_value(
            self._dc, gpiod.line.Value.ACTIVE if high else gpiod.line.Value.INACTIVE
        )

    def _cmd(self, *cmds):
        self._set_dc(False)
        self.spi.writebytes(list(cmds))

    def _data(self, payload):
        self._set_dc(True)
        for i in range(0, len(payload), 4096):
            self.spi.writebytes(payload[i:i + 4096])

    def _reset(self):
        self.lines.set_value(self._rst, gpiod.line.Value.ACTIVE)
        time.sleep(0.02)
        self.lines.set_value(self._rst, gpiod.line.Value.INACTIVE)
        time.sleep(0.12)

    def _init_panel(self):
        if self._controller == "st7796":
            self._init_st7796()
        else:
            self._init_st7789()

    def _init_st7789(self):
        self._cmd(0x01)                 # software reset
        time.sleep(0.15)
        self._cmd(0x11)                 # sleep out
        time.sleep(0.12)
        self._cmd(0x3A, 0x55)           # colour mode: 16-bit RGB565
        self._cmd(0x36, 0x00 if self._rotate == 0 else 0x60)  # MADCTL
        self._cmd(0x21)                 # inversion on (panel default)
        self._cmd(0xB2, 0x0C, 0x0C, 0x00, 0x33, 0x33)  # porch
        self._cmd(0xB7, 0x35)           # gate control
        self._cmd(0xBB, 0x19)           # VCOM
        self._cmd(0xC0, 0x2C)           # LCM
        self._cmd(0xC2, 0x01)           # VDV/VRH enable
        self._cmd(0xC3, 0x12)           # VRH
        self._cmd(0xC4, 0x20)           # VDV
        self._cmd(0xC6, 0x0F)           # frame rate
        self._cmd(0xD0, 0xA4, 0xA1)     # power control
        self._cmd(0xE0, 0xD0, 0x04, 0x0D, 0x11, 0x13, 0x2B, 0x3F,
                  0x54, 0x4C, 0x18, 0x0D, 0x0B, 0x1F, 0x23)  # gamma+
        self._cmd(0xE1, 0xD0, 0x04, 0x0C, 0x11, 0x13, 0x2C, 0x3F,
                  0x44, 0x51, 0x2F, 0x1F, 0x1F, 0x20, 0x23)  # gamma-
        self._cmd(0x29)                 # display on

    def _init_st7796(self):
        self._cmd(0x01)                 # software reset
        time.sleep(0.12)
        self._cmd(0x11)                 # sleep out
        time.sleep(0.12)
        self._cmd(0x36, 0x00 if self._rotate == 0 else 0x60)  # MADCTL
        self._cmd(0x3A, 0x55)           # pixel format: 16-bit RGB565
        self._cmd(0xF0, 0xC3)           # command set control
        self._cmd(0xF0, 0x96)           # command set control
        self._cmd(0xB4, 0x01)           # display inversion control
        self._cmd(0xB6, 0x80, 0x02, 0x3B)  # display function control
        self._cmd(0xB5, 0x02, 0x03, 0x00, 0x04)  # VCOM
        self._cmd(0xB1, 0x80, 0x10)     # frame rate control
        self._cmd(0xB7, 0xC6)           # entry mode set
        self._cmd(0xC2, 0x15)           # power control 3
        self._cmd(0xC5, 0x1C)           # VCOM control
        self._cmd(0xE4, 0x55)           # ?
        self._cmd(0x36, 0x48)           # MADCTL: BGR + landscape
        self._cmd(0x38)                 # idle mode off
        self._cmd(0x21)                 # inversion on (IPS panel default)
        self._cmd(0xE0, 0xF0, 0x09, 0x0B, 0x06, 0x04, 0x15,
                  0x2F, 0x54, 0x42, 0x3C, 0x17, 0x14, 0x18, 0x1B)  # gamma+
        self._cmd(0xE1, 0xF0, 0x09, 0x0B, 0x06, 0x04, 0x03,
                  0x2D, 0x43, 0x42, 0x3B, 0x16, 0x14, 0x17, 0x1B)  # gamma-
        self._cmd(0xF0, 0x3C)           # command set control
        self._cmd(0xF0, 0x69)           # command set control
        self._cmd(0x13)                 # normal display mode on
        time.sleep(0.12)
        self._cmd(0x11)                 # sleep out
        time.sleep(0.12)
        self._cmd(0x29)                 # display on
        time.sleep(0.05)

    def _set_window(self, x, y, w, h):
        x += OFFSET_X
        y += OFFSET_Y
        self._cmd(0x2A, x >> 8, x & 0xFF, (x + w - 1) >> 8, (x + w - 1) & 0xFF)
        self._cmd(0x2B, y >> 8, y & 0xFF, (y + h - 1) >> 8, (y + h - 1) & 0xFF)
        self._cmd(0x2C)  # memory write

    def fill(self, rgb):
        r, g, b = rgb
        px = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
        row = bytes([px >> 8, px & 0xFF]) * WIDTH
        self._set_window(0, 0, WIDTH, HEIGHT)
        for _ in range(HEIGHT):
            self._data(row)

    def bars(self):
        colours = [(255, 0, 0), (0, 255, 0), (0, 0, 255),
                   (255, 255, 0), (255, 255, 255), (0, 0, 0)]
        band = HEIGHT // len(colours)
        for i, c in enumerate(colours):
            self._fill_rect(0, i * band, WIDTH, band, c)

    def _fill_rect(self, x, y, w, h, rgb):
        r, g, b = rgb
        px = ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)
        row = bytes([px >> 8, px & 0xFF]) * w
        self._set_window(x, y, w, h)
        for _ in range(h):
            self._data(row)

    def pixel(self, x, y, rgb):
        self._fill_rect(x, y, 1, 1, rgb)

    def close(self):
        self.lines.release()
        self.chip.close()
        self.spi.close()


# 5x7 font reused from the SSD1306 example (scaled up for visibility here).
_F = {
    " ": ["     "] * 7,
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#...#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#...#", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "#...#", ".###."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "?": [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
}
_GLYPH_W, _GLYPH_H, _SCALE = 5, 7, 4
_ADVANCE = (_GLYPH_W + 1) * _SCALE


def draw_text(dev, x, y, s, rgb=(255, 255, 255)):
    for ch in s:
        rows = _F.get(ch.upper(), _F["?"])
        for cy in range(_GLYPH_H):
            for cx in range(_GLYPH_W):
                if rows[cy][cx] == "#":
                    dev._fill_rect(x + cx * _SCALE, y + cy * _SCALE,
                                   _SCALE, _SCALE, rgb)
        x += _ADVANCE
    return x


_COLOURS = {
    "red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255),
    "white": (255, 255, 255), "black": (0, 0, 0), "cyan": (0, 255, 255),
    "magenta": (255, 0, 255), "yellow": (255, 255, 0),
}


def _parse_colour(s):
    if s in _COLOURS:
        return _COLOURS[s]
    if s.startswith("#") and len(s) == 7:
        return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
    raise argparse.ArgumentTypeError(f"unknown colour: {s}")


def main(argv=None):
    p = argparse.ArgumentParser(description="ST7789 SPI LCD test")
    p.add_argument("--speed", type=int, default=24_000_000,
                   help="SPI clock Hz (DT says max 48000000)")
    p.add_argument("--rotate", type=int, choices=(0, 180), default=0)
    p.add_argument("--dc", type=int, default=_DC,
                   help="gpiochip0 line for DC (default %(default)s = pad A18)")
    p.add_argument("--rst", type=int, default=_RST,
                   help="gpiochip0 line for RST (default %(default)s = pad A19)")
    p.add_argument("--mode", type=int, choices=(0, 1, 2, 3), default=3,
                   help="SPI mode (DT: spi-cpha+cpol -> 3)")
    p.add_argument("--controller", choices=("st7789", "st7796"), default="st7796",
                   help="panel controller (default st7796)")
    sub = p.add_subparsers(dest="cmd", required=True)

    pc = sub.add_parser("fill")
    pc.add_argument("colour", type=_parse_colour)

    sub.add_parser("bars")

    pt = sub.add_parser("text")
    pt.add_argument("text")
    pt.add_argument("--colour", type=_parse_colour, default=(255, 255, 255))

    args = p.parse_args(argv)

    dev = ST7789(speed_hz=args.speed, rotate=args.rotate,
                 dc=args.dc, rst=args.rst, mode=args.mode,
                 controller=args.controller)
    try:
        if args.cmd == "fill":
            dev.fill(args.colour)
            print(f"filled {WIDTH}x{HEIGHT} {args.colour}")
        elif args.cmd == "bars":
            dev.bars()
            print("drawing colour bars")
        elif args.cmd == "text":
            dev.fill((0, 0, 0))
            draw_text(dev, 10, HEIGHT // 2 - 16, args.text, args.colour)
            print(f"showed {args.text!r}")
    finally:
        dev.close()


if __name__ == "__main__":
    main()
