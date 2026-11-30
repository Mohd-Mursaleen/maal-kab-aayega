"""Render original mono effects and the score pad with numpy and ffmpeg."""
import argparse
from io import BytesIO
from pathlib import Path
from shutil import copyfile
import subprocess
import wave
import numpy as np

SR = 44100
PUBLIC = Path(__file__).resolve().parents[2] / "frontend/public"
TAU = 2 * np.pi
rng = np.random.default_rng(451)


def time(seconds):
    return np.arange(round(seconds * SR)) / SR


def osc(hz, t):
    return np.sin(TAU * hz * t)


def sweep(freq):
    return np.sin(TAU * np.cumsum(freq) / SR)


def noise_band(t, center, width):
    # A bandpass noise grain, with its centre frequency specified per grain.
    freqs = np.fft.rfftfreq(len(t), 1 / SR)
    filt = np.exp(-0.5 * ((freqs - center) / width) ** 2)
    return np.fft.irfft(np.fft.rfft(rng.normal(size=len(t))) * filt, n=len(t))


def bell(t, base, decay):
    return (osc(base, t) + .30 * osc(base * 1.52, t)
            + .15 * osc(base * 2.42, t)) * np.exp(-t * decay)


def blips(t, events):
    result = np.zeros(len(t))
    for start, f, length in events:
        ix = (t >= start) & (t < start + length)
        u = t[ix] - start
        result[ix] += (osc(f, u) + .16 * osc(2*f, u)) * np.sin(np.pi*u/length)**2
    return result


def effects():
    t = time(.350)
    u = t / .350
    airy = noise_band(t, 900, 450) * (1-u) + noise_band(t, 3300, 1000) * u
    yield "whoosh", airy * np.sin(np.pi * u)**1.5
    t = time(.008)
    yield "click", (noise_band(t, 2800, 1600) + .25 * osc(1150, t)) * np.exp(-540*t)
    t = time(.030)
    yield "tick", osc(2000, t) * np.exp(-115*t)
    t = time(.120)
    yield "pop", sweep(180 + 580 * np.exp(-34*t)) * np.exp(-32*t)
    t = time(.250)
    yield "send", (sweep(410 + 1900*t) + .48 * sweep(580 + 2600*t)
                   + .16 * noise_band(t, 2200, 600)) * np.sin(np.pi*t/.250)**2
    t = time(.200)
    yield "keyboard-slide", noise_band(t, 1100, 490) * np.sin(np.pi*t/.200)**2
    t = time(.150)
    yield "hold-thump", osc(80, t) * np.exp(-29*t)
    t = time(.024)
    yield "lift-click", (bell(t, 1780, 180) + .45 * noise_band(t, 3600, 1600)) * np.exp(-90*t)
    t = time(.015)
    yield "type-tick", (noise_band(t, 1500, 800) + .4*osc(790, t)) * np.exp(-235*t)
    t = time(.240)
    yield "alert-tick", blips(t, [(0, 1200, .070), (.125, 1200, .110)])
    t = time(.400)
    yield "deep-thud", (osc(60, t) + .4*osc(119, t)*np.exp(-22*t)) * np.exp(-13*t)
    t = time(.500)
    yield "wheel-squeak", np.sin(TAU*np.cumsum(680+310*np.sin(np.pi*t/.5))/SR
        + 2.4*np.sin(TAU*93*t)) * (.70+.30*osc(14,t)) * np.sin(np.pi*t/.5)**2
    t = time(.600)
    yield "air-brake", (noise_band(t, 3000, 1600) + noise_band(t, 850, 500)
        * np.exp(-9*t)) * (1-np.exp(-65*t)) * np.exp(-5*t)
    t = time(.120)
    yield "scale-beep", osc(1000, t) * np.minimum(1, t/.007) * np.minimum(1, (.12-t)/.014)
    t = time(.330)
    yield "cup-clink", bell(t, 3000, 21)
    t = time(1.2)
    phase = np.cumsum(26 + 23*np.minimum(1,t/.78) + 2*osc(6,t)) * TAU/SR
    yield "engine-start", (np.sin(phase) + .55*np.sin(2*phase) + .3*np.sin(4*phase)
        + .28*noise_band(t,320,230)) * (.60+.4*np.cos(phase*.5)) * np.minimum(1,t/.12) * np.minimum(1,(1.2-t)/.22)
    t = time(.900)
    yield "three-pings", blips(t, [(0, 720, .17), (.31, 880, .18), (.62, 1100, .28)])


