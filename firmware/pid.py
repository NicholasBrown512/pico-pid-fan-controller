# pid.py - PID controller for the fan cooling loop.
# Plain Python, no imports: runs the same in MicroPython on the Pico
# and in regular Python on a laptop (for simulation).
#
# This is a COOLING loop (reverse acting): when the temperature is
# above the setpoint, the fan speeds up.
#   error = T - T_set   (positive = too hot)
#   u     = Kp*error + Ki*integral(error) - Kd*d(T_filtered)/dt ... see notes
# Output u is fan duty from 0.0 to 1.0, clamped to [out_min, out_max].


class PID:
    def __init__(self, kp, ki, kd, setpoint,
                 out_min=0.2, out_max=1.0, d_filter=0.3):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.setpoint = setpoint
        self.out_min = out_min      # fans can stall below ~20% duty
        self.out_max = out_max
        self.d_filter = d_filter    # 0..1, low-pass on derivative (1 = no filter)
        self.reset()

    def reset(self):
        self.integral = 0.0
        self.prev_temp = None
        self.d_term = 0.0
        self.output = self.out_min

    def update(self, temp, dt):
        """Call once per sample period. temp in deg C, dt in seconds.
        Returns fan duty (0.0-1.0)."""
        error = temp - self.setpoint

        # Derivative on measurement (not on error): no kick when the
        # setpoint changes. Low-pass filtered to reject sensor noise.
        if self.prev_temp is None:
            d_raw = 0.0
        else:
            d_raw = (temp - self.prev_temp) / dt
        self.prev_temp = temp
        self.d_term += self.d_filter * (d_raw - self.d_term)

        p = self.kp * error
        d = self.kd * self.d_term   # rising temp -> more fan

        # Anti-windup (conditional integration): only integrate when the
        # output is not saturated, or when integrating would pull it
        # back out of saturation.
        candidate = self.integral + self.ki * error * dt
        u_try = p + candidate + d
        if self.out_min < u_try < self.out_max:
            self.integral = candidate
        elif u_try >= self.out_max and error < 0:
            self.integral = candidate
        elif u_try <= self.out_min and error > 0:
            self.integral = candidate

        u = p + self.integral + d
        if u > self.out_max:
            u = self.out_max
        elif u < self.out_min:
            u = self.out_min
        self.output = u
        return u
