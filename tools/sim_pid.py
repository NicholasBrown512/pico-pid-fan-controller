"""sim_pid.py - test the fan PID against a simulated heater before the
hardware arrives.

Run from the repo root:
    py tools/sim_pid.py

Model (placeholder numbers, to be replaced with the Phase 3 fit):
    C * dT/dt = P_heater - G(duty) * (T - T_amb)
    G(duty)  = G0 + Gfan * duty     (more airflow -> more heat removed)
The sensor is modelled as a 2 s first-order lag, read once per second,
quantized to 0.0625 C (DS18B20 12-bit) with a little noise.
"""

import os
import random
import sys

import matplotlib.pyplot as plt

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "firmware"))
from pid import PID  # noqa: E402

# ---- plant parameters (placeholders) ----
T_AMB = 22.0        # room temperature, C
P_HEATER = 7.2      # W, 12 V across 20 ohm
C_TH = 40.0         # J/K, thermal mass of resistor + sensor
G0 = 0.08           # W/K, natural convection with fan stopped
G_FAN = 0.55        # W/K added at 100% fan duty
SENSOR_TAU = 2.0    # s
T_CUTOFF = 80.0     # C, heater safety cutoff

# ---- controller ----
KP, KI, KD = 0.15, 0.002, 1.0
DT_CTRL = 1.0       # s, control period (DS18B20 needs ~750 ms per read)
DT_SIM = 0.05       # s, physics step


def run(controller, schedule, t_end, disturbance=None, heater0=1.0, seed=1):
    """schedule: list of (time_s, setpoint). disturbance: (time_s, heater_fraction).
    heater0: starting heater PWM fraction."""
    random.seed(seed)
    T = T_AMB
    T_sens = T_AMB
    duty = 0.2
    heater = heater0
    log = {"t": [], "T": [], "sp": [], "duty": []}
    sp = schedule[0][1]
    next_ctrl = 0.0
    t = 0.0
    while t <= t_end:
        for ts, s in schedule:
            if t >= ts:
                sp = s
        if disturbance and t >= disturbance[0]:
            heater = disturbance[1]

        if t >= next_ctrl:
            reading = round(T_sens / 0.0625) * 0.0625 + random.gauss(0, 0.03)
            heater_on = reading < T_CUTOFF
            duty = controller(reading, sp)
            log["t"].append(t)
            log["T"].append(reading)
            log["sp"].append(sp)
            log["duty"].append(duty)
            next_ctrl += DT_CTRL

        p_in = P_HEATER * heater if heater_on else 0.0
        G = G0 + G_FAN * duty
        T += DT_SIM * (p_in - G * (T - T_AMB)) / C_TH
        T_sens += DT_SIM * (T - T_sens) / SENSOR_TAU
        t += DT_SIM
    return log


def make_pid():
    pid = PID(KP, KI, KD, setpoint=45.0)

    def ctrl(temp, sp):
        pid.setpoint = sp
        return pid.update(temp, DT_CTRL)
    return ctrl


def make_bang_bang(band=0.5):
    state = {"on": False}

    def ctrl(temp, sp):
        if temp > sp + band:
            state["on"] = True
        elif temp < sp - band:
            state["on"] = False
        return 1.0 if state["on"] else 0.2
    return ctrl


def settle_stats(log, t_start, t_stop):
    """Std dev and peak-to-peak of T in a window (steady-state ripple)."""
    vals = [T for t, T in zip(log["t"], log["T"]) if t_start <= t < t_stop]
    mean = sum(vals) / len(vals)
    sd = (sum((v - mean) ** 2 for v in vals) / len(vals)) ** 0.5
    return mean, sd, max(vals) - min(vals)


def main():
    # Heater runs at 70% PWM, then jumps to 100% (a "CPU load spike").
    schedule = [(0, 42.0), (900, 38.0), (1800, 45.0)]
    t_end = 2700
    disturbance = (2250, 1.0)

    pid_log = run(make_pid(), schedule, t_end, disturbance, heater0=0.7)
    bb_log = run(make_bang_bang(), schedule, t_end, disturbance, heater0=0.7)

    for name, log in (("PID", pid_log), ("Bang-bang", bb_log)):
        mean, sd, pp = settle_stats(log, 600, 900)
        print(f"{name:9s} 600-900 s at 42 C: mean {mean:.2f} C, "
              f"std {sd:.2f} C, peak-to-peak {pp:.2f} C")

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    ax1.plot(bb_log["t"], bb_log["T"], color="#B3B3B3", lw=1, label="Bang-bang")
    ax1.plot(pid_log["t"], pid_log["T"], color="#185FA5", lw=1.5, label="PID")
    ax1.plot(pid_log["t"], pid_log["sp"], color="#D85A30", lw=1, ls="--", label="Setpoint")
    ax1.axvline(disturbance[0], color="#5E5E5E", lw=0.8, ls=":")
    ax1.text(disturbance[0] + 15, 35, "heater 70% -> 100%", fontsize=9, color="#5E5E5E")
    ax1.set_ylabel("Temperature (°C)")
    ax1.set_title("Simulated fan PID vs bang-bang (placeholder thermal model)")
    ax1.legend(loc="lower right")
    ax1.grid(alpha=0.3)

    ax2.plot(bb_log["t"], [d * 100 for d in bb_log["duty"]], color="#B3B3B3", lw=1, label="Bang-bang")
    ax2.plot(pid_log["t"], [d * 100 for d in pid_log["duty"]], color="#185FA5", lw=1.5, label="PID")
    ax2.set_ylabel("Fan duty (%)")
    ax2.set_xlabel("Time (s)")
    ax2.set_ylim(0, 105)
    ax2.legend(loc="lower right")
    ax2.grid(alpha=0.3)

    fig.tight_layout()
    out = os.path.join(os.path.dirname(__file__), "..", "docs", "sim_pid_vs_bangbang.png")
    fig.savefig(out, dpi=150)
    print("Saved", os.path.normpath(out))


if __name__ == "__main__":
    main()
