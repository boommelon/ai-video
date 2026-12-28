"""Snow on the sill. Original score and Foley for the ten-second bridge."""
import wave

import numpy as np
from numpy import exp, pi, sin
from scipy import signal

from canvas_audio import SR, axis, track


def mix(page, i, key, dur):
    score = page.evaluate("i=>stageFor(i).events", i)
    nodes = score["nodes"]
    shift = score.get("lead",0)/30
    roof, end, hello = score["roof"], score["end"], score["hello"]
    # No take number in the synthesis. A change of lens must null completely.
    rng = np.random.default_rng(251221)
    tau = 2 * pi
    out, put = track(dur, release_samples=300)

    def noise(t, lo, hi):
        sos = signal.butter(2, [lo, hi], fs=SR, output="sos", btype="bandpass")
        s = signal.sosfilt(sos, rng.normal(size=len(t)))
        return s / max(1e-8, s.std())

    def hz(note):
        return 440 * 2 ** ((note - 69) / 12)

    def phase(f):
        return np.cumsum(f) * (tau / SR)

    def celesta(at, f, amp, pan=0, d=1.2):
        t = axis(d)
        p = tau * f * t
        # A felted bar, a tuned wooden resonator and a slower, beating ring.
        v = (sin(p) + .28 * sin(2.002*p) * exp(-4*t)
             + .16 * sin(3.976*p) * exp(-12*t) + .08 * sin(5.29*p) * exp(-27*t))
        v *= (1-exp(-680*t)) * exp(-5.8*t/d)
        v += .19 * sin(p*1.003) * (1-exp(-39*t)) * exp(-3.5*t/d)
        v += .057 * noise(t, 1050, 5900) * exp(-130*t) * (1-exp(-2400*t))
        put(at, v, amp, pan)

    def pluck(at, n, amp, d=.56, pan=-.1):
        t = axis(d)
        p = tau * hz(n) * (t + .00055*(1-exp(-61*t)))
        x = sin(p) + .53*sin(p*2.001)*exp(-2.3*t) + .24*sin(3.002*p)*exp(-7*t)
        x += .1 * sin(4.012*p) * exp(-14*t)
        put(at, x * (1-exp(-350*t))*exp(-4.4*t/d), amp, pan)

    def strings(at, notes, d, level):
        t = axis(d)
        env = (1-exp(-13*t))*np.clip((d-t)/.31, 0, 1)**1.5
        for k, n in enumerate(notes):
            p = tau * hz(n) * t
            slow = .21*sin(30*t+k*2.2) + .09*sin(41*t+k)
            tone = sin(p+slow+k) + .3*sin(2*p+2*slow) + .13*sin(3*p+slow)
            tone += .55*sin(p*1.004-slow+k*1.7)
            put(at+.012*k, tone*env, level, (-1)**k * (.5-.07*k))

    def bells(at, amp, pan):
        # Two tiny sleigh bells striking out of phase with each other.
        t = axis(.27)
        for j in range(2):
            v = .23 * noise(t, 2900, 8050)*exp(-62*t)
            for f in [1620, 2270, 2750, 3730, 4510, 6140]:
                v += .23 * sin(tau*t*f*rng.uniform(.95, 1.06))*exp(-rng.uniform(18, 38)*t)
            put(at+.036*j, v*(1-exp(-980*t)), amp*(1-.35*j), pan)

    def paw(at, amp, pan, wood=0):
        t = axis(.185)
        s = sin(phase(118+155*exp(-61*t)))*exp(-33*t)
        s += .35*noise(t, 490, 2110)*exp(-55*t) + .22*noise(t, 2400, 6400)*exp(-93*t)
        s += wood*sin(tau*t*373)*exp(-33*t)
        put(at, s*(1-exp(-1650*t)), amp, pan)

    def call(at, n, d, level, pan, ask=False):
        # Breath, a small catch in the voice, and the vowel opening to 'aw'.
        t = axis(d)
        u = t/d
        bend = [.84, .94, 1, 1.28, 1.22] if ask else [.7, 1.06, 1, .77, .55]
        f = hz(n)*np.interp(u, [0,.15,.36,.68,1], bend)
        p = phase(f * (1+.018*sin(139*t)+.006*rng.normal(size=len(t))))
        voice = sin(p)+.56*sin(2*p+.4)+.32*sin(3*p+.9)+.21*sin(4*p+1)+.13*sin(5*p)
        voice *= 1 + .15*sin(192*t)*exp(-10*t)
        voice += noise(t, 700, 2600)*(.08+.2*exp(-22*t))
        env = (1-exp(-u*(11 if ask else 36)))*(1-u)**1.3
        put(at, np.tanh(voice*1.35)*env, level, pan)

    # A paw, then a questioning upward third. The warm window answers.
    paw(.018, .15, -.35)
    call(.075, 69, .37, .23, -.34, True)
    strings(.005, [50,57,61,66], 1.46, .035)
    celesta(.256, hz(78), .115, .37)
    celesta(.452, hz(81), .133, .41)
    bells(.48, .071, .52)
    if shift:
        pluck(.6, 38, .144, .71)
        pluck(1, 45, .134, .71)
    else:
        strings(1.19, [47,55,59,66], 1.24, .034)
        strings(2.17, [45,52,55,62], 1.17, .032)
        for a, n in [(.60,38), (1,45), (1.4,43), (1.8,47), (2.2,45), (2.6,52), (3,49)]:
            pluck(a, n, .134, .71)
        for a, n in [(.79,66), (.99,69), (1.56,71), (1.99,66), (2.36,64), (2.76,61)]:
            pluck(a, n, .072, .44, -.33)
    
    # The pen is dry and close. Its ten pinpricks remain quieter than the tune.
    pencil_length = nodes[-1]["draw"]/30-.6
    t = axis(pencil_length)
    contact = np.array([pt["draw"]/30 for pt in nodes])
    press = np.interp(t+.6, contact, [.66,.94,.72,.78,1,.7,.91,.76,.64,.98])
    grain = .83+.14*sin(51*t)+.09*sin(156*t)+.13*sin(318*t+sin(62*t))
    pencil = noise(t, 940, 4740) + .5*noise(t, 3500, 7440)
    put(.6, pencil*grain*press*np.clip(t*47,0,1)*np.clip((pencil_length-t)*23,0,1),
        (.018 if shift else .034), -.37+.74*t/pencil_length)
    for j, a in enumerate(contact):
        t = axis(.09)
        click = sin(phase(785+810*exp(-42*t))) + .33*noise(t, 1650, 6050)
        put(a, click*(1-exp(-2000*t))*exp(-60*t), .087, (j-4.5)/12)
    for a in [1.12, 1.93, 2.72]:
        bells(a, .058, -.45)
    for a in [3.036, 3.163, 3.268, 3.4]:
        paw(a-shift, .16, -.38)
    t = axis(.31)
    lift = .18*noise(t, 560, 2100)+sin(phase(195+345*(1-exp(-7*t))))
    put(3.396-shift, lift*sin(pi*t/.31)**1.65, .127, -.34+.72*t)

    # The bridge plays lead. Leave little gaps behind it on the offbeats.
    for j, node in enumerate(nodes):
        a, f = node["f"]/30, node["hz"]
        pan = (j-4.5)/13
        paw(a, .137, pan, .31)
        strength = [.37,.32,.35,.37,.312,.289,.334,.335,.315,.418][j]
        celesta(a, f, strength, pan, [1.14,1,1,1.3,.65,.86,.99,1,1,1.68][j])
        celesta(a+.006, 2*f, .076 if j!=9 else .111, pan-.12, .78)
    for a, bass, chord in [
        (3.8, 38, (57,66)), (4.6, 42, (57,62)), (5.4, 43, (59,62)),
        (6.2, 40, (55,59)), (7, 45, (55,61))]:
        pluck(a-shift, bass, .223, .93)
        for k, n in enumerate(chord):
            pluck(a-shift+.207+.009*k, n, .094, .32, -.32+.6*k)
        bells(a-shift+.376, .068, -.52)
    strings(4.96-shift, [47,55,62], 1.12, .024)
    strings(6.14-shift, [40,55,59], .98, .025)
    strings(6.91-shift, [45,52,61], .64, .033)

    # Launch mirrors the last hand movement. A short low skip for the flat path.
    leap = nodes[-1]["f"]/30
    flight = max(.08, end-leap)
    t = axis(flight)
    u = t/flight
    if roof:
        pluck(leap, 38, .23, 1)
        for j, n in enumerate([78,81,85,86]):
            celesta(leap+flight*(.16+.125*j), hz(n), .104-.011*j, .36-.15*j, .78)
        bells(leap+.074, .13, .4)
    else:
        pluck(leap, 45, .18, .76)
    f = nodes[-1]["hz"] * (.5 + (.96 if roof else .21)*sin(pi*u*.85))
    put(leap, (sin(phase(f))+.36*noise(t, 720, 3310))*sin(pi*u)**1.5,
        .081, .24+.21*u)

    # Paws first, body second. Snow on the roof or a hollow wooden threshold.
    paw(end, .32, .34, .21 if roof else .78)
    paw(end+.061, .21, .38, .4)
    t = axis(.32)
    put(end+.07, noise(t, 620, 4710)*exp(-14*t)*(1-exp(-160*t)), .074, .34)
    pluck(end+.084, 38, .22, 1.17)
    strings(end, [50,57,62,66], max(.38, dur-end), .04)
    bells(hello, .102, .5)

    # Trade a pair of little sung barks, then resolve the opening third together.
    space = min(.34, max(.15, (dur-hello-.36)/2))
    call(hello+.022, 74, .82*space, .26, .46, True)
    call(hello+space, 69, .9*space, .294, -.14)
    last = hello+2*space
    for j, n in enumerate([50,66,69,74]):
        celesta(last+j*.024, hz(n), [.159,.147,.157,.194][j], -.35+.21*j, 1.36)
    bells(last+.098, .073, -.27)

    # Both endings share the same room, regardless of how many bells flew by.
    rng = np.random.default_rng(251222)
    for ch in range(2):
        t = axis(.85)
        room = noise(t, 190, 5500)*exp(-5*t/.85)*(t>.026)
        room /= np.linalg.norm(room)
        out[:, ch] += .168*signal.fftconvolve(out[:, ch], room)[:len(out)]
    full = axis(dur)
    out *= (np.clip(full/.005,0,1)*np.clip((dur-full)/.19,0,1))[:,None]
    # Leave gain and true-peak matching to the two delivery encoders.
    out = np.tanh(out*1.37)
    with wave.open(str(key)+".wav", "wb") as w:
        w.setparams((2, 2, SR, 0, "NONE", ""))
        w.writeframes((out*31600).astype("<i2").tobytes())
