#!/usr/bin/env python3
"""MedWolf版 アフレコ・映像つなぎリール（R2_afureko v1 を受験用2アカウント向けに置き換え）
  python3 afreel_mw.py post.json out.mp4 --broll DIR --tts DIR [--bgm FILE --bgm-start S]
post.json: {"account":"受験生|保護者", "cuts":[{audio, bg:{type:broll,src,ss,crop_top}|{type:page,img,box:[x0,y0,x1,y1]},
           heading?, band?:{text,color:red|blue|orange}, boxes?:[{n,title,sub}], sub, end?:{lines:[..], button}}]}
"""
import json, os, subprocess, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
GAP = 0.12
TAIL = 1.4
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
FONT_B = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
COL = {'red': (214, 40, 40), 'blue': (30, 90, 220), 'orange': (236, 104, 32)}
FG_TOP = 520  # 横長素材を置く位置
# iPhoneでは9:16の動画が縦いっぱいに拡大され、左右が約100pxずつ切れて表示される（2026-12-12 保護者リールで見切れ。仕様書 v3）。
# 文字・箱・帯はすべて SAFE_X より内側に収める。
SAFE_X = 110
SAFE_W = W - 2 * SAFE_X
CREDIT_TOP = 420  # 監修の表示は帯の下に置く（画面の最上部はステータスバーと戻るボタンに隠れる）


def F(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size, index=0)


def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).decode())


def tw(d, s, f):
    b = d.textbbox((0, 0), s, font=f)
    return b[2] - b[0]


def wrap(s, f, maxw):
    d = ImageDraw.Draw(Image.new('L', (1, 1)))
    if '\n' in s:  # 手で改行した字幕はそのまま（3行まで。2026-12-13 長い字幕のはみ出し対策）
        return s.split('\n')
    # 句読点のあとで切れるところを優先
    if tw(d, s, f) <= maxw:
        return [s]
    best = None
    for i in range(len(s) // 3, len(s) * 2 // 3 + 2):
        a, b = s[:i], s[i:]
        if tw(d, a, f) <= maxw and tw(d, b, f) <= maxw:
            hira = lambda ch: 'ぁ' <= ch <= 'ゟ'
            score = abs(len(a) - len(b)) - (12 if a[-1] in '、。' else 0) + (6 if hira(a[-1]) and hira(b[0]) else 0)
            if best is None or score < best[0]:
                best = (score, [a, b])
    return best[1] if best else [s]


def outline_text(layer, xy, s, f, fill=(255, 255, 255), stroke=7, anchor='mm'):
    d = ImageDraw.Draw(layer)
    d.text(xy, s, font=f, fill=fill + (255,), anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))


