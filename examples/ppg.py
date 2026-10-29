"""Synthetic PPG: 6 million samples (about a day, 26 h at 64 Hz) with the detached show().

The pulse shape is the Fourier series of a sawtooth wave truncated to its
first two harmonics, sum over k = 1..2 of (-1)^(k+1) sin(k*phi) / k, that is
sin(phi) - 0.5*sin(2*phi), where phi is the cardiac phase. On its own that
series ramps up slowly and drops fast, so it is negated (the same as running
it backwards in time): the result has the PPG-like fast systolic upstroke,
then a slower decay with a shoulder, and the systolic peak points up.

On top of the pulse, the signal adds what makes a real PPG look like one:

- a large constant DC offset, with a much smaller pulsatile AC part;
- a heart rate of about 58-78 bpm (68 on average) that varies slowly,
  integrated into phi so beats stay continuous;
- respiration at about 0.25 Hz, as baseline wander and amplitude modulation;
- a small, very slow drift over the hours, and light sensor noise.

The script plots the signal once per downsampling method (MINMAX, LTTB,
M4), so you can compare them on the same data. NONE is left out: it would
send all 6 million points to the browser.

Each fig.show() hands its figure to a background viewer process and
returns, so this script finishes while the plots stay interactive. Zoom
into a few seconds to see individual pulse shapes.
"""

import time

import numpy as np

import plothero as ph

rng = np.random.default_rng(0)

start = time.perf_counter()
fs = 64  # sampling rate (Hz)
n = 6_000_000
t = np.arange(n) / fs  # seconds, 93,750 s (about 26 h)

# Respiration: about 15 breaths/min, with a slowly varying rate.
resp_hz = 0.25 + 0.02 * np.sin(2 * np.pi * t / 1500)
resp_phase = 2 * np.pi * np.cumsum(resp_hz) / fs

# Heart rate (bpm): 68 bpm baseline, a slow 45-minute cycle, smooth random
# minute-to-minute changes, and respiratory sinus arrhythmia. Stays in 57-79 bpm.
knots = np.arange(0, t[-1] + 60, 60)
hr_bpm = (68
          + 6 * np.sin(2 * np.pi * t / 2700 + 0.3)
          + np.interp(t, knots, rng.uniform(-3, 3, len(knots)))
          + 1.5 * np.sin(resp_phase))
# Integrate the instantaneous frequency so the cardiac phase never jumps.
phi = 2 * np.pi * np.cumsum(hr_bpm / 60) / fs

# Pulse: two-harmonic sawtooth series, negated for a fast upstroke (peak about 1.3).
pulse = -(np.sin(phi) - 0.5 * np.sin(2 * phi))

dc = 100.0                                         # DC level, far above the AC part
ac = 1.0 * (1 + 0.15 * np.sin(resp_phase)) * pulse  # respiratory amplitude modulation
wander = 0.4 * np.sin(resp_phase + 1.0)            # respiratory baseline wander
drift = 0.3 * np.sin(2 * np.pi * t / 7200) - 0.2 * t / t[-1]  # 2 h cycle plus a gentle downward trend
noise = 0.05 * rng.standard_normal(n)              # sensor noise
ppg = dc + ac + wander + drift + noise
elapsed = time.perf_counter() - start

print(f"Generated {n:,} samples at {fs} Hz ({t[-1] / 3600:.1f} h) in {elapsed:.2f} s.")

# MINMAX and M4 keep each bucket's min and max, so no systolic peak or
# trough is lost; M4 also keeps each bucket's first and last sample, so the
# line stays continuous instead of comb-like. LTTB keeps the overall shape
# with fewer points, but can cut the top off narrow peaks.
for method in [ph.DownsampleMethod.MINMAX, ph.DownsampleMethod.LTTB, ph.DownsampleMethod.M4]:
    fig = ph.Figure()
    fig.add_trace(ph.Scatter(
        x=t,
        y=ppg,
        mode="lines",
        name="PPG",
        line=dict(color="#e41a1c", width=1),
        downsample_method=method,
    ))
    fig.update_layout(
        title=f"Synthetic PPG, {n:,} samples at {fs} Hz: {method.name}",
        xaxis_title="Time (s)",
        yaxis_title="PPG (a.u.)",
    )

    x_sent, _ = fig.data[0].downsample()
    print(f"{method.name:>6}: {n:,} samples in, {len(x_sent):,} sent to the browser")
    fig.show()

print("show() returned for every figure: this script now finishes, and the plots "
      "stay interactive until you close their browser tabs.")
