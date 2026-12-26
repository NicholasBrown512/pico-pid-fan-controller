# sensor.py - DS18B20 temperature sensor on GP22 (1-Wire).
#
# Wiring: DQ -> GP22 with a 4.7k pull-up to 3.3 V; VDD -> 3.3 V; GND -> GND.
# A 12-bit conversion takes up to 750 ms, so this class is non-blocking:
# read() returns the result of the conversion started on the PREVIOUS call
# and immediately starts the next one. Call it once per second.

from machine import Pin
import onewire
import ds18x20

SENSOR_PIN = 22


class TempSensor:
    def __init__(self, pin=SENSOR_PIN):
        self._ds = ds18x20.DS18X20(onewire.OneWire(Pin(pin)))
        roms = self._ds.scan()
        if not roms:
            raise RuntimeError("No DS18B20 found on GP22 - check wiring and pull-up")
        self._rom = roms[0]
        self._ds.convert_temp()      # start the first conversion

    def read(self):
        """Temperature in deg C from the last conversion, or None on error."""
        try:
            t = self._ds.read_temp(self._rom)
        except Exception:
            t = None
        self._ds.convert_temp()      # start the next conversion
        if t is None or t == 85.0:   # 85.0 is the DS18B20 power-on default
            return None
        return t
