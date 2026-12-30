from dealer import Dealer, MAX_PLAYERS
from profiles import apply_idle, values, Profile
from deal_button import DealButton

DOUBLE_MS = 350

def pile_angles(park):
    # A 30 degree step on the 180-degree scale turns either table by 60 degrees.
    angles = (park, park + 30)
    return angles if all(5 <= angle <= 175 for angle in angles) else None


class DryBoard:
    button = None
    def brake(self):
        self.active = None

    def turn(self, angle):
        self.s1 = angle

    def drive(self, side, speed):
        self.active = side


class Control:
    def __init__(self, storage, hw, diff, live=False):
        self.storage, self.hw, self.diff = storage, hw, diff
        self.live = live
        self.allow_arm = False
        self.saved = storage.load()
        self.bank = None
        self.servo = storage.servo()
        self.button_enabled = storage.button_enabled()
        if self.button_enabled:
            from board import button_input
            self.hw.button = button_input()
        self.dealer = Dealer(hw, self.saved, diff)
        self.key, self.button_start = DealButton(diff), None
        self.presses = 0
        self.probe_owner, self.last_probe, self.single = None, 0, False
        self.revision = 0
        self.serial = 0
        self.trial = None
        self.tester = None
        self.updating = False
        self.record_count = 0
        self.click = None
        self.shuffling = False
        self.power = storage.power()
        self.quiet = False
        self.outputs_idle = False
        self.idle_at = None
        self.unlock_at = None
        self.wifi_pm = None

    def active(self, now, motion=False):
        self.idle_at = now
        # Saving settings must not reapply the servo signal after standby.
        if motion and self.outputs_idle:
            self.hw.standby(False, self.dealer.position)
            self.outputs_idle = False
        if self.quiet:
            if self.wifi_pm:
                self.wifi_pm(False)
            self.quiet = False

    def idle_power(self, now, busy):
        d = self.dealer
        if (self.idle_at is None or d.state!='idle' or d.moving or self.trial or
                d.probe is not None or self.updating or self.click is not None or
                (self.button_enabled and (self.key.raw is not False or self.key.stable is not False))):
            self.idle_at = now
            return False
        minutes = self.diff(now,self.idle_at)//60000
        standby, sleep = self.power
        if sleep and minutes>=sleep and not busy:
            return True
        if standby and minutes>=standby and not self.quiet:
            if self.live and not self.outputs_idle:
                self.hw.standby(True, d.position)
                self.outputs_idle = True
            if self.wifi_pm:
                self.wifi_pm(True)
            self.quiet = True
        return False

    def arm(self, now):
        from board import Board
        self.active(now)
        start = self.storage.previous_angle(self.saved.PARK)
        self.hw = self.dealer.io = Board(start, self.hw.button if self.button_enabled else None, self.servo)
        self.dealer.home(start, now)
        self.live = True

    def checkpoint(self):
        d = self.dealer
        if not self.live or self.updating or d.phase in ('feed','coast','reverse','prefeed','preback'):
            return
        if not d.moving or d.count != self.record_count:
            self.record_count = d.count
            self.storage.remember(d.position)

    def can_arm(self):
        return (self.allow_arm and not self.live and not self.updating
                and self.dealer.state == 'idle' and not self.trial
                and (not self.button_enabled or
                     (self.key.stable is False and self.hw.button.value() == 1)))

    def status(self, client, now, full=False):
        if self.probe_owner == client:
            self.last_probe = now
        if self.tester == client:
            self.trial_at = now
        d = self.dealer
        result = dict(state=d.state, phase=d.phase, done=d.count, total=d.target,
                      live=self.live, locked=self.allow_arm and not self.live, single=self.single, rev=self.revision,
                      pending=d.pause_pending, serial=self.serial, trial=self.trial,
                      mine=self.tester==client, updating=self.updating, probe=d.probe)
        result['servo'] = self.servo
        result['button_enabled'] = self.button_enabled
        result['power'] = self.power
        result['standby'] = self.quiet
        result['shuffle'] = self.shuffling
        if d.final_pass:
            result['final_pass'] = d.final_pass
        if d.break_ms:
            result['break_ms'] = max(0,d.delay-self.diff(now,d.since)) if d.phase=='intermission' else d.break_ms
        result['stopping'] = d.stop_pending
        result['can_arm'] = self.can_arm()
        result['button'] = self.key.stable
        result['presses'] = self.presses
        if not self.single and d.tallies is not None and d.probe is None:
            result['tallies'] = d.tallies
        if self.single and d.target > 1:
            result['batch_seat'] = self.single_seat
        if d.state != 'idle' and d.probe is None and d.phase != 'park':
            result['seat'] = self.single_seat if self.single else d.order[d.count % len(d.order)]
            if d.hold and d.moving:
                result['holding'] = True
            if d.phase == 'feed' and d.moving:
                result['turning'] = True
            if d.phase in ('coast','reverse') and d.moving and not d.hold:
                result['turning'] = True
                if not d.aiming:
                    if d.count + 1 < d.target:
                        result['seat'] = d.order[(d.count + 1) % len(d.order)]
                    else:
                        del result['seat']
        if d.probe is not None:
            result['elapsed']=d.feed_elapsed
            result['duration']=d.compensated(d.cfg.FEED_MS)
        if self.trial:
            result['moving']=d.moving
        if full:
            result['driver']='bbl.motors'
        if full and self.live and hasattr(self.hw,'motor_status'):
            result['motor_steps']=self.hw.motor_status()
            result['motor_ticks']=self.hw.ticks
        if full:
            result['piles'] = pile_angles(self.saved.PARK)
            result['cfg'] = values(self.saved)
            result['presets'] = self.storage.presets
            result['rig'] = 'six'
            if self.bank:
                result['bank'] = self.bank.summary()
        return result

    def restore(self):
        self.dealer.cfg = self.saved
        self.probe_owner = None

    def stop(self, now, immediate=False):
        self.click = None
        d = self.dealer
        if not immediate and d.state == 'running' and d.phase in ('feed','coast','reverse','align','refeed'):
            d.stop_pending = True
            d.event('short', now)
            if d.phase != 'feed' and not d.aiming:
                d.moving = False
            return
        self.trial = self.tester = None
        d.event('cancel', now)
        self.restore()
        self.single = False
        self.shuffling = False
        d.target = self.saved.total()
        d.count = 0

    def begin(self, shuffle, now):
        d, c = self.dealer, self.saved
        if shuffle:
            angles = pile_angles(c.PARK)
            if not angles:
                raise ValueError('piles')
            # The two-seat sequential plan repeats until the original total is reached.
            config = values(c)
            config.update(SEATS=angles, CARDS_EACH=1, EXTRA_FIRST=0,
                          DEAL_MODE=0, RETURN_DPS=c.TURN_DPS, SEQ_OFFSET=0, HOLD_MS=0, ROUND_BACK=0, FINAL_FEED=0)
            c = Profile(config, len(c.SEATS), shuffle=True)
        self.active(now, motion=True)
        self.single = d.fixed_test = False
        self.shuffling = shuffle
        d.cfg, d.target = c, self.saved.total()
        d.event('short', now, deal=not shuffle)

    def act(self, msg, now):
        client, op = msg['id'], msg['op']
        if not isinstance(client, str) or not 1 <= len(client) <= 40:
            raise ValueError('client')
        d = self.dealer
        if op in ('sync','status'):
            return self.status(client, now, op == 'sync')
        if self.updating:
            raise ValueError('updating')
        self.click = None
        if op in ('stop','abort'):
            self.idle_at = now
            self.stop(now, op=='abort')
            self.serial += 1
            return self.status(client, now)
        if d.probe is not None or d.stop_pending:
            raise ValueError('busy')
        if msg.get('rev') != self.revision or msg.get('serial') != self.serial:
            raise ValueError('stale')
        if self.trial and op not in ('test','center','save'):
            raise ValueError('center')
        if self.trial and self.tester != client and op != 'center':
            raise ValueError('occupied')
        if op == 'probe' and self.live and d.state == 'idle':
            self.shuffling = False
            config=values(self.saved)
            for field in ('SPEED','FEED_MS','BACK_SPEED','BACK_MS'):
                config[field]=msg['params'][field]
            for field in ('BRAKE_MS','VOLT_PCT'):
                config[field]=msg['params'].get(field,config[field])
            config['CURVE']=()
            cfg = Profile(config)
            self.active(now, motion=True)
            d.probe_once(cfg,now)
            self.probe_owner,self.last_probe=client,now
        elif op == 'test' and self.live and d.state == 'idle':
            self.shuffling = False
            axis, angle = msg['axis'], msg['angle']
            if axis != 'S1':
                raise ValueError('axis')
            config=values(self.saved)
            config['PARK']=angle
            for field in ('TURN_DPS','ACCEL_MS','DECEL_MS','SETTLE_MS'):
                config[field]=msg.get('params',{}).get(field,config[field])
            players = msg.get('players', len(self.saved.SEATS))
            if type(players) is not int or not 1 <= players <= MAX_PLAYERS:
                raise ValueError('seats')
            d.cfg=Profile(config, players)
            self.active(now, motion=True)
            d.move(angle,now)
            self.trial = (axis, angle)
            self.tester, self.trial_at = client, now
        elif op == 'center' and self.live and d.state == 'idle':
            self.active(now, motion=True)
            self.center_test(now)
        elif op == 'power' and d.state=='idle' and not self.trial:
            if msg['sleep'] and not self.button_enabled and msg.get('cycle') is not True:
                raise ValueError('cycle')
            self.storage.save_power(msg['standby'],msg['sleep'])
            self.power = self.storage.power()
            self.active(now)
        elif op == 'servo':
            if self.live or not self.allow_arm or d.state != 'idle' or self.unlock_at is not None:
                raise ValueError('locked_only')
            self.storage.save_servo(msg.get('deg'))
            self.servo = msg['deg']
            self.active(now)
            self.revision += 1
        elif op == 'button':
            if self.live or d.state != 'idle':
                raise ValueError('locked_only')
            enabled = msg.get('enabled')
            if type(enabled) is not bool:
                raise ValueError('settings')
            self.active(now)
            if enabled != self.button_enabled:
                from board import button_input
                pin = button_input() if enabled else None
                if not enabled and self.power[1]:
                    self.storage.save_power(self.power[0],0)
                    self.power = self.storage.power()
                self.storage.save_button(enabled)
                self.hw.button = pin
                self.button_enabled = enabled
                self.key, self.button_start = DealButton(self.diff), None
                self.unlock_at = None
                self.presses = 0
        elif op == 'arm' and self.allow_arm and not self.live and d.state == 'idle':
            if not self.can_arm():
                raise ValueError('held')
            self.arm(now)
        elif op == 'preset' and self.bank and d.state == 'idle' and not d.moving:
            import gc
            gc.collect()
            self.active(now)
            result = self.bank.change(msg)
            if result:
                slot, data = result
                apply_idle(d, self.storage, data)
                self.saved = d.cfg
                self.shuffling = self.single = False
                self.bank.select(slot)
            self.revision += 1
        elif op == 'save' and d.state == 'idle':
            if not isinstance(msg.get('cfg'), dict):
                raise ValueError('settings')
            if any(k not in ('SEATS','CARDS_EACH','EXTRA_FIRST','DEAL_MODE','TURN_DPS','ACCEL_MS','DECEL_MS',
                             'SETTLE_MS','PARK','FEED_MS','SPEED','BACK_MS','BACK_SPEED','LEAD_PCT','RETURN_DPS',
                             'FIRST_FEED','FINAL_FEED','VOLT_PCT',
                             'BRAKE_MS','SEQ_OFFSET','RETURN_DELAY_MS','HOLD_MS','ROUND_BACK',
                             'CURVE')
                   for k in msg['cfg']):
                raise ValueError('settings')
            apply_idle(d, self.storage, msg['cfg'])
            if self.bank and self.bank.selected >= 0 and values(d.cfg) != values(self.saved):
                self.bank.modified = True
            self.active(now)
            self.saved = d.cfg
            self.shuffling = False
            if self.trial:
                self.center_test(now)
            self.single = False
            self.revision += 1
        elif op in ('start','shuffle','one','batch') and d.state == 'idle':
            if self.allow_arm and not self.live:
                raise ValueError('locked')
            c = self.saved
            if op in ('one','batch'):
                i = msg['seat']
                if type(i) is not int or not 0 <= i < len(c.SEATS):
                    raise ValueError('seat')
                target = 1 if op == 'one' else msg.get('count')
                if op == 'batch' and (type(target) is not int or not 2 <= target <= 162):
                    raise ValueError('count')
                config = values(c)
                config.update(SEATS=[c.SEATS[i]], CARDS_EACH=1, EXTRA_FIRST=0, SEQ_OFFSET=0,
                              ROUND_BACK=0, FINAL_FEED=0)
                c = Profile(config, len(c.SEATS))
                self.active(now, motion=True)
                self.single_seat = i
                self.single = True
                self.shuffling = False
                d.cfg, d.target = c, target
                d.fixed_test = op == 'batch'
                d.event('short', now)
            else:
                self.begin(op=='shuffle',now)
        elif op == 'pause' and d.state == 'running' and d.phase != 'park':
            d.event('short', now)
        elif op == 'resume' and d.state == 'paused':
            d.event('short', now)
        else:
            raise ValueError('busy')
        self.serial += 1
        return self.status(client, now, op in ('save','preset'))

    def center_test(self, now):
        self.restore()
        if self.dealer.position != self.saved.PARK or self.trial:
            self.dealer.state = 'running'
            self.dealer.travel(self.saved.PARK,now,'park')
        self.trial = self.tester = None

    def tick(self, now):
        d = self.dealer
        if self.updating:
            return
        event = None
        if self.button_enabled:
            down = self.hw.button.value() == 0
            previous = self.key.stable
            event = self.key.poll(down, now)
            if previous is False and self.key.stable is True:
                self.presses += 1
                if not self.live and self.allow_arm:
                    self.unlock_at = self.key.since
            if not self.live and self.unlock_at is not None and self.key.stable is False:
                held = self.diff(self.key.since,self.unlock_at)
                self.unlock_at = None
                if 2000 <= held < 10000 and self.can_arm():
                    self.arm(now)
                    self.serial += 1
                    self.click = self.button_start = None
                    return
            if not self.live or self.trial or d.probe is not None:
                self.button_start = None
                event = None
            elif down and self.button_start is None:
                self.button_start = (d.state, self.serial)
        if self.trial:
            if self.diff(now,self.trial_at) > 5000:
                self.center_test(now)
                self.serial += 1
            elif self.trial[0]=='S1':
                d.advance(now)
            return
        if self.live and self.button_enabled and d.probe is None:
            if event == 'cancel':
                self.stop(now)
                self.serial += 1
            elif event == 'short' and not d.stop_pending and self.button_start == (d.state, self.serial):
                if d.state == 'idle':
                    if self.click is None:
                        self.click = now
                    else:
                        self.click = None
                        if pile_angles(self.saved.PARK):
                            self.begin(True,now)
                            self.serial += 1
                else:
                    d.event(event, now)
                    self.serial += 1
            if self.key.stable is False and self.key.raw is False:
                self.button_start = None
                if self.click is not None and self.diff(now,self.click)>=DOUBLE_MS:
                    self.click = None
                    if d.state=='idle':
                        self.begin(False,now)
                        self.serial += 1
        # Only a live calibration feed requires a browser heartbeat.
        if d.probe is not None and self.diff(now,self.last_probe)>2500:
            self.stop(now, True)
            self.serial+=1
            return
        before = d.state
        if self.button_start is None or d.phase not in ('ready','turn','intermission'):
            d.tick(now)
        if d.stop_pending and (d.state != 'running' or d.phase == 'park'):
            self.stop(now, True)
        if d.state != before:
            self.serial += 1
            if d.state == 'idle':
                self.idle_at = now
                self.restore()
