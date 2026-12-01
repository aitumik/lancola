from time import sleep_ms
from machine import Pin, I2C

# The first byte of an I2C write picks the controller register:
# 0x00 = command stream, 0x40 = display data stream.
COMMAND = b"\x00"
DATA = b"\x40"

# The SH1106 has 132 columns of RAM but the panel shows only 128. Most
# modules place the visible area at column 2, so screen x=0 must address
# RAM column 2. Try 0 or 4 if your screen looks shifted.
COL_OFFSET = 2

# 5x7 font, one tuple of 5 column bytes per character. Bit 0 is the top
# pixel, bit 6 the bottom. Missing characters print as '?'.
FONT = {
    " ": (0x00, 0x00, 0x00, 0x00, 0x00),
    "!": (0x00, 0x00, 0x5F, 0x00, 0x00),
    '"': (0x00, 0x07, 0x00, 0x07, 0x00),
    "#": (0x14, 0x7F, 0x14, 0x7F, 0x14),
    "$": (0x24, 0x2A, 0x7F, 0x2A, 0x12),
    "%": (0x23, 0x13, 0x08, 0x64, 0x62),
    "&": (0x36, 0x49, 0x55, 0x22, 0x50),
    "'": (0x00, 0x05, 0x03, 0x00, 0x00),
    "(": (0x00, 0x1C, 0x22, 0x41, 0x00),
    ")": (0x00, 0x41, 0x22, 0x1C, 0x00),
    "*": (0x14, 0x08, 0x3E, 0x08, 0x14),
    "+": (0x08, 0x08, 0x3E, 0x08, 0x08),
    ",": (0x00, 0x50, 0x30, 0x00, 0x00),
    "-": (0x08, 0x08, 0x08, 0x08, 0x08),
    ".": (0x00, 0x60, 0x60, 0x00, 0x00),
    "/": (0x20, 0x10, 0x08, 0x04, 0x02),
    "0": (0x3E, 0x51, 0x49, 0x45, 0x3E),
    "1": (0x00, 0x42, 0x7F, 0x40, 0x00),
    "2": (0x42, 0x61, 0x51, 0x49, 0x46),
    "3": (0x21, 0x41, 0x45, 0x4B, 0x31),
    "4": (0x18, 0x14, 0x12, 0x7F, 0x10),
    "5": (0x27, 0x45, 0x45, 0x45, 0x39),
    "6": (0x3C, 0x4A, 0x49, 0x49, 0x30),
    "7": (0x01, 0x71, 0x09, 0x05, 0x03),
    "8": (0x36, 0x49, 0x49, 0x49, 0x36),
    "9": (0x06, 0x49, 0x49, 0x29, 0x1E),
    ":": (0x00, 0x36, 0x36, 0x00, 0x00),
    ";": (0x00, 0x56, 0x36, 0x00, 0x00),
    "<": (0x08, 0x14, 0x22, 0x41, 0x00),
    "=": (0x14, 0x14, 0x14, 0x14, 0x14),
    ">": (0x00, 0x41, 0x22, 0x14, 0x08),
    "?": (0x02, 0x01, 0x51, 0x09, 0x06),
    "@": (0x32, 0x49, 0x79, 0x41, 0x3E),
    "A": (0x7E, 0x11, 0x11, 0x11, 0x7E),
    "B": (0x7F, 0x49, 0x49, 0x49, 0x36),
    "C": (0x3E, 0x41, 0x41, 0x41, 0x22),
    "D": (0x7F, 0x41, 0x41, 0x22, 0x1C),
    "E": (0x7F, 0x49, 0x49, 0x49, 0x41),
    "F": (0x7F, 0x09, 0x09, 0x09, 0x01),
    "G": (0x3E, 0x41, 0x49, 0x49, 0x7A),
    "H": (0x7F, 0x08, 0x08, 0x08, 0x7F),
    "I": (0x00, 0x41, 0x7F, 0x41, 0x00),
    "J": (0x20, 0x40, 0x41, 0x3F, 0x01),
    "K": (0x7F, 0x08, 0x14, 0x22, 0x41),
    "L": (0x7F, 0x40, 0x40, 0x40, 0x40),
    "M": (0x7F, 0x02, 0x0C, 0x02, 0x7F),
    "N": (0x7F, 0x04, 0x08, 0x10, 0x7F),
    "O": (0x3E, 0x41, 0x41, 0x41, 0x3E),
    "P": (0x7F, 0x09, 0x09, 0x09, 0x06),
    "Q": (0x3E, 0x41, 0x51, 0x21, 0x5E),
    "R": (0x7F, 0x09, 0x19, 0x29, 0x46),
    "S": (0x46, 0x49, 0x49, 0x49, 0x31),
    "T": (0x01, 0x01, 0x7F, 0x01, 0x01),
    "U": (0x3F, 0x40, 0x40, 0x40, 0x3F),
    "V": (0x1F, 0x20, 0x40, 0x20, 0x1F),
    "W": (0x3F, 0x40, 0x38, 0x40, 0x3F),
    "X": (0x63, 0x14, 0x08, 0x14, 0x63),
    "Y": (0x07, 0x08, 0x70, 0x08, 0x07),
    "Z": (0x61, 0x51, 0x49, 0x45, 0x43),
    "[": (0x00, 0x7F, 0x41, 0x41, 0x00),
    "\\": (0x02, 0x04, 0x08, 0x10, 0x20),
    "]": (0x00, 0x41, 0x41, 0x7F, 0x00),
    "^": (0x04, 0x02, 0x01, 0x02, 0x04),
    "_": (0x40, 0x40, 0x40, 0x40, 0x40),
    "`": (0x00, 0x01, 0x02, 0x04, 0x00),
}


