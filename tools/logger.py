"""logger.py - save the Pico's CSV output to a file in data/.

Close Thonny first (only one program can use the serial port at a time).

Usage, from the repo folder:
    py tools/logger.py COM5 step_test_fan40
    py tools/logger.py COM5 pid_run --send "heater 1" --send "mode pid" --send "sp 42"

Find your COM port in Thonny (bottom-right corner) or Windows Device Manager
under "Ports (COM & LPT)". Press Ctrl+C to stop; the Pico is told to stop
(heater off, fan full) and the file is saved.
"""

import argparse
import datetime
import os
import time

import serial


def main():
    ap = argparse.ArgumentParser(description="Log Pico CSV output to data/")
    ap.add_argument("port", help="serial port, e.g. COM5 (Windows) or /dev/ttyACM0")
    ap.add_argument("name", help="short run name used in the file name")
    ap.add_argument("--send", action="append", default=[],
                    help="command to send at start (repeatable), e.g. --send \"sp 42\"")
    args = ap.parse_args()

    data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    os.makedirs(data_dir, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.normpath(os.path.join(data_dir, f"{stamp}_{args.name}.csv"))

    with serial.Serial(args.port, 115200, timeout=2) as ser, open(path, "w", newline="") as f:
        time.sleep(0.5)
        ser.reset_input_buffer()
        for cmd in args.send:
            ser.write((cmd + "\r\n").encode())
            time.sleep(0.2)
        print(f"Logging to {path}  (Ctrl+C to stop)")
        wrote_header = False
        try:
            while True:
                line = ser.readline().decode(errors="replace").strip()
                if not line:
                    continue
                print(line)
                if line.startswith("#"):
                    continue                      # status messages, not data
                if line.startswith("t_s,"):
                    if wrote_header:
                        continue
                    wrote_header = True
                elif not wrote_header:
                    f.write("t_s,temp_c,setpoint_c,fan_duty,rpm,heater,mode\n")
                    wrote_header = True
                f.write(line + "\n")
                f.flush()
        except KeyboardInterrupt:
            ser.write(b"stop\r\n")
            print(f"\nStopped. Saved {path}")


if __name__ == "__main__":
    main()
