#!/usr/bin/env python3
"""二択比較型（左右に2つのやり方を並べ「どちら？」→答え・8秒）。仕様は Notion「仕様書｜二択比較型」。
  python3 types/nitaku/render_nitaku.py posts.json REPO_DIR [--bgm-dir BGM_DIR] [--frames-dir DIR]
posts の各要素: key, datetime, account(保護者/受験生), pattern(A/B/C), grade,
  title([2行] 各11字), left/right({label(7字), pts([2つ] 各11字)}), answer(L/R),
  reason([1〜2行] 各13字), caption
（2026-12-09夜、分析タスク版が Project にありこの環境から読めないため、毎晩の投稿作成タスクが仕様書2・3・8章から作成。
  render() と __main__ は story と同じ）
"""
import json, os, subprocess, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'zukai_anime'))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
import render_zukai as Z
import bgm_util
from render_qa import line_width
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = Z.W, Z.H, Z.FPS
TOTAL = 8.0
END = 6.8
ANS_T = 4.2
REASON_T = 5.0
PT_T = ((0, 0, 1.4), (1, 0, 2.0), (0, 1, 2.6), (1, 1, 3.2))  # (side, idx, t)
TITLE_CY = 330
PANEL_Y0, PANEL_Y1 = 520, 1430
LABEL_CY = 640
PT_CY = (880, 1080)
Q_CY = 1300
BAND_Y0, BAND_Y1 = 1450, 1710
TYPE = '二択比較'
INK = (34, 38, 52)
NAVY = (24, 34, 66)
YEL = (255, 214, 64)
GREEN = (46, 170, 90)
RED = (226, 72, 72)
PANEL = ((228, 241, 255), (255, 236, 218))
ENDCARD = {'受験生': 'コメント『計画表』で\n学習計画表を無料でお届けします',
           '保護者': 'コメント『ロードマップ』で\n合格ロードマップを無料でお届け'}
PATTERNS = {'A': '問い', 'B': '後悔', 'C': '人の対比'}
TAMEGUCHI = ('どっち', 'わかる？', 'してみて', 'しないで', 'やめて', 'だよね', 'するね', 'じゃん')
FRAME_TIMES = (0.2, 1.0, 1.7, 2.3, 3.5, 4.5, 5.3, 6.4, 7.2, 7.9)


def F(w, s):
    return Z.F(w, s)


def fit(s, w, size, minsize, maxw):
    for sz in range(size, minsize - 1, -2):
        f = F(w, sz)
        if line_width(s, f) <= maxw:
            return f
    return F(w, minsize)


def check(p):
    e = []
    for k in ('key', 'datetime', 'account', 'pattern', 'title', 'left', 'right', 'answer', 'reason', 'caption'):
        if k not in p:
            e.append(f'{k} がない')
    if e:
        return e
    if p['account'] not in Z.ACCENT:
        e.append('account は 保護者／受験生')
    if p['pattern'] not in PATTERNS:
        e.append('pattern は A／B／C')
    if len(p['title']) != 2 or any(Z.zlen(s) > 11 for s in p['title']):
        e.append('title は2行・各11字まで')
    for side in ('left', 'right'):
        s = p[side]
        if not 1 <= Z.zlen(s['label']) <= 7:
            e.append(f'{side}.label は1〜7字')
        if len(s['pts']) != 2 or any(Z.zlen(x) > 11 for x in s['pts']):
            e.append(f'{side}.pts は2つ・各11字まで')
    if p['answer'] not in ('L', 'R'):
        e.append('answer は L／R')
    if not 1 <= len(p['reason']) <= 2 or any(Z.zlen(s) > 13 for s in p['reason']):
        e.append('reason は1〜2行・各13字まで')
    screen = ''.join(p['title']) + ''.join(p[s]['label'] + ''.join(p[s]['pts']) for s in ('left', 'right')) + ''.join(p['reason'])
    for w in TAMEGUCHI:
        if w in screen:
            e.append(f'画面の文字にタメ口「{w}」')
    if p['account'] == '保護者':
        if '『ロードマップ』とコメント' not in p['caption']:
            e.append('保護者用キャプションに『ロードマップ』のコメント案内がない')
    elif '『計画表』とコメント' not in p['caption']:
        e.append('受験生用キャプションに『計画表』のコメント案内がない')
    for w in ('円', '半額', 'note.com', '無料個別相談', '無料相談', '無料体験'):
        if w in p['caption']:
            e.append(f'キャプションに「{w}」がある')
    for w in TAMEGUCHI:
        if w in p['caption']:
            e.append(f'キャプションにタメ口「{w}」')
    if len(p['caption']) > 2200:
        e.append('キャプションが2200字を超えている')
    return e


