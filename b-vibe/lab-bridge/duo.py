"""Two scarves, one bridge. Original two-part score using the solo's instruments."""
import wave

import numpy as np
from numpy import exp, pi, sin
from scipy import signal

from canvas_audio import SR, axis, track


def mix(page, i, key, dur):
    score = page.evaluate("i=>stageFor(i).events", i)
    brown, gold = score["a"], score["b"]
    nodes, reply = brown["nodes"], gold["nodes"]
    hello = gold["hello"]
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


    def marimba(at, f, level, pan, d):
        # Short, thick wooden bars. Avoid a strong second partial at the handoff.
        t = axis(d)
        p = tau*f*(t+.00018*(1-exp(-90*t)))
        body = sin(p)+.15*sin(2.01*p)*exp(-14*t)
        hit = .32*sin(3.98*p)*exp(-24*t)+.13*sin(9.12*p)*exp(-55*t)
        x = (body+hit)*(1-exp(-920*t))*exp(-4.5*t/d)
        x += .06*noise(t, 740, 2870)*exp(-88*t)*(1-exp(-1700*t))
        put(at, x, level, pan)

    # A paw, then a questioning upward third. The warm window answers.
    paw(.018, .15, -.35)
    call(.075, 69, .37, .23, -.34, True)
    strings(.005, [50,57,61,66], 1.46, .035)
    celesta(.256, hz(78), .115, .37)
    celesta(.452, hz(81), .133, .41)
    bells(.48, .071, .52)
    pluck(.6, 38, .144, .71)
    pluck(1, 45, .134, .71)

    # The pen is dry and close. Its ten pinpricks remain quieter than the tune.
    pencil_length = nodes[-1]["draw"]/30-.6
    t = axis(pencil_length)
    contact = np.array([pt["draw"]/30 for pt in nodes])
    press = np.interp(t+.6, contact, [.66,.94,.72,.78,1,.7,.91,.76,.64,.98])
    grain = .83+.14*sin(51*t)+.09*sin(156*t)+.13*sin(318*t+sin(62*t))
    pencil = noise(t, 940, 4740) + .5*noise(t, 3500, 7440)
    put(.6, pencil*grain*press*np.clip(t*47,0,1)*np.clip((pencil_length-t)*23,0,1),
        .018, -.37+.74*t/pencil_length)
    for j, a in enumerate(contact):
        t = axis(.09)
        click = sin(phase(785+810*exp(-42*t))) + .33*noise(t, 1650, 6050)
        put(a, click*(1-exp(-2000*t))*exp(-60*t), .087, (j-4.5)/12)

    # The second approach stays to the left while the first dog moves right.
    for j, at in enumerate([3.42, 3.776, 3.984, 4.34]):
        paw(at, .066+.013*j, -.61+.049*j)
    bells(3.507, .056, -.6)
    for k, lane in enumerate((nodes, reply)):
        jump = lane[0]["f"]/30-.4
        for dt in ([-.365,-.227,-.116,0] if k==0 else [-.116,0]):
            paw(jump+dt, .141 if k==0 else .079, -.42)
        t = axis(.31)
        lift = .17*noise(t, 560, 2100)+sin(phase(195+345*(1-exp(-7*t))+90*k))
        put(jump, lift*sin(pi*t/.31)**1.65, [.12,.067][k], -.44+.72*t)

    # Brown leads in wood. Shorten the E under the simultaneous glass D.
    for j, pt in enumerate(nodes):
        a, f, pan = pt["f"]/30, pt["hz"], (j-4.5)/11
        paw(a, .13 if j<8 else .087, pan, .34)
        amp = [.39,.346,.375,.39,.32,.328,.355,.363,.291,.394][j]
        d = [.96,.84,.88,1.1,.56,.86,.92,.84,.52,.78][j]
        marimba(a, f, amp, pan, d)
        if j in (0,3,7,9):
            pluck(a+.009, 69+12*np.log2(f/440)-12, .085, .51, pan)

    # Gold has an octave shimmer, keeping the same fundamental and trajectory.
    # Let the last brown note through between the second and third gold notes.
    for j, pt in enumerate(reply):
        a, f, pan = pt["f"]/30, pt["hz"], (j-4.5)/11
        paw(a, .089 if j<3 else .128, pan, .18)
        amp = [.196,.251,.321,.364,.307,.309,.322,.328,.321,.42][j]
        d = [1.18,.59,.95,1.27,.58,.85,1,1.01,1.13,1.68][j]
        celesta(a, f, amp, pan, d)
        celesta(a+.005, f*2, [.229,.154,.131,.139,.112,.12,.12,.11,.128,.145][j],
                pan-.08, .54 if j==1 else .82)

    # One continuous bass part. Omit the offbeats while the two leads cross.
    for a, bass, chord in [
        (1.8,38,(57,66)), (2.6,42,(57,62)), (3.4,43,(59,62)), (4.2,40,(55,59)),
        (5,38,()), (5.8,42,()), (6.6,43,(59,62)), (7.4,40,()), (8.2,45,(55,61))]:
        pluck(a, bass, .208 if chord else .167, .92)
        for k, n in enumerate(chord):
            pluck(a+.205+.01*k, n, .092, .33, -.32+.6*k)
        if chord:
            bells(a+.365, .064, -.52)
    for a, chord, d in [(2.88,[47,55,62],1.2), (4.07,[45,52,55],.93),
                         (4.93,[50,57,62],1.03), (5.88,[47,54,62],1.36),
                         (7.1,[40,55,59],1.13), (8.09,[45,52,61],.69)]:
        strings(a, chord, d, .023)

    # Two soft feet on the sill, a wooden hinge, footsteps fading indoors, latch.
    door = brown["end"]
    paw(door, .219, .43, .62)
    paw(door+.067, .149, .45, .42)
    t = axis(.265)
    crank = phase(247 + 123*sin(pi*t/.33) + 8*sin(194*t))
    hinge = (sin(crank)+.42*sin(2*crank)+.16*noise(t, 650, 1980))*sin(pi*t/.265)
    put(6.01, hinge, .058, .51)
    for k, at in enumerate([6.16,6.545,6.93]):
        paw(at, .114-.022*k, .43+.044*k, .49)
    t = axis(.17)
    shut = (sin(tau*147*t)+.38*sin(tau*266*t)+.14*noise(t, 980, 3390))*exp(-32*t)
    put(6.923, shut*(1-exp(-1300*t)), .149, .51)
    put(7.06, (noise(t, 1700, 5100)+sin(tau*1555*t))*exp(-113*t), .062, .54)

    # Draw the changed interval in pitch. Duck the glissando at each footfall.
    begin, finish = [frame / 30 for frame in score.get("lift", [215, 245])]
    t = axis(finish-begin)
    u = t/(finish-begin)
    progress = u*u*(3-2*u)
    f0, f1 = nodes[-1]["hz"], reply[-1]["hz"]
    p = phase(f0*(f1/f0)**progress)
    g = (1-exp(-24*t))*np.clip((finish-begin-t)/.095, 0, 1)
    for pt in reply:
        g *= 1-.54*exp(-((t+begin-pt["f"]/30-.033)/.065)**2)
    pencil = noise(t, 1350, 4770)*(.33+.085*sin(130*t))
    put(begin, (sin(p)+.25*sin(2*p)+pencil)*g, .107, .36)
    bells(finish-.015, .079, .41)

    # The raised note finally springs up to the roof.
    leap, end = reply[-1]["f"]/30, gold["end"]
    flight = max(.08, end-leap)
    t = axis(flight)
    u = t/flight
    pluck(leap, 38, .234, 1.03)
    for j, n in enumerate([78,81,85,86]):
        celesta(leap+flight*(.16+.125*j), hz(n), .109-.011*j, .36-.15*j, .78)
    bells(leap+.074, .124, .4)
    f = f1 * (.5+.96*sin(pi*u*.85))
    put(leap, (sin(phase(f))+.36*noise(t, 720, 3310))*sin(pi*u)**1.5, .084, .24+.21*u)
    paw(end, .32, .34, .21)
    paw(end+.061, .21, .38, .4)
    t = axis(.32)
    put(end+.07, noise(t, 620, 4710)*exp(-14*t)*(1-exp(-160*t)), .074, .34)
    pluck(end+.084, 38, .22, 1.17)
    strings(end, [50,57,62,66], max(.38, dur-end), .04)
    bells(hello, .102, .5)

    # Trade a pair of little sung barks, then resolve the opening third together.
    space = min(.34, max(.15, (dur-hello-.36)/2))
    call(hello+.022, 69, .82*space, .26, .46, True)
    call(hello+space, 74, .9*space, .294, -.14)
    last = hello+2*space
    for j, n in enumerate([50,66,69,74]):
        celesta(last+j*.024, hz(n), [.159,.147,.157,.194][j], -.35+.21*j, 1.36)
    bells(last+.098, .073, -.27)

    # One short stereo room for all the voices.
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
