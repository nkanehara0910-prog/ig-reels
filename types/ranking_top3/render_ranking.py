#!/usr/bin/env python3
"""ランキングTOP3型（メダルの3枠を3位→1位の順に埋める・8秒）。仕様は Notion「仕様書｜ランキングTOP3型」。
  python3 types/ranking_top3/render_ranking.py posts.json REPO_DIR [--bgm-dir BGM_DIR] [--frames-dir DIR]
posts の各要素: key, datetime, account(保護者/受験生), pattern(A/B/C), grade, title(2行・各11字),
  rank([1位,2位,3位] の順に {label(8字), sub(15字)}), intro(15字・省略可), caption
（2026-11-30夜、分析タスク版が Project にありこの環境から読めないため、毎晩の投稿作成タスクが仕様書4・5・6・11・12章から作成。
  render() と __main__ は time_tape と同じ）
"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'zukai_anime'))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
import render_zukai as Z
import bgm_util
from render_qa import draw_line, line_width
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = Z.W, Z.H, Z.FPS
TOTAL = 8.0
END = 6.7                      # ここからCTA
SHOW = {3: 1.2, 2: 2.8, 1: 4.5}  # 各順位が出る秒
SLIDE = 0.35
TYPE = 'ランキングTOP3型'
HOOK_CY = 330
BOX_X0, BOX_X1, BOX_H, BOX_R = 90, 990, 210, 34
BOX_CY = {1: 720, 2: 990, 3: 1260}
MEDAL_CX, MEDAL_R = 190, 70
MEDAL = {1: (236, 186, 60), 2: (190, 196, 206), 3: (196, 128, 74)}
LABEL_X = 300
SUB_CY = 1600
Z.SUB_CY = SUB_CY
INTRO = '3位から発表します'  # 2026-12-02 敬語（くろさん指定）
# 2026-12-01 くろさん決定：動画で完結する型は最後にエンドカード（無料プレゼント名＋無料＋CTA、価格なし）
ENDCARD = {'受験生': 'コメント『計画表』で\n学習計画表を無料でお届け',
           '保護者': 'コメント『ロードマップ』で\n合格ロードマップを無料でお届け'}
PATTERNS = {'A': '宣言「〜TOP3」', 'B': '予想させる問い「〜、1位わかる？」', 'C': '告白「僕が〜TOP3」'}
ACC2 = (255, 214, 64)  # 1位のふち


def check(p):
    e = []
    for k in ('key', 'datetime', 'account', 'pattern', 'title', 'rank', 'caption'):
        if k not in p:
            e.append(f'{k} がない')
    if e:
        return e
    if p['account'] not in Z.ACCENT:
        e.append('account は 保護者／受験生')
    if p['pattern'] not in PATTERNS:
        e.append('pattern は A／B／C')
    tl = p['title'].split('\n')
    if len(tl) > 2 or any(Z.zlen(l) > 11 for l in tl):
        e.append('title は2行・各11字まで')
    r = p['rank']
    if len(r) != 3:
        e.append('rank は3つ（1位,2位,3位の順）')
    for i, it in enumerate(r):
        if Z.zlen(it.get('label', '')) > 8 or not it.get('label'):
            e.append(f'{i+1}位 label「{it.get("label")}」は1〜8字')
        if Z.zlen(it.get('sub', '')) > 15:
            e.append(f'{i+1}位 sub「{it.get("sub")}」は15字まで')
    if Z.zlen(p.get('intro', INTRO)) > 15:
        e.append('intro は15字まで')
    # 2026-12-01 くろさん決定：保護者用はコメント→DM（『ロードマップ』『チェック』）、受験生用は公式LINE
    if p.get('account') == '保護者':
        if not any(f'『{w}』とコメント' in p['caption'] for w in ('ロードマップ', 'チェック')):
            e.append('保護者用キャプションに『ロードマップ』か『チェック』のコメント案内がない')
    elif '『計画表』とコメント' not in p['caption']:
        e.append('受験生用キャプションに『計画表』のコメント案内がない')
    for w in ('円', '半額', 'note.com'):
        if w in p['caption']:
            e.append(f'キャプションに「{w}」がある（価格・有料商品は書かない）')
    if len(p['caption']) > 2200:
        e.append('キャプションが2200字を超えている')
    return e


def F(w, s):
    return Z.F(w, s)


def outline_text_c(d, s, f, cx, cy, alpha=1.0, stroke=8):
    w = line_width(s, f)
    bb = f.getbbox('漢')
    d.text((cx - w / 2, cy - (bb[1] + bb[3]) / 2), s, font=f, fill=(255, 255, 255, int(255 * alpha)),
           stroke_width=stroke, stroke_fill=(0, 0, 0, int(255 * alpha)))


def hook(L, d, title):
    f = F('Black', 74)
    lines = title.split('\n')
    lh = 100
    w = max(line_width(l, f) for l in lines) + 70
    h = len(lines) * lh + 40
    d.rectangle([W / 2 - w / 2, HOOK_CY - h / 2, W / 2 + w / 2, HOOK_CY + h / 2], fill=(0, 0, 0, 205))
    for i, l in enumerate(lines):
        Z.text_c(d, L, l, f, W / 2, HOOK_CY - (len(lines) - 1) * lh / 2 + i * lh, (255, 255, 255, 255))


def medal(d, n, cy, scale=1.0):
    r = MEDAL_R * scale
    cx = MEDAL_CX
    d.polygon([(cx - 44, cy - r + 6), (cx - 10, cy - r + 6), (cx - 30, cy - r - 46), (cx - 62, cy - r - 46)], fill=(60, 110, 220, 255))
    d.polygon([(cx + 10, cy - r + 6), (cx + 44, cy - r + 6), (cx + 62, cy - r - 46), (cx + 30, cy - r - 46)], fill=(225, 70, 80, 255))
    c = MEDAL[n]
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c + (255,), outline=tuple(int(v * 0.75) for v in c) + (255,), width=8)
    f = F('Black', int(76 * scale))
    d.text((cx, cy + 2), str(n), font=f, fill=(255, 255, 255, 255), anchor='mm',
           stroke_width=3, stroke_fill=tuple(int(v * 0.6) for v in c) + (255,))


def label_font(s):
    for size in range(84, 55, -2):
        f = F('Black', size)
        if LABEL_X + line_width(s, f) <= BOX_X1 - 40:
            return f
    return F('Black', 56)


def frame(p, bg, t):
    acc = Z.ACCENT[p['account']]
    items = {1: p['rank'][0], 2: p['rank'][1], 3: p['rank'][2]}
    im = bg.copy()
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    for n, cy in BOX_CY.items():
        sd.rounded_rectangle([BOX_X0 + 10, cy - BOX_H / 2 + 14, BOX_X1 + 10, cy + BOX_H / 2 + 14], BOX_R, fill=(0, 0, 0, 120))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    for n, cy in BOX_CY.items():
        st = SHOW[n]
        shown = t >= st
        q = Z.ease((t - st) / SLIDE) if shown else 0.0
        fill = tuple(int(255 * (1 - 0.12 * q) + acc[i] * 0.12 * q) for i in range(3)) + (255,)
        outline = None
        if n == 1 and shown:
            outline = ACC2 + (255,)
        d.rounded_rectangle([BOX_X0, cy - BOX_H / 2, BOX_X1, cy + BOX_H / 2], BOX_R, fill=fill,
                            outline=outline, width=8 if outline else 0)
        sc = 1.0
        if n == 1 and st <= t < st + 0.5:
            sc = 1.0 + 0.25 * (1 - abs((t - st) / 0.25 - 1))
        medal(d, n, cy, sc)
        if shown:
            s = items[n]['label']
            f = label_font(s)
            bb = f.getbbox('漢')
            x = LABEL_X + 40 * (1 - q)
            draw_line(L, d, s, f, x, cy - (bb[1] + bb[3]) / 2, (30, 34, 46, int(255 * q)))
        else:
            f = F('Black', 84)
            bb = f.getbbox('漢')
            draw_line(L, d, '？？？', f, LABEL_X, cy - (bb[1] + bb[3]) / 2, (170, 176, 190, 255))
    if t < END:
        sub = p.get('intro', INTRO)
        for n in (3, 2, 1):
            if t >= SHOW[n]:
                sub = items[n].get('sub', '')
        if sub:
            outline_text_c(d, sub, F('Black', 62), W / 2, SUB_CY)
    hook(L, d, p['title'])
    if t >= END:
        Z.draw_sub(L, d, p.get('endcard') or ENDCARD[p['account']], Z.ease((t - END) / 0.4))
    im.alpha_composite(L)
    ImageDraw.Draw(im).rectangle([0, 0, W * t / TOTAL, 7], fill=Z.rgba(acc, 1))
    Z.draw_brand(im)
    return im.convert('RGB')


def render(p, repo, bgm_dir, idx=0, frames_dir=None):
    bg = Z.background(Z.ACCENT[p['account']])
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
        pr.stdin.write(frame(p, bg, i / FPS).tobytes())
    pr.stdin.close()
    if pr.wait():
        raise SystemExit('ffmpeg 失敗: ' + p['key'])
    if frames_dir:
        os.makedirs(frames_dir, exist_ok=True)
        for tt in (0.3, 1.0, 1.6, 3.2, 4.9, 6.4, 7.7):
            frame(p, bg, tt).save(os.path.join(frames_dir, f'{p["key"]}_{tt:04.1f}.png'))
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
        item = {k: p[k] for k in ('key', 'datetime', 'account', 'title', 'caption')}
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
