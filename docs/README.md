# Pico PID Fan Controller

Closed-loop thermal management on a Raspberry Pi Pico: a PID controller holds a heated component at a set temperature by adjusting fan speed, the same problem a laptop's embedded controller solves for its CPU.

**Status:** design and simulation complete; hardware bring-up in progress (target completion January 2027).

![Simulated PID vs bang-bang control](docs/sim_pid_vs_bangbang.png)

*Simulation of the controller against a placeholder thermal model. PID holds the setpoint to ±0.03 °C (std) while bang-bang control swings ±0.41 °C and cycles the fan between 20% and 100% every ~30 s. Hardware results will replace this plot.*

---

## Why this project

Laptops have to keep the CPU below its thermal limit while keeping fan noise low. Simple on/off fan control is easy to build but keeps cycling the fan, which users hear and dislike. A tuned PID loop holds the temperature steady with smooth fan speed changes. This project builds that loop from scratch, models the system, tunes it from measured data, and compares it against bang-bang control.

## How it works

```mermaid
flowchart LR
    H["Heater<br/>20 Ω 25 W resistor"] -- heat --> S["DS18B20<br/>temperature sensor"]
    S -- "1-Wire (GP22)" --> P["Raspberry Pi Pico<br/>PID loop, 1 Hz"]
    P -- "25 kHz PWM (GP15)" --> F["4-pin PC fan"]
    F -- airflow --> H
    F -- "tach (GP14)" --> P
    P -- "PWM (GP16)" --> H
    P -- "USB serial CSV" --> L["Laptop<br/>logger + analysis"]
```

Every second the Pico reads the temperature, computes a fan duty and logs one CSV line over USB. The control law is a cooling (reverse-acting) PID:

$$e = T - T_{set}$$

$$u = K_p e + K_i \sum e\,\Delta t + K_d \frac{dT}{dt}, \qquad 0.2 \le u \le 1.0$$

Implementation details:

- **Derivative on measurement**, so setpoint changes don't cause a fan-speed kick.
- **Low-pass filtered derivative** to reject sensor quantization noise.
- **Conditional-integration anti-windup** while the fan is saturated at its 20% stall limit or 100%.
- **Safety cutoffs:** the heater turns off and the fan goes to full above 80 °C or after 3 failed sensor reads, latched until reset.

The thermal system is modelled as

$$C\frac{dT}{dt} = P_{heater} - (G_0 + G_{fan}\,d)(T - T_{amb})$$

where d is fan duty. The model parameters will be fitted from open-loop step tests, then used to tune the gains.

## Hardware

| Part | Purpose |
| --- | --- |
| Raspberry Pi Pico (RP2040) | Controller, running MicroPython |
| ARCTIC P12 Pro PST (4-pin PWM fan) | Actuator; tach output for RPM |
| DS18B20 (TO-92) | Digital temperature sensor, 0.0625 °C resolution |
| 20 Ω 25 W aluminum-housed resistor | Heater (7.2 W at 12 V), stands in for a CPU |
| 2 × IRLB8721 N-channel MOSFET | Low-side switches for the fan PWM line and the heater |
| Resistors: 2 × 100 Ω, 3 × 10 kΩ, 1 × 4.7 kΩ; 1 nF capacitor | Gate resistors and pull-downs, tach and 1-Wire pull-ups, tach filter |
| 12 V 2 A supply | Fan and heater power |

The full schematic is in [`hardware/`](hardware/) (KiCad source and PDF).

### Pin map

| Signal | Pico pin | Notes |
| --- | --- | --- |
| Fan PWM | GP15 (pin 20) | Through MOSFET Q1; inverted in firmware |
| Fan tach | GP14 (pin 19) | 10 kΩ pull-up to 3.3 V, 1 nF filter |
| Heater | GP16 (pin 21) | Through MOSFET Q2 |
| DS18B20 data | GP22 (pin 29) | 4.7 kΩ pull-up to 3.3 V |

The Pico ground and the 12 V supply ground are tied together.

## Repository layout

```
firmware/   MicroPython code that runs on the Pico
  main.py     1 s control loop, modes, safety, CSV output
  pid.py      PID controller (also imported by the simulator)
  fan.py      25 kHz PWM output and tach RPM measurement
  heater.py   Heater PWM with a power cap
  sensor.py   Non-blocking DS18B20 reads
tools/      Python scripts for the laptop
  sim_pid.py  Simulates the loop against a thermal model and plots it
  logger.py   Saves the Pico's serial output to data/
hardware/   KiCad schematic and PDF
data/       CSV logs from test runs
docs/       Plots and photos
```

## Running it

1. Flash MicroPython onto the Pico, using Thonny's "Install or update MicroPython" option.
2. Copy all five files in `firmware/` to the Pico with Thonny. `main.py` starts automatically on boot.
3. Close Thonny, then log a run from the repo folder:

   ```
   py tools/logger.py COM5 pid_test --send "heater 1" --send "mode pid" --send "sp 42"
   ```

   Replace `COM5` with your Pico's port. Press Ctrl+C to stop: the heater turns off and the data is saved to `data/`.

### Serial commands

| Command | Effect |
| --- | --- |
| `mode pid` / `mode fixed` / `mode bangbang` | Select the controller |
| `sp 42` | Setpoint in °C |
| `fan 0.4` | Fan duty in fixed mode (0–1) |
| `heater 0.7` | Heater power (0–1) |
| `kp 0.15`, `ki 0.002`, `kd 1.0` | Change gains live |
| `reset` | Clear a safety fault |
| `stop` | Heater off, fan full, end the program |

The heater starts **off** at power-up and only turns on when commanded.

### Simulation

```
py tools/sim_pid.py
```

This runs PID and bang-bang control through setpoint steps and a heater load spike, prints the steady-state ripple and saves the plot to `docs/`.

## Results

*Coming after hardware testing.* Planned measurements:

- Fan curve (duty vs RPM)
- Open-loop step response with the fitted first-order-plus-dead-time model
- Closed-loop setpoint step: rise time, overshoot, settling time
- Disturbance rejection: a heater load step
- PID vs bang-bang: temperature ripple and fan cycling

## Roadmap

- [x] Schematic (KiCad, ERC clean)
- [x] PID controller and simulation
- [x] Firmware and data logger
- [ ] Hardware bring-up
- [ ] System identification and model fit
- [ ] Closed-loop tuning and test runs
- [ ] Final results and write-up

## Author

Nicholas Brown, Electrical Engineering, University of Arkansas

## License

MIT, see [LICENSE](LICENSE).