def band_layer(text, color, heading=None):
    L = Image.new('RGBA', (W, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    y = 300
    if heading:
        fh = F(84)
        while tw(d, heading, fh) > SAFE_W:
            fh = F(fh.size - 4)
        outline_text(L, (W / 2, 300), heading, fh)
        y = 420
    f = F(78)
    while tw(d, text, f) + 44 > SAFE_W:
        f = F(f.size - 2)
    w = tw(d, text, f) + 44
    d.rectangle([W / 2 - w / 2, y - 58, W / 2 + w / 2, y + 58], fill=COL[color] + (255,))
    d.text((W / 2, y), text, font=f, fill=(255, 255, 255, 255), anchor='mm')
    return L


def box_img(n, title, sub, color):
    ft, fs = F(66), F(40, bold=True)
    d = ImageDraw.Draw(Image.new('L', (1, 1)))
    while 130 + max(tw(d, title, ft), tw(d, sub, fs)) + 40 > SAFE_W:
        ft, fs = F(ft.size - 2), F(fs.size - 2, bold=True)
    bw = max(tw(d, title, ft), tw(d, sub, fs)) + 40
    h = 140
    im = Image.new('RGBA', (130 + bw, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 10, 112, h - 10], fill=COL[color] + (255,))
    d.rectangle([116, 4, 134 + bw, h + 4], fill=(0, 0, 0, 60))
    d.text((56, h / 2), str(n), font=F(70), fill=(255, 255, 255, 255), anchor='mm')
    d.rectangle([112, 0, 130 + bw, h], fill=(255, 255, 255, 245))
    d.text((132, 46), title, font=ft, fill=(20, 22, 30, 255), anchor='lm')
    d.text((134, 108), sub, font=fs, fill=(90, 96, 110, 255), anchor='lm')
    return im


def sub_layer(s):
    L = Image.new('RGBA', (W, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    f = F(50, bold=True)
    lines = wrap(s, f, SAFE_W - 20)
    while max(tw(d, ln, f) for ln in lines) > SAFE_W - 20:
        f = F(f.size - 2, bold=True)
    for i, ln in enumerate(lines):
        outline_text(L, (W / 2, 120 - 34 * (len(lines) - 1) + 68 * i), ln, f, stroke=6)
    return L


def credit_layer(text):
    """監修の表示。1行で収まらなければ『書名』のあとで2行にする"""
    d = ImageDraw.Draw(Image.new('L', (1, 1)))
    f = F(36, bold=True)
    lines = [text]
    if tw(d, text, f) + 40 > SAFE_W:
        if '』' in text:
            i = text.index('』') + 1
            lines = [text[:i].strip(), text[i:].strip()]
        else:
            lines = wrap(text, f, SAFE_W - 40)
    while max(tw(d, ln, f) for ln in lines) + 40 > SAFE_W:
        f = F(f.size - 2, bold=True)
    lh = f.size + 14
    h = lh * len(lines) + 12
    w = max(tw(d, ln, f) for ln in lines) + 40
    L = Image.new('RGBA', (W, CREDIT_TOP + h), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    d.rectangle([W / 2 - w / 2, CREDIT_TOP, W / 2 + w / 2, CREDIT_TOP + h], fill=(20, 26, 44, 230))
    for i, ln in enumerate(lines):
        d.text((W / 2, CREDIT_TOP + 6 + lh * i + lh / 2), ln, font=f, fill=(255, 255, 255, 255), anchor='mm')
    return L


def end_layer(lines, button):
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    f = F(84)
    while max(tw(d, s, f) for s in lines) > SAFE_W:
        f = F(f.size - 2)
    y0 = 820 - 55 * (len(lines) - 1)
    for i, s in enumerate(lines):
        outline_text(L, (W / 2, y0 + 112 * i), s, f, stroke=8)
    fb = F(58)
    while tw(d, button, fb) + 60 > SAFE_W:
        fb = F(fb.size - 2)
    by = y0 + 112 * len(lines) + 40
    w = tw(d, button, fb) + 60
    d.rectangle([W / 2 - w / 2, by - 50, W / 2 + w / 2, by + 50], fill=COL['orange'] + (255,))
    d.text((W / 2, by), button, font=fb, fill=(255, 255, 255, 255), anchor='mm')
    return L


def bg_frames(cut, n, args, dark=False):
    """背景のフレーム列（numpy uint8, H×W×3）を返すジェネレータ"""
    bg = cut['bg']
    if bg['type'] == 'page':
        im = Image.open(bg['img']).convert('RGB')
        x0, y0, x1, y1 = bg['box']
        im = im.crop((x0, y0, x1, y1))
        s = max(W / im.width, H / im.height)
        im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        im = im.crop(((im.width - W) // 2, 0, (im.width - W) // 2 + W, H))
        im = im.filter(ImageFilter.GaussianBlur(4.5))  # 教材ページは中身がそのまま読めないようにぼかす（2026-12-13 教材の背景ルール）
        wash = Image.new('RGB', (W, H), (236, 238, 242))
        im = Image.blend(im, wash, 0.5)
        a = np.asarray(im)
        for _ in range(n):
            yield a
        return
    src = os.path.join(args['broll'], bg['src'] + '.mp4')
    ct = bg.get('crop_top', 0)
    vf = (f"fps={FPS},crop=iw:ih-{ct}:0:{ct},split[a][b];"
          f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},scale=270:480,boxblur=12:2,scale={W}:{H},eq=brightness=-0.12[bgv];"
          f"[b]scale={W}:-2[fg];[bgv][fg]overlay=0:{FG_TOP}")
    if dark:
        vf += ",eq=brightness=-0.28:saturation=0.6,boxblur=6:1"
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', str(bg.get('ss', 0)), '-i', src, '-an', '-filter_complex', vf,
                          '-frames:v', str(n), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    last = None
    for _ in range(n):
        buf = p.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            buf = last
        last = buf
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    p.stdout.close(); p.wait()


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def paste(base, layer, x, y, alpha=1.0, scale=1.0):
    l = layer
    if scale != 1.0:
        l = l.resize((max(1, int(l.width * scale)), max(1, int(l.height * scale))), Image.BILINEAR)
        x += (layer.width - l.width) / 2; y += (layer.height - l.height) / 2
    if alpha < 1.0:
        a = l.getchannel('A').point(lambda v: int(v * alpha)); l = l.copy(); l.putalpha(a)
    base.alpha_composite(l, (int(x), int(y)))


def synth_sfx(path_dir):
    sr = 44100
    def save(name, x):
        x = (np.clip(x, -1, 1) * 32767).astype(np.int16)
        import wave
        with wave.open(os.path.join(path_dir, name), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes())
    rng = np.random.default_rng(1)
    t = np.arange(int(sr * 0.38)) / sr
    noise = rng.standard_normal(len(t))
    # whoosh: 低→高に抜けるノイズ
    out = np.zeros_like(noise); y = 0.0
    for i, v in enumerate(noise):
        a = 0.02 + 0.25 * (i / len(t)); y += a * (v - y); out[i] = y
    env = np.sin(np.pi * t / t[-1]) ** 2
    save('whoosh.wav', out * env * 1.6)
    t = np.arange(int(sr * 0.09)) / sr
    save('pop.wav', np.sin(2 * np.pi * (900 - 3000 * t) * t) * np.exp(-t * 45) * 0.7)
    t = np.arange(int(sr * 1.3)) / sr
    save('ding.wav', (np.sin(2 * np.pi * 1318 * t) + 0.4 * np.sin(2 * np.pi * 2637 * t)) * np.exp(-t * 3.2) * 0.45)


def main():
    a = sys.argv[1:]
    opts = {}
    for k in ('--broll', '--tts', '--bgm', '--bgm-start', '--bgm-style', '--bgm-vol'):
        if k in a:
            i = a.index(k); opts[k[2:].replace('-', '_')] = a[i + 1]; del a[i:i + 2]
    post = json.load(open(a[0], encoding='utf-8')); out = a[1]
    work = out + '.work'; os.makedirs(work, exist_ok=True)
    synth_sfx(work)
    cuts = post['cuts']
    # 時間割り
    t = 0.0; plan = []
    for i, c in enumerate(cuts):
        d = dur(os.path.join(opts['tts'], c['audio'])) + GAP
        if i == len(cuts) - 1:
            d += TAIL
        plan.append((t, d)); t += d
    total = t
    nframes = int(round(total * FPS))
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', os.path.join(work, 'v.mp4')],
                           stdin=subprocess.PIPE)
    prev_band = None
    shown_boxes = []
    sfx = []
    for ci, c in enumerate(cuts):
        t0, d = plan[ci]
        n = int(round((t0 + d) * FPS)) - int(round(t0 * FPS))
        band = c.get('band')
        bkey = (band or {}).get('text'), c.get('heading')
        band_l = band_layer(band['text'], band['color'], c.get('heading')) if band else None
        animate_band = band is not None and bkey != prev_band
        prev_band = bkey
        if not c.get('boxes'):
            shown_boxes = []
        boxes = c.get('boxes') or []
        new_idx = len(boxes) - 1 if boxes else None
        box_ls = [box_img(b['n'], b['title'], b['sub'], b.get('color', 'orange')) for b in boxes]
        sub_l = sub_layer(c['sub']) if c.get('sub') else None
        end_l = end_layer(c['end']['lines'], c['end']['button']) if c.get('end') else None
        cred_l = credit_layer(post['credit']) if (c['bg']['type'] == 'page' and post.get('credit')) else None
        if c.get('sfx'):
            st_ = t0 + (0.12 if c['sfx'] == 'pop' else 0.0)
            # 重要な所だけ・1回に1種類・重ねない（前の音から1.5秒以内なら鳴らさない）
            if not sfx or st_ - sfx[-1][1] >= 1.5:
                sfx.append((c['sfx'] + '.wav', st_))
        for fi, arr in enumerate(bg_frames(c, n, opts, dark=bool(c.get('end')))):
            tt = fi / FPS
            im = Image.fromarray(arr).convert('RGBA')
            if band_l is not None:
                k = ease(tt * FPS / 8) if animate_band else 1.0
                paste(im, band_l, 0, 0 + 60 * (1 - k), alpha=k)
            for bi, bl in enumerate(box_ls):
                y = 600 + 168 * bi
                if bi == new_idx:
                    k = ease((tt - 0.12) * FPS / 6)
                    if k <= 0:
                        continue
                    paste(im, bl, SAFE_X, y, alpha=k, scale=0.9 + 0.1 * k)
                else:
                    paste(im, bl, SAFE_X, y, alpha=0.6)
            if end_l is not None:
                k = ease(tt * FPS / 8)
                paste(im, end_l, 0, 40 * (1 - k), alpha=k)
            if cred_l is not None:
                paste(im, cred_l, 0, 0)
            if sub_l is not None:
                paste(im, sub_l, 0, 1330)
            enc.stdin.write(im.convert('RGB').tobytes())
    enc.stdin.close(); enc.wait()
    # 音：声 → 効果音（小さめ）→ BGM（声が出ている間は自動で下げる）
    inputs, fl = [], []
    idx = [0]
    def add(args_):
        inputs.extend(args_); idx[0] += 1; return idx[0] - 1
    for ci, c in enumerate(cuts):
        k_ = add(['-i', os.path.join(opts['tts'], c['audio'])])
        ms = int(plan[ci][0] * 1000)
        fl.append(f'[{k_}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={ms}|{ms}[v{ci}]')
    fl.append(''.join(f'[v{i}]' for i in range(len(cuts))) + f'amix=inputs={len(cuts)}:normalize=0,apad,atrim=0:{total:.3f}[vox]')
    buses = ['[voxo]']
    fl.append('[vox]asplit=2[voxo][voxsc]')
    VOL = {'whoosh.wav': 0.10, 'pop.wav': 0.12, 'ding.wav': 0.10}
    for si, (name, st) in enumerate(sfx):
        k_ = add(['-i', os.path.join(work, name)])
        ms = int(st * 1000)
        fl.append(f'[{k_}:a]aresample=44100,aformat=channel_layouts=stereo,lowpass=f=6000,volume={VOL[name]},adelay={ms}|{ms}[s{si}]')
        buses.append(f'[s{si}]')
    bgm = opts.get('bgm')
    if opts.get('bgm_style'):
        import bgm_synth
        bgm = os.path.join(work, 'bgm.wav'); bgm_synth.make(opts['bgm_style'], total, bgm)
    if bgm:
        k_ = add(['-ss', opts.get('bgm_start', '0'), '-i', bgm])
        fl.append(f'[{k_}:a]aresample=44100,aformat=channel_layouts=stereo,atrim=0:{total:.2f},volume={opts.get("bgm_vol", "0.22")},afade=t=out:st={total-1.2:.2f}:d=1.2[bgraw]')
        fl.append('[bgraw][voxsc]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=350[bg]')
        buses.append('[bg]')
    else:
        fl.append('[voxsc]anullsink')
    fl.append(''.join(buses) + f'amix=inputs={len(buses)}:normalize=0,alimiter=limit=0.9,atrim=0:{total:.3f}[a]')
    vk = add(['-i', os.path.join(work, 'v.mp4')])
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + inputs + ['-filter_complex', ';'.join(fl),
                    '-map', f'{vk}:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', out], check=True)
    print(f'OK {out} {total:.1f}秒 {len(cuts)}カット')


if __name__ == '__main__':
    main()
