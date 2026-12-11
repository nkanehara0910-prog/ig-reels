"""オリジナルBGMの自動生成（著作権フリー・ループなしで指定の長さぶん作る）
style: 'study'（受験生：明るめ・軽いビート 92BPM） / 'calm'（保護者：ゆっくり・ビートなし 72BPM）"""
import numpy as np, wave, sys
SR = 44100

def note(f, t, dur, kind='keys'):
    n = int(dur * SR); tt = np.arange(n) / SR
    if kind == 'keys':
        x = sum(a * np.sin(2*np.pi*f*h*tt) for h, a in ((1, 1), (2, .35), (3, .12), (4, .05)))
        env = np.minimum(1, tt / .01) * np.exp(-tt * 2.2)
    elif kind == 'pad':
        x = sum(np.sin(2*np.pi*f*d*tt + p) for d, p in ((1, 0), (1.004, 1), (.996, 2))) / 3
        env = np.minimum(1, tt / .6) * np.minimum(1, (dur - tt) / .6).clip(0)
    else:  # bass
        x = np.sin(2*np.pi*f*tt) + .2*np.sin(2*np.pi*2*f*tt)
        env = np.minimum(1, tt / .02) * np.exp(-tt * 1.5)
    return x * env

def hz(m): return 440 * 2 ** ((m - 69) / 12)

def make(style, total, out):
    rng = np.random.default_rng(7)
    bpm = 92 if style == 'study' else 72
    beat = 60 / bpm
    # Am7 - Fmaj7 - C - G6（受験生） / Fmaj7 - Em7 - Dm7 - Cmaj7（保護者）
    prog = ([[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 60, 64], [55, 59, 62, 64]] if style == 'study'
            else [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]])
    n = int((total + 2) * SR); mix = np.zeros(n)
    def add(x, t, g):
        i = int(t * SR); j = min(n, i + len(x))
        if i < n: mix[i:j] += g * x[:j - i]
    bar = beat * 4; t = 0; k = 0
    while t < total + 1:
        ch = prog[k % 4]
        add(note(hz(ch[0] - 12), t, bar, 'bass'), t, .32)
        add(note(hz(ch[0]), t, bar, 'pad'), t, .10)
        for m in ch[1:]:
            add(note(hz(m), t, bar, 'pad'), t, .07)
        # アルペジオ（8分）
        arp = ch + [ch[1] + 12, ch[2] + 12, ch[1] + 12, ch[3]]
        step = beat / 2 if style == 'study' else beat
        for s in range(int(bar / step)):
            m = arp[s % len(arp)] + 12
            add(note(hz(m), t + s * step, 1.2, 'keys'), t + s * step, .07 if style == 'study' else .06)
        if style == 'study':
            for b in range(4):
                tb = t + b * beat
                kt = np.arange(int(.18 * SR)) / SR
                kick = np.sin(2*np.pi*(55 + 70*np.exp(-kt*30))*kt) * np.exp(-kt*18)
                if b in (0, 2): add(kick, tb, .35)
                hh = rng.standard_normal(int(.05*SR)) * np.exp(-np.arange(int(.05*SR))/SR*90)
                hh = np.diff(hh, prepend=0)
                add(hh, tb + beat/2, .05)
                if b in (1, 3):
                    sn = rng.standard_normal(int(.15*SR)) * np.exp(-np.arange(int(.15*SR))/SR*25)
                    add(np.diff(sn, prepend=0) * .6, tb, .07)
        t += bar; k += 1
    # 軽い残響（フィードバック遅延）と、こもらせる1次ローパス
    for d, g in ((0.113, .25), (0.271, .18), (0.397, .12)):
        dn = int(d * SR); mix[dn:] += g * mix[:-dn]
    y = np.empty_like(mix); a = .35; acc = 0.0
    y = np.convolve(mix, np.ones(6) / 6, mode='same')
    y = y[:int(total * SR)]
    fade = int(1.5 * SR); y[-fade:] *= np.linspace(1, 0, fade); y[:int(.3*SR)] *= np.linspace(0, 1, int(.3*SR))
    y = y / (np.abs(y).max() + 1e-9) * .9
    st = np.stack([y, np.roll(y, 220) * .96], 1)
    with wave.open(out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())

if __name__ == '__main__':
    make(sys.argv[1], float(sys.argv[2]), sys.argv[3])