def background():
    im = Image.new('RGBA', (W, H), (251, 248, 238, 255))
    d = ImageDraw.Draw(im)
    for y in range(200, H, 64):
        d.line([(0, y), (W, y)], fill=(214, 222, 232, 255), width=2)
    d.rectangle([0, PANEL_Y0, W / 2, PANEL_Y1], fill=PANEL[0] + (255,))
    d.rectangle([W / 2, PANEL_Y0, W, PANEL_Y1], fill=PANEL[1] + (255,))
    d.rectangle([W / 2 - 4, PANEL_Y0, W / 2 + 4, PANEL_Y1], fill=(255, 255, 255, 255))
    return im


def title_layer(p):
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    f = min((fit(s, 'Black', 96, 64, W - 100) for s in p['title']), key=lambda f: f.size)
    for i, s in enumerate(p['title']):
        d.text((W / 2, TITLE_CY - 64 + 128 * i), s, font=f, fill=INK + (255,), anchor='mm',
               stroke_width=6, stroke_fill=(255, 255, 255, 255))
    # 札（A／B とやり方名）
    for side, key in enumerate(('left', 'right')):
        cx = W / 4 + side * W / 2
        txt = ('A ' if side == 0 else 'B ') + p[key]['label']
        fl = fit(txt, 'Black', 54, 36, W / 2 - 90)
        tw = line_width(txt, fl) + 60
        d.rounded_rectangle([cx - tw / 2, LABEL_CY - 50, cx + tw / 2, LABEL_CY + 50], 24, fill=NAVY + (255,))
        d.text((cx, LABEL_CY), txt, font=fl, fill=(255, 255, 255, 255), anchor='mm')
    return L


def draw_pt(d, txt, side, idx, a):
    cx = W / 4 + side * W / 2
    cy = PT_CY[idx] + 60 * (1 - a)
    A = int(255 * a)
    x0, x1 = cx - 240, cx + 240
    d.rounded_rectangle([x0, cy - 66, x1, cy + 66], 22, fill=(255, 255, 255, A), outline=(210, 214, 224, A), width=3)
    f = fit(txt, 'Bold', 46, 32, 440)
    d.text((cx, cy), txt, font=f, fill=INK + (A,), anchor='mm')


def draw_check(d, cx, cy, r, a):
    A = int(255 * a)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GREEN + (A,), outline=(255, 255, 255, A), width=8)
    d.line([(cx - r * 0.45, cy + r * 0.02), (cx - r * 0.1, cy + r * 0.38), (cx + r * 0.5, cy - r * 0.35)],
           fill=(255, 255, 255, A), width=int(r * 0.22), joint='curve')


def draw_cross(d, cx, cy, r, a):
    A = int(255 * a)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=RED + (A,), outline=(255, 255, 255, A), width=8)
    k = r * 0.42
    d.line([(cx - k, cy - k), (cx + k, cy + k)], fill=(255, 255, 255, A), width=int(r * 0.22))
    d.line([(cx - k, cy + k), (cx + k, cy - k)], fill=(255, 255, 255, A), width=int(r * 0.22))


def frame(p, bg, tl, t):
    acc = Z.ACCENT[p['account']]
    im = bg.copy()
    win = 0 if p['answer'] == 'L' else 1
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    # 特徴の札
    for side, idx, st in PT_T:
        if t >= st:
            key = ('left', 'right')[side]
            draw_pt(d, p[key]['pts'][idx], side, idx, Z.ease(min(1.0, (t - st) / 0.3)))
    im.alpha_composite(tl)
    im.alpha_composite(L)
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    if t < ANS_T:
        s = 1.0 + 0.06 * math.sin(t * 2 * math.pi / 1.2)
        r = 82 * s
        d.ellipse([W / 2 - r, Q_CY - r, W / 2 + r, Q_CY + r], fill=YEL + (255,), outline=NAVY + (255,), width=6)
        d.text((W / 2, Q_CY - 4), '？', font=F('Black', int(104 * s)), fill=NAVY + (255,), anchor='mm')
    else:
        a = Z.ease(min(1.0, (t - ANS_T) / 0.35))
        lx0 = 0 if win == 1 else W / 2
        d.rectangle([lx0, PANEL_Y0, lx0 + W / 2, PANEL_Y1], fill=(20, 24, 36, int(120 * a)))
        wx0 = 0 if win == 0 else W / 2
        d.rectangle([wx0 + 8, PANEL_Y0 + 8, wx0 + W / 2 - 8, PANEL_Y1 - 8], outline=GREEN + (int(255 * a),), width=14)
        sc = 0.6 + 0.4 * a
        draw_check(d, wx0 + W / 4, Q_CY, 92 * sc, a)
        draw_cross(d, (W / 2 - wx0) + W / 4, Q_CY, 80 * sc, a)
        # 下の帯
        d.rounded_rectangle([40, BAND_Y0, W - 40, BAND_Y1], 30, fill=NAVY + (int(240 * a),))
        lab = p[('left', 'right')[win]]['label']
        ans = f'正解は「{lab}」'
        d.text((W / 2, BAND_Y0 + 56), ans, font=fit(ans, 'Black', 62, 44, W - 140), fill=YEL + (int(255 * a),), anchor='mm')
        if t >= REASON_T:
            b = Z.ease(min(1.0, (t - REASON_T) / 0.35))
            rs = p['reason']
            fr = min((fit(s, 'Bold', 54, 38, W - 160) for s in rs), key=lambda f: f.size)
            base = BAND_Y0 + 165 if len(rs) == 1 else BAND_Y0 + 148
            for i, s in enumerate(rs):
                d.text((W / 2, base + 68 * i), s, font=fr, fill=(255, 255, 255, int(255 * b)), anchor='mm')
    im.alpha_composite(L)
    if t >= END:
        a = Z.ease(min(1.0, (t - END) / 0.4))
        L = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(L)
        d.rectangle([0, 170, W, H], fill=(10, 14, 26, int(120 * a)))
        Z.SUB_CY = 1000
        Z.draw_sub(L, d, p.get('endcard') or ENDCARD[p['account']], a)
        im.alpha_composite(L)
    od = ImageDraw.Draw(im)
    od.rectangle([0, 0, W, 170], fill=(20, 26, 44, 255))
    od.rectangle([0, 0, W * t / TOTAL, 9], fill=Z.rgba(acc, 1))
    Z.draw_brand(im)
    return im.convert('RGB')


