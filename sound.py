"""
Every sound of the valley, made from numbers when the game starts: the river, the wind, bells.
If the computer has no sound device the game simply stays silent.
"""
import numpy as np
import pygame

RATE = 44100


def _noise(seconds, low, high, seed):
    """noise between two pitches; made in the frequency domain, so its end meets its beginning"""
    n = int(RATE * seconds); f = np.fft.rfftfreq(n, 1 / RATE); r = np.random.default_rng(seed)
    band = 1 / (1 + (low / np.maximum(f, 1)) ** 4) / (1 + (f / high) ** 4) / np.sqrt(np.maximum(f, 20))
    x = np.fft.irfft(band * np.exp(2j * np.pi * r.random(len(f))), n)
    return x / np.abs(x).max()


def _bell(pitch, seconds=2.6, bright=1.0):
    t = np.arange(int(RATE * seconds)) / RATE; x = np.zeros_like(t)
    for k, a, d in ((1, 1, 2.2), (2.01, 0.45 * bright, 3.4), (2.76, 0.28 * bright, 4.6), (5.4, 0.14 * bright, 8)): x += a * np.sin(2 * np.pi * pitch * k * t) * np.exp(-d * t)
    return x * np.minimum(1, t * 250)


def _mix(parts, seconds):
    out = np.zeros(int(RATE * seconds))
    for at, x in parts:
        i = int(at * RATE); x = x[:len(out) - i]; out[i:i + len(x)] += x
    return out * np.minimum(1, (len(out) - np.arange(len(out))) / (0.2 * RATE))


class Sound:
    def __init__(self):
        self.on, self.bank = False, {}
        try:
            if not pygame.mixer.get_init(): pygame.mixer.init(RATE, -16, 2)
            if pygame.mixer.get_init() != (RATE, -16, 2): return
        except pygame.error: return
        s = 14.0; t = np.arange(int(RATE * s)) / RATE; swell = lambda n, p: 0.72 + 0.28 * np.sin(2 * np.pi * n * t / s + p)
        left = 0.55 * _noise(s, 350, 1700, 1) * swell(5, 0) + 0.25 * _noise(s, 1500, 4200, 2) * swell(9, 1) + 0.6 * _noise(s, 60, 320, 3) * swell(2, 2)
        right = 0.55 * _noise(s, 350, 1700, 4) * swell(4, 2) + 0.25 * _noise(s, 1500, 4200, 5) * swell(8, 3) + 0.6 * _noise(s, 60, 320, 3) * swell(2, 2.6)
        self._add("valley", left, right, 0.34)
        for i, p in enumerate((523.25, 587.33, 659.25, 783.99, 880.0)): self._add(f"bell{i}", _bell(p), None, 0.30)
        self._add("lamp", _mix([(0, _bell(659.25)), (0.12, _bell(987.77)), (0.26, _bell(1318.5, 2.4, 0.6))], 3.0), None, 0.34)
        rise = np.arange(int(RATE * 1.4)) / RATE
        air = _noise(1.4, 500, 3500, 6) * np.sin(np.pi * rise / 1.4) ** 2 * 1.4
        self._add("light", _mix([(0, air), *((0.25 + 0.11 * i, _bell(p, 2.0, 0.6)) for i, p in enumerate((523.25, 659.25, 783.99, 1046.5, 1318.5)))], 3.2), None, 0.36)
        self._add("gate", _mix([(0, air), (0.1, 1.2 * _bell(196.0, 2.8, 0.5)), (0.35, _bell(392.0, 2.4)), (0.55, _bell(587.33, 2.2))], 3.2), None, 0.40)
        self.on = True
        self.bank["valley"].play(loops=-1, fade_ms=2500)

    def _add(self, name, left, right, volume):
        right = left if right is None else right; top = max(np.abs(left).max(), np.abs(right).max())
        self.bank[name] = pygame.sndarray.make_sound((np.stack([left, right], 1) / top * volume * 32000).astype(np.int16))

    def play(self, name):
        if self.on: self.bank[name].play()

    def toggle(self):
        if not self.on: return
        (pygame.mixer.pause if (v := self.bank["valley"].get_volume()) > 0 else pygame.mixer.unpause)()
        for s in self.bank.values(): s.set_volume(0.0 if v > 0 else 1.0)
