"""Wyrównanie głośności nagrania rozmowy: klient i agent mają brzmieć podobnie głośno.

Telefon nagrywa mikrofonem, więc agenta słychać dobrze, a klienta (z głośniczka przy uchu) bardzo cicho –
w nagraniach z 10–13.11.2026 klient był o ok. 30 dB cichszy niż agent, prawie na poziomie szumu.
Dlatego dwa kroki:
1. pasmo mowy telefonicznej (ok. 250–3800 Hz): niskie buczenie telefonu/ręki zagłuszało cichy głos klienta,
   odszumianie widmowe – szum tła (stały) jest ściszany o ok. 18 dB, mowa zostaje,
2. automatyczna regulacja głośności – poziom co 20 ms, ciche fragmenty mowy podgłaśniamy (do +40 dB),
   za głośne lekko przyciszamy, ciszy nie pompujemy.
Wynik zapisujemy znowu jako Opus (.ogg). Całość liczymy kawałkami po 30 s (mało pamięci).

Wymaga bibliotek numpy i soundfile (requirements.txt). Gdy ich nie ma albo pliku nie da się odczytać
(np. stary telefon nagrywa AAC .m4a), oddajemy nagranie bez zmian – nagranie nigdy przez to nie przepada.
"""

import io
import logging

log = logging.getLogger(__name__)

FFT = 512                 # okno odszumiania (32 ms przy 16 kHz)
HOP = FFT // 2
NOISE_PERCENTILE = 10     # szum tła = 10% najcichszych chwil w każdym paśmie
NOISE_OVER = 1.5          # ile razy ponad szum musi być sygnał, żeby go nie ściszać
NOISE_FLOOR_GAIN = 0.12   # szum ściszamy najwyżej do 12% (ok. −18 dB)
CHUNK_SECONDS = 30
FRAME_SECONDS = 0.02      # głośność liczymy co 20 ms
TARGET_DB = -22.0         # docelowy poziom mowy (RMS, dBFS)
MAX_UP_DB = 30.0          # najwyżej tyle podgłaśniamy (więcej = słychać oddech i szum jako „mowę”)
MAX_DOWN_DB = -10.0
UP_DB_PER_FRAME = 3.0     # podgłaśnianie 150 dB/s
DOWN_DB_PER_FRAME = 6.0   # przyciszanie szybko (głośny śmiech, krzyk)
SMOOTH_FRAMES = 15        # poziom mowy uśredniony z ok. 0,3 s
GATE_OVER_NOISE_DB = 6.0  # poniżej: cisza – nie podgłaśniamy
MAX_SECONDS = 60 * 60
OPUS_RATES = (8000, 12000, 16000, 24000, 48000)


def available():
    try:
        import numpy  # noqa: F401
        import soundfile  # noqa: F401
    except Exception:  # noqa: BLE001 – brak biblioteki albo libsndfile
        return False
    return True


def _window(np):
    return np.sqrt(np.hanning(FFT + 1)[:-1]).astype(np.float32)   # okno z idealnym składaniem (50% zakładki)


def _frames(np, x):
    k = (len(x) - FFT) // HOP + 1
    idx = np.arange(FFT)[None, :] + HOP * np.arange(k)[:, None]
    return x[idx]


