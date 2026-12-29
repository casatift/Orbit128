import os
from deal_button import command

CARD_GAP_MS = 50
PRIME_MS = (150, 100, 100)
MAX_PLAYERS = 6
DEFAULT_BRAKE_MS = 60
FIRST_WAIT_MS = 3000
HOME_FRAME_MS = 20


def home_angles(start, park):
    # Trapezoid with up to 15 frames of ramp at each end, 30 S1 degrees/s.
    from math import ceil
    full = ceil(abs(park - start) / (30 * HOME_FRAME_MS / 1000))
    if not full:
        return
    ramp = min(15, full)
    total = full + ramp - 1
    weight = 0
    for i in range(1, total+1):
        weight += min(i, ramp, total+1-i)
        yield park if i == total else start + (park-start)*weight/(full*ramp)


SEQUENTIAL, RETURN, SPREAD, BY_SEAT = 0, 2, 3, 4


def randbelow(size):
    limit = 65536 - (65536 % size)
    while True:
        r = int.from_bytes(os.urandom(2), 'big')
        if r < limit:
            return r % size


def spread_order(n, cards):
    row = list(range(n))
    for i in range(n-1, 0, -1):
        j = randbelow(i+1)
        row[i], row[j] = row[j], row[i]
    plan = bytearray(n * cards)
    change = 2 + randbelow(3)
    for r in range(cards):
        # A seat can move at most one place earlier, even across rounds.
        if n >= 5 and r:
            for j in range(n-1):
                if randbelow(2):
                    row[j], row[j+1] = row[j+1], row[j]
        elif 3 <= n <= 4 and r == change:
            j = randbelow(n-1)
            row[j], row[j+1] = row[j+1], row[j]
            change += 2 + randbelow(3)
        for i in range(n):
            plan[r*n+i] = row[i]
    return plan


def seat_order(seats, cards=1, mode=SEQUENTIAL):
    n = len(seats)
    if n == 1 or mode == SEQUENTIAL:
        return tuple(range(n))
    if mode == RETURN:
        return tuple(range(n)) + tuple(range(n-1, -1, -1))
    if mode == BY_SEAT:
        plan = bytearray(n * cards)
        for i in range(len(plan)):
            plan[i] = i // cards
        return plan
    if mode == SPREAD:
        return spread_order(n, cards)
    raise ValueError('mode')


def validate(c):
    if type(c.ROUND_BACK) is not int or c.ROUND_BACK not in (0,1):
        raise ValueError('settings')
    if type(c.HOLD_MS) is not int or not 0 <= c.HOLD_MS <= 1000:
        raise ValueError('hold')
    if type(c.RETURN_DELAY_MS) is not int or not 0 <= c.RETURN_DELAY_MS <= 500:
        raise ValueError('return_delay')
    if type(c.BRAKE_MS) is not int or not 60 <= c.BRAKE_MS <= 500:
        raise ValueError('brake')
    if type(c.FIRST_FEED) is not int or c.FIRST_FEED not in (0,1):
        raise ValueError('settings')
    if type(c.FINAL_FEED) is not int or c.FINAL_FEED not in (0,1):
        raise ValueError('settings')
    if type(c.EXTRA_FIRST) is not int or not 0 <= c.EXTRA_FIRST <= 54:
        raise ValueError('extra')
    if type(c.VOLT_PCT) is not int or not 0 <= c.VOLT_PCT <= 30:
        raise ValueError('settings')
    if type(c.LEAD_PCT) is not int or not 0 <= c.LEAD_PCT <= 200:
        raise ValueError('lead')
    if c.DEAL_MODE not in (SEQUENTIAL, RETURN, SPREAD, BY_SEAT):
        raise ValueError('mode')
    delta = c.SEQ_OFFSET
    if type(delta) not in (int, float) or not -10 <= delta <= 10 or int(delta*2) != delta*2:
        raise ValueError('offset')
    if not (1 <= len(c.SEATS) <= MAX_PLAYERS and 1 <= c.CARDS_EACH <= 54
            and isinstance(c.CARDS_EACH, int) and len(set(c.SEATS)) == len(c.SEATS)
            and all(type(a) in (int,float) and 5 <= a <= 175 and int(a*2)==a*2 for a in c.SEATS)
            ):
        raise ValueError('seats / count')
    if c.DEAL_MODE == SEQUENTIAL and c.return_dps > c.turn_dps and delta:
        target = c.SEATS[0] + delta
        lo, hi = sorted((target, c.SEATS[0]))
        if lo < 0 or hi > 180 or any(lo <= v <= hi for v in c.SEATS[1:]):
            raise ValueError('offset')
    offsets = [(v-c.SEATS[0]) % 180 for v in c.SEATS[1:]]
    if offsets != sorted(offsets) and offsets != sorted(offsets, reverse=True):
        raise ValueError('order')
    if not (5 <= c.PARK <= 175 and int(c.PARK * 2) == c.PARK * 2):
        raise ValueError('park')
    if not (1 <= abs(c.SPEED) <= 100 and c.FEED_MS >= 20
            and 1 <= c.BACK_SPEED <= 100 and 0 <= c.BACK_MS <= 1000):
        raise ValueError('feed timing')
    if not (type(c.TURN_DPS) is int and 10 <= c.TURN_DPS <= 360
            and type(c.RETURN_DPS) is int and 10 <= c.RETURN_DPS <= 360
            and all(type(t) is int and 0 <= t <= 3000 for t in
                    (c.ACCEL_MS, c.DECEL_MS, c.SETTLE_MS))):
        raise ValueError('turn')


