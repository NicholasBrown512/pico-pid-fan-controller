# main.py - closed-loop fan controller. Runs automatically when the Pico boots.
#
# Every second it reads the temperature, picks a fan duty, and prints one
# CSV line over USB:   t_s,temp_c,setpoint_c,fan_duty,rpm,heater,mode
#
# Type commands in the Thonny shell (or send them from tools/logger.py):
#   mode pid | mode fixed | mode bangbang     choose the controller
#   sp 42          setpoint in deg C (pid and bangbang modes)
#   fan 0.4        fan duty 0-1 (fixed mode)
#   heater 0.7     heater power 0-1
#   kp 0.15 / ki 0.002 / kd 1.0               change PID gains live
#   reset          clear a safety fault
#   stop           heater off, fan full, stop the program

import sys
import time
import select

from fan import Fan
from heater import Heater
from sensor import TempSensor
from pid import PID

# ---- settings ----
PERIOD_MS = 1000
T_CUTOFF = 80.0            # heater forced off at or above this
MAX_BAD_READS = 3          # consecutive failed sensor reads before a fault
FAN_MIN = 0.2              # fan stalls below about 20%
BANG_BAND = 0.5            # +/- deg C hysteresis for bang-bang mode

KP, KI, KD = 0.15, 0.002, 1.0   # from tools/sim_pid.py - retune in Phase 4

fan = Fan()
heater = Heater()
sensor = TempSensor()
pid = PID(KP, KI, KD, setpoint=42.0, out_min=FAN_MIN, out_max=1.0)

state = {
    "mode": "fixed",       # start in fixed mode: nothing happens until you ask
    "fixed_duty": 0.4,
    "heater_cmd": 0.0,     # heater starts OFF
    "fault": "",
    "bang_on": False,
    "bad_reads": 0,
}

poll = select.poll()
poll.register(sys.stdin, select.POLLIN)


def handle_command(line):
    parts = line.strip().split()
    if not parts:
        return
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else None
    try:
        if cmd == "mode" and arg in ("pid", "fixed", "bangbang"):
            if arg == "pid" and state["mode"] != "pid":
                pid.reset()
            state["mode"] = arg
        elif cmd == "sp":
            pid.setpoint = float(arg)
        elif cmd == "fan":
            state["fixed_duty"] = float(arg)
        elif cmd == "heater":
            state["heater_cmd"] = float(arg)
        elif cmd == "kp":
            pid.kp = float(arg)
        elif cmd == "ki":
            pid.ki = float(arg)
        elif cmd == "kd":
            pid.kd = float(arg)
        elif cmd == "reset":
            state["fault"] = ""
            state["bad_reads"] = 0
        elif cmd == "stop":
            raise KeyboardInterrupt
        else:
            print("# unknown command:", line.strip())
            return
        print("# ok:", line.strip())
    except (TypeError, ValueError):
        print("# bad value:", line.strip())


def choose_duty(temp):
    mode = state["mode"]
    if mode == "pid":
        return pid.update(temp, PERIOD_MS / 1000)
    if mode == "bangbang":
        if temp > pid.setpoint + BANG_BAND:
            state["bang_on"] = True
        elif temp < pid.setpoint - BANG_BAND:
            state["bang_on"] = False
        return 1.0 if state["bang_on"] else FAN_MIN
    return state["fixed_duty"]


def safe_state():
    heater.off()
    fan.set_duty(1.0)


def main():
    print("t_s,temp_c,setpoint_c,fan_duty,rpm,heater,mode")
    t0 = time.ticks_ms()
    next_tick = t0
    while True:
        # read any commands typed since the last loop
        while poll.poll(0):
            handle_command(sys.stdin.readline())

        temp = sensor.read()

        # ---- safety checks ----
        if temp is None:
            state["bad_reads"] += 1
            if state["bad_reads"] >= MAX_BAD_READS:
                state["fault"] = "sensor"
        else:
            state["bad_reads"] = 0
            if temp >= T_CUTOFF:
                state["fault"] = "overtemp"

        if state["fault"]:
            safe_state()
            duty = 1.0
            mode = "FAULT_" + state["fault"]
        elif temp is None:
            duty = fan.duty            # hold last duty for a missed read
            mode = state["mode"]
        else:
            duty = choose_duty(temp)
            fan.set_duty(duty)
            heater.set_power(state["heater_cmd"])
            mode = state["mode"]

        rpm = fan.rpm()
        t_s = time.ticks_diff(time.ticks_ms(), t0) / 1000
        temp_txt = "" if temp is None else "{:.3f}".format(temp)
        print("{:.1f},{},{:.2f},{:.3f},{:.0f},{:.2f},{}".format(
            t_s, temp_txt, pid.setpoint, duty, rpm, heater.power, mode))

        # wait for the next 1 s tick (keeps the period steady)
        next_tick = time.ticks_add(next_tick, PERIOD_MS)
        delay = time.ticks_diff(next_tick, time.ticks_ms())
        if delay > 0:
            time.sleep_ms(delay)
        else:
            next_tick = time.ticks_ms()


try:
    main()
except KeyboardInterrupt:
    pass
finally:
    safe_state()
    print("# stopped: heater off, fan full")
