class DealButton:
    def __init__(self, diff):
        self.diff = diff
        self.raw = None
        self.stable = None
        self.armed = False
        self.since = 0
        self.pressed = None

    def poll(self, down, now):
        if down != self.raw:
            self.raw, self.since = down, now
        if self.diff(now, self.since) < 35:
            return
        if self.stable != down:
            self.stable = down
            if not down:
                self.armed = True
                start, self.pressed = self.pressed, None
                if start is not None:
                    return 'cancel' if self.diff(self.since, start) >= 1500 else 'short'
            elif self.armed:
                self.pressed = self.since
        if down and self.pressed is not None and self.diff(now, self.pressed) >= 1500:
            self.pressed = None
            return 'cancel'


def command(event, state, configured):
    if event == 'cancel':
        return 'stop'
    if event == 'short':
        if state == 'running':
            return 'pause'
        if configured:
            return {'idle': 'start', 'paused': 'resume'}.get(state)