def render(p, repo, bgm_dir, idx=0, frames_dir=None):
    bg = background()
    tl = title_layer(p)
    out = os.path.join(repo, 'videos', p['key'] + '.mp4')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bgm = Z.pick_bgm(p, bgm_dir, idx) if bgm_dir else None
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
           '-r', str(FPS), '-i', '-']
    if bgm:
        bsrc, bst = bgm_util.resolve(bgm_dir, bgm, TOTAL)
        cmd += ['-ss', f'{bst:.2f}', '-i', bsrc, '-filter_complex',
                f'[1:a]atrim=0:{TOTAL:.3f},asetpts=N/SR/TB,volume=0.8,afade=t=in:d=0.3,afade=t=out:st={TOTAL-0.8:.2f}:d=0.8[a]',
                '-map', '0:v', '-map', '[a]']
    else:
        cmd += ['-f', 'lavfi', '-t', f'{TOTAL:.3f}', '-i', 'anullsrc=channel_layout=stereo:sample_rate=44100',
                '-map', '0:v', '-map', '1:a']
    cmd += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
            '-b:a', '160k', '-ar', '44100', '-t', f'{TOTAL:.3f}', '-movflags', '+faststart', out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(TOTAL * FPS)):
        pr.stdin.write(frame(p, bg, tl, i / FPS).tobytes())
    pr.stdin.close()
    if pr.wait():
        raise SystemExit('ffmpeg 失敗: ' + p['key'])
    if frames_dir:
        os.makedirs(frames_dir, exist_ok=True)
        for tt in FRAME_TIMES:
            frame(p, bg, tl, tt).save(os.path.join(frames_dir, f'{p["key"]}_{tt:04.1f}.png'))
    return out, bgm


if __name__ == '__main__':
    args = sys.argv[1:]
    opts = {}
    for k in ('--bgm-dir', '--frames-dir'):
        if k in args:
            i = args.index(k); opts[k] = args[i + 1]; del args[i:i + 2]
    posts_path, repo = args
    posts = json.load(open(posts_path, encoding='utf-8'))
    errs = [f'{p.get("key")}: {e}' for p in posts for e in check(p)]
    if errs:
        raise SystemExit('チェックに失敗:\n' + '\n'.join(errs))
    by_day, s_idx = {}, 0
    for p in posts:
        out, bgm = render(p, repo, opts.get('--bgm-dir'), s_idx, opts.get('--frames-dir'))
        s_idx += p['account'] == '受験生'
        print(f'OK {out} {TOTAL}秒 bgm={bgm}')
        if p['key'].startswith('proto_'):
            continue
        item = {'key': p['key'], 'datetime': p['datetime'], 'account': p['account'],
                'title': '\n'.join(p['title']), 'caption': p['caption']}
        item.update(type=TYPE, video=f'videos/{p["key"]}.mp4', bgm=(bgm or '').replace('.m4a', ''))
        for k in ('pattern', 'grade'):
            if p.get(k):
                item[k] = p[k]
        by_day.setdefault(p['datetime'][:10].replace('/', '-'), []).append(item)
    for day, items in by_day.items():
        qp = os.path.join(repo, 'queue', f'{day}.json')
        cur = json.load(open(qp, encoding='utf-8')) if os.path.exists(qp) else []
        keys = {i['key'] for i in items}
        cur = [c for c in cur if c['key'] not in keys] + items
        with open(qp, 'w', encoding='utf-8') as f:
            json.dump(cur, f, ensure_ascii=False, indent=1)
        print(f'queue/{day}.json: {len(cur)}件')