def pad():
    t = time(60)
    beat = 60/70
    bar = round(4*beat*SR)
    # Four-bar phrases, then a two-beat turnaround. At 70 bpm a minute
    # contains seventy beats. The returning C pickup repeats at the loop point.
    chords = [(48,55,60,64), (45,52,57,60), (41,48,53,57), (43,50,55,59)]
    y = np.zeros_like(t)
    for i, chord in enumerate(chords):
        position = (t / (4*beat)) % 4
        distance = (position-i) % 4
        env = np.clip(distance/.15,0,1) * np.clip((1.15-distance)/.15,0,1)
        voice = np.zeros_like(t)
        for note in chord:
            f = 440*2**((note-69)/12)
            for detune in (.9983, 1.0017):
                phase = t * f * detune
                # Additive band-limited saw and triangle partials, with a
                # gentle low-pass roll-off above 650 Hz.
                for harmonic in range(1, 9):
                    weight = .48/harmonic
                    if harmonic % 2:
                        weight += (-1)**((harmonic-1)//2) / harmonic**2
                    weight /= 1 + (harmonic*f/650)**4
                    voice += weight*np.sin(TAU*harmonic*phase + .26*harmonic)
        y += voice*env
    y *= .87 + .13*osc(.083, t)
    for delay, gain in ((.083,.14), (.151,.10), (.213,.065)):
        n = round(SR*delay)
        y[n:] += gain*y[:-n]
    # Identical four-beat bookends include the requested one-second fades.
    edge = np.sin(.5*np.pi*np.linspace(0,1,SR))**2
    first = y[:bar].copy()
    first[:SR] *= edge
    first[-SR:] *= edge[::-1]
    y[:bar] = first
    y[bar:bar+SR] *= edge
    y[-bar-SR:-bar] *= edge[::-1]
    y[-bar:] = first
    assert np.array_equal(y[:bar], y[-bar:]) and y[0] == y[-1] == 0
    return y


def v5_effects():
    t = time(.240)
    yield "notification-ping", blips(t, [(0, 810, .085), (.095, 1215, .145)])
    t = time(.200)
    # Crossfade low to high noise as the swipe passes the listener.
    u = t / .200
    yield "swipe", (1-u)*noise_band(t, 800, 380) + u*noise_band(t, 2600, 760)
    t = time(.020)
    yield "counter-tick", (osc(1750, t) + .27*osc(3200, t)) * np.exp(-110*t)
    t = time(.180)
    yield "stop-thud", (sweep(58 + 67*np.exp(-36*t)) + .18*osc(165, t)) * np.exp(-26*t)


def render(path, signal, peak):
    path.parent.mkdir(parents=True, exist_ok=True)
    target = 10**(peak/20)
    signal = signal * (target/np.max(np.abs(signal)))
    # Very short transients can gain or lose level in the MP3 filterbank.
    # Calibrate against decoded samples, retaining headroom in the source WAV.
    # Control crest factor before encoding noisy, short effects.
    if peak == -3:
        signal = target * np.tanh(2.4 * signal / target) / np.tanh(2.4)
    gain = 1.0
    low, high = 0.0, 1/np.max(np.abs(signal))
    for attempt in range(28):
        samples = np.rint(32767 * np.clip(signal*gain, -1, 1)).astype("<i2")
        buf = BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, SR, 0, "NONE", "not compressed"))
            wav.writeframes(samples.tobytes())
        subprocess.run(["ffmpeg","-v","error","-y","-f","wav","-i","pipe:0",
                        "-c:a","libmp3lame","-b:a","48k",str(path)],
                       input=buf.getvalue(),check=True)
        raw = subprocess.check_output(["ffmpeg","-v","error","-i",str(path),
                                      "-f","f32le","-c:a","pcm_f32le","-"])
        decoded = np.frombuffer(raw, dtype="<f4")
        measured = np.max(np.abs(decoded))
        if abs(20*np.log10(measured) - peak) < .11:
            break
        if measured < target:
            low = gain
        else:
            high = gain
        estimate = gain * target/measured
        gain = estimate if low+.001 < estimate < high-.001 else (low+high)/2
    if abs(20*np.log10(measured) - peak) >= .11 or measured >= 1 or len(decoded) != len(signal):
        raise RuntimeError(f"{path.name}: peak {20*np.log10(measured):.2f}, samples {len(decoded)}")
    probe = subprocess.check_output(["ffprobe","-v","error","-show_entries",
        "stream=sample_rate,channels,duration","-of","csv=p=0",str(path)],text=True).strip()
    print(path.name, probe, f"{20*np.log10(measured):.2f} dBFS", flush=True)


def render_effects(cues, trim=False):
    for name, sound in cues:
        n = min(round(.001*SR), len(sound)//4)
        sound[:n] *= np.linspace(0,1,n)
        sound[-n:] *= np.linspace(1,0,n)
        if trim:
            edge = ("silenceremove=start_periods=1:start_duration=0:start_threshold=-45dB"
                    ":start_silence=0.001:detection=peak:window=0.001")
            raw = subprocess.check_output([
                "ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1",
                "-i", "pipe:0", "-af", f"{edge},areverse,{edge},areverse", "-f", "f32le", "-",
            ], input=sound.astype("<f4").tobytes())
            sound = np.frombuffer(raw, dtype="<f4")
        render(PUBLIC/"sfx"/(name+".mp3"), sound, -3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v5-only", action="store_true", help="render the four new story cues")
    args = parser.parse_args()
    if not args.v5_only:
        render_effects(effects())
        # The storyboard and beat list use both names for these two cues.
        for name, alias in (("send", "send-swoosh"), ("air-brake", "truck-air-brake")):
            copyfile(PUBLIC/"sfx"/(name+".mp3"), PUBLIC/"sfx"/(alias+".mp3"))
        render(PUBLIC/"music/pad.mp3", pad(), -12)
    rng = np.random.default_rng(118)
    render_effects(v5_effects(), trim=True)
