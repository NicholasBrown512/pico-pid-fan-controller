# fan.py - 4-pin PWM fan: speed control on GP15, tach reading on GP14.
#
# Wiring: GP15 -> 100R -> IRLB8721 gate; drain -> fan PWM (pin 4).
# The MOSFET INVERTS the signal: Pico pin high = fan PWM line pulled low.
# So to give the fan a duty d, the Pico pin outputs (1 - d).

from machine import Pin, PWM
import time

PWM_PIN = 15
TACH_PIN = 14
PWM_FREQ = 25_000          # Intel 4-wire fan spec
PULSES_PER_REV = 2         # standard PC fan tach


class Fan:
    def __init__(self, pwm_pin=PWM_PIN, tach_pin=TACH_PIN):
        self._pwm = PWM(Pin(pwm_pin))
        self._pwm.freq(PWM_FREQ)
        self._pulses = 0
        self._last_ms = time.ticks_ms()
        self._rpm = 0.0
        self.duty = 0.0
        self._tach = Pin(tach_pin, Pin.IN)   # external 10k pull-up to 3.3 V
        self._tach.irq(trigger=Pin.IRQ_FALLING, handler=self._on_pulse)
        self.set_duty(1.0)                   # start at full speed (safe)

    def _on_pulse(self, pin):
        self._pulses += 1

    def set_duty(self, duty):
        """duty: 0.0 (off) to 1.0 (full speed), as the fan sees it."""
        duty = min(max(duty, 0.0), 1.0)
        self.duty = duty
        pin_duty = 1.0 - duty                # undo the MOSFET inversion
        self._pwm.duty_u16(int(pin_duty * 65535))

    def rpm(self):
        """Average RPM since the last call. Call about once per second."""
        now = time.ticks_ms()
        dt = time.ticks_diff(now, self._last_ms) / 1000
        if dt <= 0:
            return self._rpm
        pulses = self._pulses
        self._pulses = 0
        self._last_ms = now
        self._rpm = pulses / PULSES_PER_REV / dt * 60
        return self._rpm
