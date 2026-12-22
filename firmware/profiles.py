import json
from dealer import validate, SPREAD, DEFAULT_BRAKE_MS, MAX_PLAYERS

# Shared with the OTA build, independent of the device's original settings.py.
DEFAULTS = dict(SEATS=(15,60,105,150), CARDS_EACH=27,
                SPEED=-100, FEED_MS=255, BACK_SPEED=100, BACK_MS=100,
                PARK=15, TURN_DPS=90, ACCEL_MS=300, DECEL_MS=300, SETTLE_MS=0,
                DEAL_MODE=0, LEAD_PCT=100, RETURN_DPS=150, EXTRA_FIRST=0,
                EDGE_FEED=0, EDGE_BACK=0, EDGE_LAST_FEED=0, EDGE_LAST_BACK=0,
                BRAKE_MS=100, SEQ_OFFSET=0,
                RETURN_DELAY_MS=50, CURVE=(), HOLD_MS=250)
FIELDS = tuple(DEFAULTS)
KEYS = ('config_a', 'config_b')
MAX_BYTES = 1536


def anchored(seats, park):
    if not seats:
        raise ValueError('seats')
    out = []
    for angle in seats:
        target = park + (angle - seats[0]) % 180
        if target > 175:
            target -= 180
        if not 5 <= target <= 175:
            raise ValueError('travel')
        out.append(target)
    return out


def values(cfg):
    return {k: getattr(cfg, k, DEFAULTS.get(k)) for k in FIELDS}


class Profile:
    def total(self):
        return len(self.SEATS) * self.CARDS_EACH + self.EXTRA_FIRST

    def __init__(self, data, players=None, shuffle=False):
        if set(data) != set(FIELDS):
            raise ValueError('missing or unknown field')
        for k in FIELDS:
            v = data[k]
            if k == 'CURVE':
                # Each entry is (first card, milliseconds, reverse | ramp << 1).
                if type(v) not in (tuple,list) or len(v)>32:
                    raise ValueError('curve')
                last=0
                for row in v:
                    if type(row) not in (list,tuple) or len(row)!=3:
                        raise ValueError('curve')
                    n,ms,flags=row
                    if (type(n) is not int or type(ms) is not int or type(flags) is not int or
                        not last<n<=486 or ms<20 or not 0<=flags<=3 or
                        (not last and (n!=1 or flags&1 or ms!=data['FEED_MS']))):
                        raise ValueError('curve')
                    last=n
                if v and v[-1][2]&2:
                    raise ValueError('curve')
                v=tuple(tuple(row) for row in v) if len(v)>1 else ()
            elif k == 'SEATS':
                if type(v) not in (list, tuple):
                    raise ValueError(k)
                v = tuple(v)
            elif type(v) is not int and not (k in ('PARK','SEQ_OFFSET') and type(v) is float):
                raise ValueError(k)
            # HS3 has one less gear stage. Old profiles may still have a positive sign.
            setattr(self, k, -abs(v) if k == 'SPEED' else v)
        # Keep base values in NVS and sync. Temporary one/two-pile jobs
        # inherit the selected player count, not their synthetic seat count.
        slow = (len(self.SEATS) if players is None else players) > 4
        self.turn_dps = self.TURN_DPS * 4 / 5 if slow else self.TURN_DPS
        self.accel_ms = self.ACCEL_MS * 5 / 4 if slow else self.ACCEL_MS
        self.decel_ms = self.DECEL_MS * 5 / 4 if slow else self.DECEL_MS
        self.return_dps = self.RETURN_DPS * 9 / 10 if slow else self.RETURN_DPS
        if shuffle:
            self.return_dps = self.turn_dps
        validate(self)


def checksum(raw):
    h = 5381
    for b in raw:
        h = (h * 33 + b) & 0xffffffff
    return ('%08x' % h).encode()