class SH1106:
    """128x64 SH1106 OLED over I2C.

    Draw into an in-memory buffer with pixel(), rect(), line() and text(),
    then call show() to copy the whole buffer to the screen.

    scl, sda: I2C pins (default 22, 21)
    addr:     I2C address, usually 0x3C (some modules use 0x3D)
    offset:   RAM column of the first visible pixel (usually 2)
    """

    def __init__(self, scl=22, sda=21, addr=0x3C, freq=400000,
                 width=128, height=64, offset=COL_OFFSET):
        self.i2c = I2C(0, scl=Pin(scl), sda=Pin(sda), freq=freq)
        self.addr = addr
        self.width = width
        self.height = height
        self.pages = height // 8
        self.offset = offset
        self.buf = bytearray(width * self.pages)
        self.start()

    def scan(self):
        print("connected devices : ", [hex(d) for d in self.i2c.scan()])

    def cmd(self, *values):
        """Send one or more command bytes."""
        self.i2c.writeto(self.addr, COMMAND + bytes(values))

    def start(self):
        """Power up and configure the controller."""
        sleep_ms(100)                    # let the panel supply settle
        self.cmd(0xAE)                   # display off while configuring
        self.cmd(0xD5, 0x80)             # clock divide / oscillator
        self.cmd(0xA8, self.height - 1)  # multiplex ratio (lines - 1)
        self.cmd(0xD3, 0x00)             # display offset 0
        self.cmd(0x40)                   # display start line 0
        self.cmd(0xAD, 0x8B)             # charge pump on (internal DC-DC)
        self.cmd(0x32)                   # charge pump voltage
        self.cmd(0xA1)                   # segment remap: column 127 = SEG0
        self.cmd(0xC8)                   # COM scan direction reversed
        self.cmd(0xDA, 0x12 if self.height > 32 else 0x02)  # COM pins layout
        self.cmd(0x81, 0xBF)             # contrast
        self.cmd(0xD9, 0x22)             # pre-charge period
        self.cmd(0xDB, 0x40)             # VCOMH deselect level
        self.cmd(0xA4)                   # display follows RAM
        self.cmd(0xA6)                   # normal (not inverted)
        self.cmd(0x2E)                   # no scrolling
        self.clear()
        self.show()
        self.cmd(0xAF)                   # display on

    def show(self):
        """Copy the buffer to the screen, one page at a time."""
        for page in range(self.pages):
            # Page addressing mode: set page, then both column halves.
            self.cmd(0xB0 | page,
                     0x00 | (self.offset & 0x0F),
                     0x10 | ((self.offset >> 4) & 0x0F))
            start = page * self.width
            self.i2c.writeto(self.addr,
                             DATA + self.buf[start:start + self.width])

    def contrast(self, value):
        """Set brightness, 0 (dim) to 255 (bright)."""
        self.cmd(0x81, value & 0xFF)

    def invert(self, on=True):
        """Swap black and white."""
        self.cmd(0xA7 if on else 0xA6)

    def power(self, on=True):
        """Turn the display on or off."""
        self.cmd(0xAF if on else 0xAE)

    def clear(self):
        """Blank the buffer. Call show() to blank the screen."""
        self.buf[:] = bytes(len(self.buf))

    def pixel(self, x, y, on=1):
        """Set (on=1) or clear (on=0) one pixel. Off-screen points are ignored."""
        if 0 <= x < self.width and 0 <= y < self.height:
            i = (y >> 3) * self.width + x   # which byte
            bit = 1 << (y & 7)              # which bit in it
            if on:
                self.buf[i] |= bit
            else:
                self.buf[i] &= ~bit

    def rect(self, x, y, w, h, fill=False):
        """Rectangle at x, y. fill=True draws a solid block."""
        for i in range(w):
            for j in range(h):
                if fill or i in (0, w - 1) or j in (0, h - 1):
                    self.pixel(x + i, y + j)

    def line(self, x0, y0, x1, y1):
        """Straight line between two points (Bresenham)."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.pixel(x0, y0)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def text(self, s, x, y, scale=1):
        """Draw text with the 5x7 font (5 columns + 1 pixel gap).

        Only uppercase letters, digits and symbols are in the font.
        scale=2 draws each pixel as a 2x2 block.
        """
        for ch in str(s).upper():
            cols = FONT.get(ch, FONT["?"])
            for cx, bits in enumerate(cols):
                for cy in range(7):
                    if bits >> cy & 1:
                        for dx in range(scale):
                            for dy in range(scale):
                                self.pixel(x + cx * scale + dx,
                                           y + cy * scale + dy)
            x += 6 * scale
