import sys
from machine import PWM, Pin, Timer

# Load the RC board's original driver without importing other RC peripherals.
sys.path.insert(0, '/bbl')
try:
    from motors import MotorsController, PERIOD
finally:
    sys.path.pop(0)

if PERIOD != 20 or not hasattr(MotorsController, 'motors_period_cb'):
    raise RuntimeError('Expected the original CyberBrick RC motor driver')


class button_input:
    def __init__(self):
        from machine import ADC
        pin = Pin(1, Pin.IN, None)
        self.adc = ADC(pin)
        self.adc.atten(ADC.ATTN_11DB)
        pin.init(Pin.IN, Pin.PULL_UP)
        self.up = 0

    def value(self):
        # XA004 measured ~1.3 V open, ~0.08 V pressed. Digital reads low for both.
        uv = self.adc.read_uv()
        if uv > 900000:
            self.up = 1
        elif uv < 400000:
            self.up = 0
        return self.up


def pulse(angle, deg=180):
    # Keep the 40/20 coordinate system. Both drives align at a 1500 us pulse.
    if deg == 270:
        angle = 135 + (angle - 90) * (4/3)
    elif deg != 180:
        raise ValueError('servo')
    return round(500000 + 2000000 * angle / deg)


class Board:
    def __init__(self, start_angle, button=None, deg=180):
        self.deg = deg
        self.motors = MotorsController()
        self.brake()
        self.s1 = PWM(Pin(3), freq=50, duty_ns=pulse(start_angle, self.deg))
        self.button = button
        self.ticks = 0
        self.timer = Timer(0)
        self.timer.init(period=1, mode=Timer.PERIODIC, callback=self._tick)

    def _tick(self, timer):
        self.motors.motors_period_cb()
        self.ticks = (self.ticks + 1) & 65535

    def motor_status(self):
        m = self.motors
        return [m.motor1_1_duty, m.motor1_2_duty, m.motor2_1_duty, m.motor2_2_duty]

    def turn(self, angle):
        self.s1.duty_ns(pulse(angle, self.deg))

    def standby(self, idle, angle):
        if idle:
            self.timer.deinit()
            self.brake()
            self.s1.deinit()
            Pin(3, Pin.OUT, value=0)
        else:
            self.s1 = PWM(Pin(3), freq=50, duty_ns=pulse(angle, self.deg))
            self.timer.init(period=1, mode=Timer.PERIODIC, callback=self._tick)

    def brake(self):
        self.motors.stop(1)
        self.motors.stop(2)

    def drive(self, side, speed):
        if side != 1:
            raise ValueError('M2 only')
        # The RC driver truncates the duty to one of 20 steps.
        steps = min(PERIOD, max(1, (abs(speed)*PERIOD + 50)//100))
        value = (steps*2048 + PERIOD-1)//PERIOD
        if speed == 0:
            self.motors.stop(side+1)
        else:
            self.motors.set_speed(side+1, -value if speed < 0 else value)
