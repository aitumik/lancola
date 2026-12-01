# SH1106 1.3" 128x64 OLED
# Wiring: GND -> GND, VCC -> 3V3, SDA -> GPIO 21, SCL -> GPIO 22
# Install: mpremote mip install github:aitumik/lancola/drivers/sh1106

from time import ticks_ms, ticks_diff, sleep_ms
from sh1106 import SH1106

oled = SH1106()      # defaults: SDA 21, SCL 22, address 0x3C

start = ticks_ms()
while True:
    t = ticks_diff(ticks_ms(), start) // 1000
    h, m, s = t // 3600, (t // 60) % 60, t % 60

    oled.clear()
    oled.rect(0, 0, 128, 64)                        # border
    oled.text("UPTIME", 46, 5)                      # title
    oled.text("%02d:%02d:%02d" % (h, m, s), 16, 22, 2)  # big clock
    oled.rect(10, 46, 108, 8)                       # bar outline
    oled.rect(12, 48, s * 104 // 59, 4, fill=True)  # bar fill
    oled.show()
    sleep_ms(200)
