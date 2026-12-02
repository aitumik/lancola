from machine import Pin, Timer
from time import ticks_us, ticks_diff
from array import array

# Key codes for the kit's 17-key remote (NEC protocol).
# If a key prints "unknown", run examples/ir_nec_demo.py, note its code
# and add it here.
KEYS = {
    0x46: "UP", 0x15: "DOWN", 0x44: "LEFT", 0x43: "RIGHT", 0x40: "OK",
    0x16: "1", 0x19: "2", 0x0D: "3",
    0x0C: "4", 0x18: "5", 0x5E: "6",
    0x08: "7", 0x1C: "8", 0x5A: "9",
    0x42: "*", 0x52: "0", 0x4A: "#",
}

# Key codes for Velxio's simulated IR remote (the 21-key Wokwi handset).
# Use it with IR(..., keys=VELXIO_KEYS) to run the same code in the simulator.
VELXIO_KEYS = {
    0xA2: "POWER", 0xE2: "MENU", 0x22: "TEST",
    0x02: "PLUS", 0x98: "MINUS", 0xC2: "BACK",
    0xE0: "PREV", 0xA8: "PLAY", 0x90: "NEXT",
    0xB0: "C",
    0x68: "0", 0x30: "1", 0x18: "2",
    0x7A: "3", 0x10: "4", 0x38: "5",
    0x5A: "6", 0x42: "7", 0x4A: "8", 0x52: "9",
}

# Key codes for a TCL TV remote (NEC protocol).
# Use it with IR(..., keys=TCL_KEYS).
TCL_KEYS = {
    0x54: "POWER", 0xC5: "INPUT", 0x10: "HOME", 0xE4: "BACK",
    0xF3: "SETTINGS", 0x3C: "INFO", 0x37: "APPS",
    0x9A: "UP", 0x1A: "DOWN", 0x6A: "LEFT", 0xEA: "RIGHT", 0x2F: "OK",
    0xF4: "VOLUP", 0x74: "VOLDN", 0xFC: "MUTE",
    0xB4: "CHUP", 0x34: "CHDN",
    0xA8: "PLAY", 0x98: "PAUSE", 0xF8: "STOP",
    0xB8: "REW", 0x38: "FF",
    0xF7: "NETFLIX", 0x47: "YOUTUBE", 0x83: "PRIME",
    0x00: "RED", 0x17: "GREEN", 0x27: "YELLOW", 0x1B: "BLUE",
    0x0C: "0", 0x8C: "1", 0x4C: "2", 0xCC: "3", 0x2C: "4",
    0xAC: "5", 0x6C: "6", 0xEC: "7", 0x1C: "8", 0x9C: "9",
}

# Key codes for the Jortan 300W solar flood lamp remote (NEC, address 0x01).
# Use it with IR(..., keys=JORTAN_KEYS). Work in progress.
JORTAN_KEYS = {
    0x0B: "ON", 0x07: "ON2", 0x09: "OFF",
    0x40: "MODE1", 0x44: "MODE2", 0x48: "MODE3",
    0x01: "A", 0x04: "C", 0x05: "D", 0x0F: "N",
}

REPEAT = -1  # code reported while a key is held down


class IR:
    """IR receiver for NEC remotes.

    The receiver output goes LOW while it sees infrared light. Every edge
    is timestamped by a pin interrupt; 80 ms after the first edge a timer
    decodes the whole message, so your own code never has to wait.

    A NEC message is:
      9 ms pulse, 4.5 ms gap, then 32 bits.
      Each bit is a 0.56 ms pulse followed by a gap:
        0.56 ms gap -> 0,  1.69 ms gap -> 1
      The 32 bits are: address, ~address, command, ~command.
    Holding a key sends a short "repeat" message instead: 9 ms pulse, 2.25 ms gap.
    """

    def __init__(self, pin=19, timer=0, keys=None):
        self.pin = Pin(pin, Pin.IN)
        self.keys = KEYS if keys is None else keys
        self.times = array("i", [0] * 70)
        self.edges = 0
        self.timer = Timer(timer)
        self.last = None        # last real command, used for repeats
        self.code = None        # newest code waiting to be read
        self.address = None
        self.callback = None
        self.pin.irq(handler=self._edge, trigger=Pin.IRQ_FALLING | Pin.IRQ_RISING)

    # ---- interrupt side: keep it tiny ----

    def _edge(self, pin):
        n = self.edges
        if n < 70:
            if n == 0:
                self.timer.init(mode=Timer.ONE_SHOT, period=80, callback=self._decode)
            self.times[n] = ticks_us()
            self.edges = n + 1

    def _width(self, i):
        return ticks_diff(self.times[i + 1], self.times[i])

    def _decode(self, timer):
        n = self.edges
        self.edges = 0
        if n < 4 or not 8000 < self._width(0) < 10000:
            return  # not a NEC start pulse: noise

        gap = self._width(1)
        if 1800 < gap < 2800:
            if self.last is None:
                return
            code = REPEAT
        elif 3800 < gap < 5200 and n >= 67:
            value = 0
            for bit in range(32):
                if self._width(3 + 2 * bit) > 1120:
                    value |= 1 << bit   # NEC sends the lowest bit first
            cmd = (value >> 16) & 0xFF
            if cmd ^ ((value >> 24) & 0xFF) != 0xFF:
                return  # checksum failed
            self.address = value & 0xFF
            self.last = cmd
            code = cmd
        else:
            return

        self.code = code
        if self.callback:
            self.callback(code)

    # ---- for students ----

    def read(self, repeat=False):
        """Newest key code, or None. Each press is returned once.

        repeat=True also returns the held key again while it is held down.
        """
        code = self.code
        self.code = None
        if code == REPEAT:
            return self.last if repeat else None
        return code

    def read_key(self, repeat=False):
        """Like read(), but returns the key name such as "OK" or "5"."""
        code = self.read(repeat)
        if code is None:
            return None
        return self.keys.get(code, "unknown 0x{:02X}".format(code))

    def on_press(self, func):
        """Call func(code) every time a message arrives (REPEAT while held)."""
        self.callback = func

    def stop(self):
        self.pin.irq(handler=None)
        self.timer.deinit()
