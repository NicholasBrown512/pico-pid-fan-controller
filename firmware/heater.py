# heater.py - 20 ohm 25 W power resistor switched by an IRLB8721 on GP16.
#
# Wiring: GP16 -> 100R -> IRLB8721 gate (10k gate pull-down to GND);
# +12 V -> 20R heater -> drain; source -> GND.
# Not inverted: Pico pin high = heater on.

from machine import Pin, PWM

HEATER_PIN = 16
PWM_FREQ = 100             # slow is fine: the resistor's thermal mass averages it
MAX_POWER = 1.0            # cap as a fraction (set below 1.0 to limit heat)


class Heater:
    def __init__(self, pin=HEATER_PIN, max_power=MAX_POWER):
        self._pwm = PWM(Pin(pin))
        self._pwm.freq(PWM_FREQ)
        self.max_power = max_power
        self.power = 0.0
        self.off()

    def set_power(self, power):
        """power: 0.0 (off) to 1.0 (full 7.2 W), limited to max_power."""
        power = min(max(power, 0.0), self.max_power)
        self.power = power
        self._pwm.duty_u16(int(power * 65535))

    def off(self):
        self.set_power(0.0)