def _noise_profile(np, x):
    """Widmo szumu tła z całego nagrania (co 3. okno – wystarczy, a mniej liczenia)."""
    w = _window(np)
    rows = []
    step = int(CHUNK_SECONDS * 16000)
    for start in range(0, max(len(x) - FFT, 1), step):
        part = x[start:start + step + FFT]
        if len(part) < FFT:
            break
        frames = _frames(np, part)[::3]
        # okna z cyfrową ciszą (np. zanim klient odebrał) pomijamy – szum to to, co słychać między słowami
        frames = frames[np.sqrt((frames.astype(np.float64) ** 2).mean(1)) > 10 ** (-85 / 20)]
        if len(frames):
            rows.append((np.abs(np.fft.rfft(frames * w, axis=1)) ** 2).astype(np.float32))
    if not rows:
        return np.zeros(FFT // 2 + 1, np.float32)
    return np.percentile(np.concatenate(rows), NOISE_PERCENTILE, axis=0)


def _band(np, rate):
    """Przepuszczamy pasmo mowy: poniżej 250 Hz buczenie (prawie wycięte), powyżej 3800 Hz lekko ściszone."""
    freq = np.fft.rfftfreq(FFT, 1 / rate)
    return np.where(freq < 150, 0.03, np.where(freq < 250, 0.25, np.where(freq > 3800, 0.5, 1.0))).astype(np.float32)[None, :]


def denoise(np, x, rate=16000):
    """Pasmo mowy + odszumianie widmowe kawałkami (krawędzie kawałków zachodzą na siebie, więc nie słychać szwów)."""
    if len(x) < FFT * 4:
        return x
    band = _band(np, rate)
    noise = _noise_profile(np, x)[None, :]
    w = _window(np)
    pad = np.concatenate([np.zeros(FFT, np.float32), x, np.zeros(FFT + CHUNK_SECONDS * 16000, np.float32)])
    out = np.zeros(len(pad), np.float32)
    step = (int(CHUNK_SECONDS * 16000) // HOP) * HOP
    prev = None
    for start in range(0, len(pad) - FFT, step):
        part = pad[start:start + step + FFT]
        if len(part) < FFT:
            break
        spec = np.fft.rfft(_frames(np, part) * w, axis=1)
        power = np.abs(spec) ** 2
        gain = np.clip(1 - NOISE_OVER * noise / (power + 1e-12), NOISE_FLOOR_GAIN, 1.0).astype(np.float32)
        for i in range(len(gain)):   # szum ściszamy powoli (bez „bulgotania”), mowę przepuszczamy od razu
            last = gain[i - 1] if i else prev
            if last is not None:
                gain[i] = np.maximum(gain[i], 0.6 * last)
        prev = gain[-1] if len(gain) else prev
        frames = np.fft.irfft(spec * gain * band, n=FFT, axis=1).astype(np.float32) * w
        # składanie okien (overlap-add); ostatnie okno kawałka zachodzi na pierwsze następnego
        for i, frame in enumerate(frames[: step // HOP]):
            pos = start + i * HOP
            out[pos:pos + FFT] += frame
    return out[FFT:FFT + len(x)]


def _gains(np, db):
    """Wzmocnienie (dB) dla każdej ramki 20 ms."""
    live = db[db > -100]
    noise = float(np.percentile(live, 10)) if len(live) else -100.0
    gate = noise + GATE_OVER_NOISE_DB
    lin = 10 ** (db / 20)
    smooth = 20 * np.log10(np.convolve(lin, np.ones(SMOOTH_FRAMES) / SMOOTH_FRAMES, mode="same") + 1e-9)
    want = np.clip(TARGET_DB - smooth, MAX_DOWN_DB, MAX_UP_DB)
    speech = smooth > gate
    out = np.zeros_like(db)
    cur = 0.0
    for i in range(len(db)):
        target = want[i] if speech[i] else max(0.0, cur - 1.5)   # w ciszy wzmocnienie wraca do zera (ok. 0,5 s)
        cur = min(target, cur + UP_DB_PER_FRAME) if target > cur else max(target, cur - DOWN_DB_PER_FRAME)
        out[i] = cur
    return out


def level_samples(np, x, rate):
    """Odszumione i wyrównane nagranie (tablica float32, jeden kanał)."""
    x = denoise(np, x, rate)
    frame = max(1, int(rate * FRAME_SECONDS))
    n = len(x) // frame
    if n < 10:
        return x
    frames = x[: n * frame].reshape(n, frame)
    db = 20 * np.log10(np.sqrt((frames.astype(np.float64) ** 2).mean(1)) + 1e-9)
    gain = 10 ** (_gains(np, db) / 20)
    centers = np.arange(n) * frame + frame / 2
    y = x * np.interp(np.arange(len(x)), centers, gain).astype(np.float32)
    return (np.tanh(y / 0.9) * 0.9).astype(np.float32)   # miękki ogranicznik zamiast trzasków


def level_recording(data, content_type):
    """(dane, typ) nagrania z wyrównaną głośnością; przy jakimkolwiek kłopocie – oryginał."""
    if content_type != "audio/ogg" or len(data or b"") < 1000 or not available():   # < 1 kB: to nie jest rozmowa
        return data, content_type
    try:
        import numpy as np
        import soundfile as sf

        info = sf.info(io.BytesIO(data))
        if info.samplerate not in OPUS_RATES or info.frames / info.samplerate > MAX_SECONDS:
            return data, content_type
        x, rate = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
        mono = x.mean(axis=1).astype(np.float32)
        y = level_samples(np, mono, rate)
        out = io.BytesIO()
        sf.write(out, y, rate, format="OGG", subtype="OPUS")
        result = out.getvalue()
        return (result, content_type) if result else (data, content_type)
    except Exception as error:  # noqa: BLE001 – nagranie jest ważniejsze niż wyrównanie głośności
        log.warning("Nie udało się wyrównać głośności nagrania – zapisujemy oryginał (%s)", error)
        return data, content_type