class Dealer:
    def __init__(self, hw, cfg, diff):
        validate(cfg)
        self.io, self.cfg, self.diff = hw, cfg, diff
        self.target = cfg.total()
        self.count = 0
        self.tallies = None
        self.io.brake()
        self.state = self.phase = 'idle'
        self.pause_pending = False
        self.probe = None
        self.fixed_test = False
        self.feed_elapsed = 0
        self.final_pass = 0
        self.deal = False
        self.prime = None
        self.hold = 0
        self.position = cfg.PARK
        self.home_steps = None
        self.moving = False
        self.lead_ms = 0
        self.aiming = False
        self.stop_pending = False
        self.break_ms = 0

    def home(self, start, now):
        self.position = start
        if start == self.cfg.PARK:
            return
        self.state = 'running'
        self.moving = True
        self.written = now
        self.home_steps = home_angles(start, self.cfg.PARK)
        self.wait('park', now, 500)

    def compensated(self, ms):
        # Scale the original motor pulse once, never a pause or a resumed remainder.
        return (ms * (100 + self.cfg.VOLT_PCT) + 50) // 100

    def base_feed(self, index):
        c = self.cfg
        if not c.CURVE or self.probe is not None:
            return c.FEED_MS
        card = index + 1
        start, ms, flags = c.CURVE[0]
        for i in range(1,len(c.CURVE)):
            stop, end, mode = c.CURVE[i]
            if card < stop:
                if flags & 2:
                    span = stop-start
                    return (ms*(stop-card) + end*(card-start) + span//2)//span
                return ms
            start, ms, flags = stop, end, mode
        return ms

    def move(self, target, now, wrap=False, next_card=False, park=False):
        c = self.cfg
        self.return_delay = 0
        self.return_ready = None
        # Use the same corrected endpoint for overlap, deceleration and resume.
        if wrap and c.return_dps > c.turn_dps:
            target += c.SEQ_OFFSET
            self.return_delay = c.RETURN_DELAY_MS
        # PG001 has no position feedback. Start at the last commanded angle.
        self.origin, self.goal = self.position, target
        distance = abs(target - self.position)
        self.moving = distance > 0
        # Dwell after feed and final aim. Reverse can run while S1 holds its last command.
        self.hold = 0
        if self.moving and (wrap or park) and c.DEAL_MODE == SEQUENTIAL and len(c.SEATS)>1 and self.position == c.SEATS[-1]:
            self.hold = c.HOLD_MS
        self.lead_ms = 0
        if not self.moving:
            return
        if not self.fixed_test and self.target > 1:
            index = self.count + (1 if next_card else 0)
            self.lead_ms = self.compensated(self.base_feed(index)) * c.LEAD_PCT // 100
        rate = (c.return_dps if wrap else c.turn_dps) / 1000.0
        up, down = c.accel_ms, c.decel_ms
        normal = c.turn_dps / 1000.0
        self.taper = 0
        if wrap and rate > normal:
            # Integrate a fast-to-normal ramp, then decelerate as for an ordinary seat.
            down = down or 200
            if distance > normal * (up + down) / 2:
                # Solve the no-cruise distance for the highest reachable peak.
                a = 2 * distance - normal * down
                # Extend only the fast-to-normal ramp, keeping the last stop unchanged.
                ramp = down * 5 / 3
                span = up + ramp
                peak = (a + (a*a + 4*span*normal*normal*ramp)**0.5) / (2*span)
                rate = min(rate, peak)
                self.taper = ramp * (rate - normal) / rate
                tail = ((rate + normal) * self.taper + normal * down) / 2
                cruise = max(0, (distance - tail) / rate - up / 2)
                self.normal = normal if target > self.position else -normal
                self.lead_ms = min(self.lead_ms, down)
            else:
                rate = normal
        if not self.taper:
            cruise = distance / rate - (up + down) / 2
        if cruise < 0:
            # Short travel: triangular profile with the same acceleration.
            scale = (2 * distance / (rate * (up + down))) ** 0.5
            rate, up, down, cruise = rate * scale, up * scale, down * scale, 0
        self.rate = rate if target > self.position else -rate
        self.up, self.down = up, down
        self.duration = up + cruise + self.taper + down
        self.started = self.written = now

    def advance(self, now):
        if not self.moving:
            return True
        t = self.diff(now, self.started)
        if self.hold:
            if t < self.hold:
                return False
            self.hold = 0
            self.started = self.written = now
            t = 0
        left = self.duration - t
        if left <= 0.001:
            self.position, self.moving = self.goal, False
        elif self.diff(now, self.written) < 20:
            return False
        elif t < self.up:
            self.position = self.origin + self.rate * t * t / (2 * self.up)
        elif self.taper and left <= self.down + self.taper:
            if left <= self.down:
                remaining = self.normal * left * left / (2 * self.down)
            else:
                u = left - self.down
                remaining = self.normal * (self.down / 2 + u) + (self.rate - self.normal) * u * u / (2 * self.taper)
            self.position = self.goal - remaining
        elif left < self.down:
            self.position = self.goal - self.rate * left * left / (2 * self.down)
        else:
            self.position = self.origin + self.rate * (t - self.up / 2)
        self.io.turn(self.position)
        self.written = now
        return not self.moving

    def travel(self, angle, now, phase, wrap=False):
        self.move(angle, now, wrap)
        self.wait(phase, now, self.cfg.SETTLE_MS)

    def wraps(self, index):
        n = len(self.cfg.SEATS)
        index -= self.cfg.EXTRA_FIRST
        return (self.cfg.DEAL_MODE == SEQUENTIAL and n > 1 and
                0 < index < n * self.cfg.CARDS_EACH and index % n == 0)

    def aim_card(self, index, now, next_card=False):
        c = self.cfg
        seat = self.order[index % len(self.order)]
        angle = c.SEATS[seat]
        # Extras and the first regular card share the same stationary aim.
        opening = (index <= c.EXTRA_FIRST and seat == 0 and len(c.SEATS) > 1
                   and c.DEAL_MODE == SEQUENTIAL and c.return_dps > c.turn_dps
                   and c.SEQ_OFFSET != 0)
        if opening:
            angle += c.SEQ_OFFSET / 2
        self.move(angle, now, self.wraps(index), next_card)
        if opening or self.prime or (c.FINAL_FEED and index == self.target - 1):
            self.lead_ms = 0

    def probe_once(self, cfg, now):
        self.probe = 0
        self.cfg = cfg
        self.state = 'running'
        self.pause_pending = False
        self.feed(now)

    def wait(self, phase, now, duration):
        self.phase, self.since, self.delay = phase, now, duration

    def event(self, event, now, deal=False):
        action = command(event, self.state, True)
        if action == 'stop':
            self.home_steps = None
            self.break_ms = 0
            self.tallies = None
            self.io.brake()
            self.fixed_test = False
            self.final_pass = 0
            self.prime = None
            self.deal = False
            self.hold = 0
            self.moving = self.pause_pending = False
            self.aiming = False
            self.stop_pending = False
            self.probe = None
            self.state = self.phase = 'idle'
        elif action in ('start', 'resume'):
            if action == 'start':
                self.deal = deal
                self.prime = ('prefeed', self.compensated(PRIME_MS[0])) if deal and self.cfg.FIRST_FEED else None
                self.break_ms = 0
                self.count = 0
                self.order = seat_order(self.cfg.SEATS, self.cfg.CARDS_EACH, self.cfg.DEAL_MODE)
                if self.cfg.EXTRA_FIRST:
                    n = len(self.cfg.SEATS)
                    normal = n * self.cfg.CARDS_EACH
                    plan = bytearray(normal + self.cfg.EXTRA_FIRST)
                    for i in range(normal):
                        plan[i+self.cfg.EXTRA_FIRST] = self.order[i % len(self.order)]
                    self.order = plan
                self.tallies = [0] * len(self.cfg.SEATS)
            self.state = 'running'
            self.pause_pending = False
            if self.break_ms:
                self.wait('intermission', now, self.break_ms)
            else:
                self.wait('ready', now, 0)
        elif action == 'pause':
            if self.phase in ('ready', 'turn', 'intermission', 'prefeed', 'preback', 'pregap'):
                if self.phase in ('prefeed','preback','pregap'):
                    self.io.brake()
                    self.prime = (self.phase, max(0, self.delay-self.diff(now,self.since)))
                if self.phase == 'intermission':
                    self.break_ms = max(0, self.delay-self.diff(now,self.since))
                self.moving = False
                self.state = self.phase = 'paused'
            elif self.phase != 'park':
                self.pause_pending = True
                # During early feed S1 is still aiming the current card.
                if self.phase != 'feed' and not self.aiming and self.count + 1 < self.target:
                    self.moving = False

    def prime_step(self, phase, now, ms):
        c = self.cfg
        if ms and phase == 'prefeed':
            self.io.drive(1, c.SPEED)
        elif ms and phase == 'preback':
            self.io.drive(1, -c.BACK_SPEED if c.SPEED > 0 else c.BACK_SPEED)
        self.wait(phase, now, ms)

    def feed(self, now):
        c = self.cfg
        forward, self.reverse_ms = self.base_feed(self.count), c.BACK_MS
        # By seat, boost the end of each hand. Extras never count toward a boundary.
        # Shuffle and single-seat tests disable ROUND_BACK in their temporary profiles.
        if self.probe is None and c.ROUND_BACK:
            dealt = self.count + 1 - c.EXTRA_FIRST
            interval = c.CARDS_EACH if c.DEAL_MODE == BY_SEAT else len(c.SEATS)
            if dealt > 0 and dealt % interval == 0:
                self.reverse_ms = (3 * c.BACK_MS + 1) // 2
        # A full reverse before a marked segment overrides the round boost.
        if self.probe is None and c.BACK_MS and self.count+1 < self.target:
            for start, _, flags in c.CURVE:
                if start == self.count+2 and flags & 1:
                    self.reverse_ms = 2 * c.BACK_MS
                    break
        # All three strokes belong to one card at a stationary seat.
        if self.probe is None and c.FINAL_FEED and self.count + 1 == self.target:
            self.final_pass += 1
            forward *= 2
            if self.final_pass == 3:
                self.reverse_ms = 0
        elif self.deal and self.probe is None and self.count + 1 == self.target:
            self.reverse_ms = 0
        forward = self.compensated(forward)
        self.reverse_ms = self.compensated(self.reverse_ms)
        self.feed_elapsed = 0
        self.io.drive(1, self.cfg.SPEED)
        self.wait('feed', now, forward)

    def next_position(self, now):
        if self.probe is not None:
            return
        if self.fixed_test or self.stop_pending or self.count+1 == self.cfg.EXTRA_FIRST:
            self.arrived = now
            return
        if self.count + 1 >= self.target:
            self.move(self.cfg.PARK, now, park=True)
        elif not self.pause_pending:
            self.aim_card(self.count + 1, now, True)
        self.arrived = now

    def tick(self, now):
        if self.state != 'running':
            return
        p, c, io = self.phase, self.cfg, self.io
        if self.home_steps is not None:
            if self.diff(now,self.written) >= HOME_FRAME_MS:
                self.position = next(self.home_steps)
                io.turn(self.position)
                self.written = now
                if self.position == c.PARK:
                    self.home_steps = None
                    self.moving = False
                    self.since = now
            return
        if p in ('prefeed','preback'):
            if self.diff(now,self.since) >= self.delay:
                io.brake()
                if p == 'prefeed':
                    self.prime_step('preback', now, self.compensated(PRIME_MS[1]))
                else:
                    self.wait('pregap', now, PRIME_MS[2])
            return
        if p in ('pregap','refeed'):
            if self.diff(now,self.since) >= self.delay:
                self.feed(now)
            return
        if p == 'intermission':
            if self.diff(now,self.since) >= self.delay:
                self.break_ms = 0
                self.wait('ready', now, 0)
            return
        if p == 'align':
            if self.advance(now):
                self.aiming = False
                self.next_position(now)
                self.finish(now, self.since)
            return
        # M2 has its own deadline even while S1 is moving or settling.
        if p in ('coast','reverse'):
            done = self.diff(now, self.since) >= self.delay
            if done:
                if p == 'coast':
                    io.drive(1, -c.BACK_SPEED if c.SPEED > 0 else c.BACK_SPEED)
                    self.wait('reverse', now, self.reverse_ms)
                else:
                    io.brake()
            if self.moving and self.advance(now):
                if self.aiming:
                    self.aiming = False
                    self.next_position(now)
                else:
                    self.arrived = now
            if done and p == 'reverse':
                self.finish(now)
            return
        if p == 'feed':
            self.feed_elapsed += self.diff(now, self.since)
            self.since = now
            if self.moving:
                self.advance(now)
            if self.feed_elapsed >= self.delay:
                io.brake()
                if self.final_pass == 3:
                    self.final_pass = 0
                # Above 100% the current seat may still be ahead of S1.
                self.aiming = self.moving
                if not self.aiming and not self.final_pass:
                    self.next_position(now)
                if self.reverse_ms:
                    self.wait('coast', now, c.BRAKE_MS)
                else:
                    self.finish(now)
            return
        if self.moving:
            if self.advance(now):
                self.since = now
            elif self.hold or p != 'turn' or not self.lead_ms or self.duration - self.diff(now, self.started) > self.lead_ms:
                return
        # A real turn with overlap replaces the settle delay. Always respect card spacing.
        if (p != 'turn' or not self.lead_ms) and self.diff(now, self.since) < self.delay:
            return
        if p == 'ready':
            self.aim_card(self.count, now)
            self.wait('turn', now, c.SETTLE_MS)
        elif p == 'turn':
            if self.count == 0 or self.diff(now, self.last_card) >= CARD_GAP_MS:
                # Start at the original feed deadline. Keep advancing S1 while waiting.
                if self.return_delay:
                    if self.return_ready is None:
                        self.return_ready = now
                    if self.diff(now, self.return_ready) < self.return_delay:
                        return
                if self.prime:
                    phase, ms = self.prime
                    self.prime = None
                    self.prime_step(phase, now, ms)
                else:
                    self.feed(now)
        elif p == 'park':
            self.state = self.phase = 'idle'

    def finish(self, now, motor_done=None):
        if self.final_pass:
            # M2 is braked. Respect the usual gap even with reverse disabled.
            self.wait('refeed', now, CARD_GAP_MS)
            return
        if self.aiming:
            self.wait('align', now, 0)
            return
        if self.probe is not None:
            self.probe = None
            self.state = self.phase = 'idle'
            return
        self.tallies[self.order[self.count % len(self.order)]] += 1
        self.count += 1
        if self.count == self.cfg.EXTRA_FIRST:
            self.break_ms = FIRST_WAIT_MS
        self.last_card = now if motor_done is None else motor_done
        if self.count >= self.target:
            self.pause_pending = False
            if self.fixed_test:
                self.fixed_test = False
                self.travel(self.cfg.PARK, now, 'park')
            else:
                self.wait('park', self.arrived, self.cfg.SETTLE_MS)
        elif self.pause_pending:
            self.pause_pending = False
            self.state = self.phase = 'paused'
        elif self.break_ms:
            self.wait('intermission',now,self.break_ms)
        else:
            self.wait('turn', self.arrived, self.cfg.SETTLE_MS)