class Storage:
    def __init__(self, nvs=None):
        if nvs is None:
            from esp32 import NVS
            nvs = NVS('sixgear')
        self.nvs = nvs
        self.last_angle = None

    def servo(self):
        try:
            deg = self.nvs.get_i32('s1_deg')
        except OSError as e:
            if e.args and e.args[0] in (-4354,4354,2,-2):
                return 180
            raise
        if deg not in (180,270):
            raise ValueError('servo')
        return deg

    def save_servo(self, deg):
        if type(deg) is not int or deg not in (180,270):
            raise ValueError('servo')
        if deg != self.servo():
            self.nvs.set_i32('s1_tenths',-1)
            self.nvs.set_i32('s1_deg',deg)
            self.nvs.commit()
            self.last_angle = None
            if self.servo() != deg:
                raise OSError('S1 readback failed')

    def previous_angle(self, fallback):
        try:
            value = self.nvs.get_i32('s1_tenths')
        except OSError:
            return fallback
        if 0 <= value <= 1750:
            self.last_angle = value
            return value / 10
        return fallback

    def remember(self, angle):
        value = round(angle * 10)
        if value != self.last_angle and 0 <= value <= 1750:
            self.last_angle = value
            try:
                self.nvs.set_i32('s1_tenths', value)
                self.nvs.commit()
            except OSError:
                print('S1 position not saved')

    def button_enabled(self):
        try:
            return self.nvs.get_i32('s3_button') == 1
        except OSError as exc:
            if exc.args and exc.args[0] in (-4354, 4354, 2, -2):
                # Legacy deep sleep without a saved S3 preference stays button-free.
                return not self.power()[1]
            raise

    def save_button(self, enabled):
        self.nvs.set_i32('s3_button', int(enabled))
        self.nvs.commit()
        if self.button_enabled() != enabled:
            raise OSError('S3 readback failed')

    def power(self):
        try:
            return divmod(self.nvs.get_i32('power_v2'), 2048)
        except OSError as exc:
            if not exc.args or exc.args[0] not in (-4354,4354,2,-2):
                raise
        # 2.1.41 used two decimal digits for the sleep timeout.
        try:
            raw = self.nvs.get_i32('power_min')
        except OSError as exc:
            if exc.args and exc.args[0] in (-4354,4354,2,-2):
                return 0,0
            raise
        return divmod(raw, 100)

    def save_power(self, standby, sleep):
        if (type(standby) is not int or not 0 <= standby <= 1440
                or type(sleep) is not int or not 0 <= sleep <= 1440
                or (sleep and standby >= sleep)):
            raise ValueError('power')
        if self.power() != (standby,sleep):
            # Preserve the chosen wake mode across timer changes and reboots.
            self.nvs.set_i32('s3_button', int(self.button_enabled()))
            self.nvs.set_i32('power_v2', standby*2048 + sleep)
            self.nvs.commit()
            if self.power() != (standby,sleep):
                raise OSError('Power readback failed')

    def _read(self, key):
        buf = bytearray(MAX_BYTES)
        try:
            n = self.nvs.get_blob(key, buf)
        except OSError as e:
            # ESP_ERR_NVS_NOT_FOUND / ENOENT
            if e.args and e.args[0] in (-4354, 4354, 2, -2):
                return None
            raise
        raw = bytes(buf[8:n])
        if checksum(raw) != bytes(buf[:8]):
            return False
        try:
            version, seq, data = json.loads(raw.decode())
            if type(data) is not dict or version not in (1,2) or type(seq) is not int or seq < 1:
                return False
            presets=data.pop('presets',{})
            saved = presets.get(str(len(data['SEATS'])), [])
            data['EXTRA_FIRST'] = saved[2] if len(saved)>2 else 0
            # The active preset carries global adjustments in its optional tail.
            # Earlier versions read only positions 0..2 and can still load this slot.
            data['EDGE_FEED'] = saved[3] if len(saved)>3 else 0
            data['EDGE_BACK'] = saved[4] if len(saved)>4 else 0
            # Prior releases shared the opening pair with the last card.
            data['EDGE_LAST_FEED'] = saved[13] if len(saved)>13 else data['EDGE_FEED']
            data['EDGE_LAST_BACK'] = saved[14] if len(saved)>14 else data['EDGE_BACK']
            data['BRAKE_MS'] = saved[5] if len(saved)>5 else DEFAULT_BRAKE_MS
            data['SEQ_OFFSET'] = saved[6] if len(saved)>6 else 0
            data['RETURN_DELAY_MS'] = saved[7] if len(saved)>7 else 0
            data['HOLD_MS'] = saved[12] if len(saved)>12 else 150
            data['CURVE'] = saved[11] if len(saved)>11 else ()
            if len(saved)>3:
                del saved[3:]
            # Read global tuning from the old active preset before retiring it.
            for count in range(MAX_PLAYERS+1,11):
                presets.pop(str(count),None)
            if MAX_PLAYERS < len(data['SEATS']) <= 10:
                fallback = presets.get(str(MAX_PLAYERS))
                if fallback:
                    data['SEATS'],data['CARDS_EACH'] = fallback[:2]
                    data['EXTRA_FIRST'] = fallback[2] if len(fallback)>2 else 0
                else:
                    try:
                        data['SEATS'] = anchored(range(0,180,30),data['PARK'])
                    except ValueError:
                        data['PARK'] = DEFAULTS['PARK']
                        data['SEATS'] = [data['PARK']+i*30 for i in range(MAX_PLAYERS)]
            if version == 1:
                data['PARK'] = DEFAULTS['PARK']
                data['SEATS'] = anchored(data['SEATS'], data['PARK'])
                for k in presets:
                    presets[k][0] = anchored(presets[k][0], data['PARK'])
            if data['SEATS'][0] != data['PARK']:
                return False
            data.setdefault('DEAL_MODE', 0)
            data.setdefault('LEAD_PCT', 50)
            data.setdefault('RETURN_DPS', data['TURN_DPS'])
            if type(data['DEAL_MODE']) is int and data['DEAL_MODE'] == 1:
                data['DEAL_MODE'] = SPREAD
            # An older inactive offset may now be active after slowing the table.
            # Ignore an unsafe old offset instead of invalidating the entire slot.
            try:
                profile = Profile(data)
            except ValueError as err:
                if (not err.args or err.args[0] != 'offset' or len(data['SEATS']) <= 4
                        or not data['TURN_DPS']*8 < data['RETURN_DPS']*9 or data['RETURN_DPS'] > data['TURN_DPS']):
                    raise
                data['SEQ_OFFSET'] = 0
                profile = Profile(data)
            return seq, profile, presets
        except (ValueError, TypeError, KeyError, IndexError, OverflowError):
            return False

    def latest(self):
        best = None
        damaged = False
        for key in KEYS:
            entry = self._read(key)
            if entry is False:
                damaged = True
            if entry and (not best or entry[0] > best[0]):
                best = (entry[0], key, entry[1], entry[2])
        if damaged and not best:
            raise ValueError('No valid profile. Inspect NVS before enabling motors.')
        if damaged:
            print('Damaged profile ignored. Check calibration before dealing.')
        if best:
            return best
        return (0, None, Profile(DEFAULTS), {'6':[[15,45,75,105,135,165],1,0]})

    def load(self):
        _, _, cfg, self.presets = self.latest()
        self.presets[str(len(cfg.SEATS))]=[cfg.SEATS,cfg.CARDS_EACH,cfg.EXTRA_FIRST]
        return cfg

    def save(self, changes):
        seq, key, current, presets = self.latest()
        data = values(current)
        data.update(changes)
        if 'EXTRA_FIRST' not in changes and 'SEATS' in changes and len(data['SEATS']) != len(current.SEATS):
            saved = presets.get(str(len(data['SEATS'])), [])
            data['EXTRA_FIRST'] = saved[2] if len(saved)>2 else 0
        if 'SEATS' not in changes and 'PARK' in changes:
            data['SEATS'] = anchored(current.SEATS, data['PARK'])
        cfg = Profile(data)
        if cfg.SEATS[0] != cfg.PARK:
            raise ValueError('anchor')
        if key and values(cfg) == values(current):
            return current
        dest = KEYS[1] if key == KEYS[0] else KEYS[0]
        for p in (current,cfg):
            presets[str(len(p.SEATS))]=[p.SEATS,p.CARDS_EACH,p.EXTRA_FIRST]
        data=values(cfg)
        del data['EXTRA_FIRST']
        presets[str(len(cfg.SEATS))].extend([data.pop('EDGE_FEED'),data.pop('EDGE_BACK'),
                                            data.pop('BRAKE_MS'),data.pop('SEQ_OFFSET'),
                                            data.pop('RETURN_DELAY_MS'),50,0,20,data.pop('CURVE'),data.pop('HOLD_MS'),
                                            data.pop('EDGE_LAST_FEED'),data.pop('EDGE_LAST_BACK')])
        data['presets']=presets
        for k in presets:
            presets[k][0] = anchored(presets[k][0], cfg.PARK)
        raw = json.dumps([2, seq+1, data]).encode()
        if len(raw)+8 > MAX_BYTES:
            raise ValueError('Profile too large')
        self.nvs.set_blob(dest, checksum(raw) + raw)
        self.nvs.commit()
        check = self._read(dest)
        if not check or check[0] != seq+1 or values(check[1]) != values(cfg):
            raise OSError('NVS readback failed')
        self.presets=check[2]
        return check[1]


def apply_idle(dealer, storage, changes):
    if dealer.state != 'idle':
        raise ValueError('Wait for idle before saving')
    cfg = storage.save(changes)
    dealer.cfg = cfg
    dealer.target = cfg.total()
    dealer.count = 0
    dealer.tallies = None
    return values(cfg)
