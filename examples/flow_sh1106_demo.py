# ZJ-DN32 water flow sensor + SH1106 OLED
#
# Flow sensor wiring:
#   Red    -> 5V (VIN)   (sensor needs 3.5-24 V, so 3.3 V is below spec)
#   Black  -> GND
#   Yellow -> GPIO 4 through a voltage divider. The output is NPN
#             open-collector, so add a pull-up on the sensor side:
#
#                 5V --[10k]--+-- yellow
#                             |
#                           [10k]
#                             |
#                 GPIO4 ------+--[20k]-- GND
#
#             Optional: 100nF from GPIO4 to GND for electrical noise.
#
# OLED wiring (I2C):
#   GND -> GND, VCC -> 3V3, SDA -> GPIO 21, SCL -> GPIO 22
#
# Install: mpremote mip install github:aitumik/lancola

from machine import Pin
import machine
import time
from sh1106 import SH1106

FLOW_PIN = 4
K_FACTOR = 1.53                     # Hz per L/min (92 pulses/L, measured)
PULSES_PER_LITRE = K_FACTOR * 60    # = 91.8

REPORT_INTERVAL_MS = 1000
NO_FLOW_TIMEOUT_US = 3_000_000      # no pulse for 3 s (below ~0.15 L/min) -> flow = 0
MIN_PULSE_GAP_US = 2_000            # ignore glitches; sensor max is ~184 Hz at 120 L/min

total_pulses = 0
first_pulse_us = 0
last_pulse_us = 0
pulses_in_window = 0

oled = SH1106()


def flow_irq(pin):
    global total_pulses, first_pulse_us, last_pulse_us, pulses_in_window
    now = time.ticks_us()
    if pulses_in_window and time.ticks_diff(now, last_pulse_us) < MIN_PULSE_GAP_US:
        return  # noise
    if pulses_in_window == 0:
        first_pulse_us = now
    last_pulse_us = now
    pulses_in_window += 1
    total_pulses += 1


def centre(s, y, scale=1):
    width = len(s) * 6 * scale - scale
    oled.text(s, (128 - width) // 2, y, scale)


flow_sensor = Pin(FLOW_PIN, Pin.IN, Pin.PULL_UP)
flow_sensor.irq(trigger=Pin.IRQ_FALLING, handler=flow_irq)

print("ZJ-DN32 flow sensor on GPIO", FLOW_PIN)

flow_lpm = 0.0
last_period_us = 0  # last known average time between pulses

while True:
    time.sleep_ms(REPORT_INTERVAL_MS)

    # Snapshot and reset the window atomically
    state = machine.disable_irq()
    n = pulses_in_window
    t_first = first_pulse_us
    t_last = last_pulse_us
    total = total_pulses
    if n > 1:
        # keep the last pulse as the start of the next window
        pulses_in_window = 1
        first_pulse_us = t_last
    machine.enable_irq(state)

    now = time.ticks_us()

    if n > 1:
        # Average period over the pulses seen in this window
        last_period_us = time.ticks_diff(t_last, t_first) / (n - 1)

    since_last = time.ticks_diff(now, t_last) if total else NO_FLOW_TIMEOUT_US

    if since_last >= NO_FLOW_TIMEOUT_US or last_period_us == 0:
        flow_lpm = 0.0
        last_period_us = 0
    else:
        # If the gap since the last pulse is already longer than the last period,
        # the flow is slowing down - use the longer gap so the reading drops quickly.
        period = max(last_period_us, since_last)
        freq_hz = 1_000_000 / period
        flow_lpm = freq_hz / K_FACTOR

    total_litres = total / PULSES_PER_LITRE

    oled.clear()
    centre("WATER FLOW", 0)
    centre("{:.2f}".format(flow_lpm), 10, 2)
    centre("L/MIN", 28)
    centre("{:.1f} L/H".format(flow_lpm * 60), 39)
    centre("TOTAL {:.3f} L".format(total_litres), 50)
    oled.show()

    print("Flow: {:6.2f} L/min | {:7.1f} L/h | Total: {:9.3f} L | pulses: {}".format(
        flow_lpm, flow_lpm * 60, total_litres, total))

# Calibration:
#   The datasheet allows +/-10%. For better accuracy, fill a container of known
#   volume (e.g. a 20 L bucket), note the 'pulses' count, then set
#   PULSES_PER_LITRE = pulses / litres and K_FACTOR = PULSES_PER_LITRE / 60.
