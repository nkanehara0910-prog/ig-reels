#!/usr/bin/env python3
"""もしも計算型（「もしも〜したら」を日数×時間で計算し、最後に合計を出す・8秒）。仕様は Notion「仕様書｜もしも計算型」。
  python3 types/moshimo/render_moshimo.py posts.json REPO_DIR [--bgm-dir BGM_DIR] [--frames-dir DIR]
posts の各要素: key, datetime, account(保護者/受験生), pattern(A/B/C), grade,
  hook([3行] 各9字), days({n, label}), rows([{label(6字), value(7字)}] 2〜3行),
  total({pre(8字), num(数字・カンマ・小数点 6字), unit(4字)}), pill(14字), caption
（2026-12-03夜、分析タスク版が Project にありこの環境から読めないため、毎晩の投稿作成タスクが仕様書2・3・5・6・7・9章から作成。
  render() と __main__ は ranking_top3 と同じ）
"""
import json, math, os, random, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'zukai_anime'))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
import render_zukai as Z
import bgm_util
from render_qa import line_width
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = Z.W, Z.H, Z.FPS
TOTAL = 8.0
END = 6.7
TYPE = 'もしも計算型'
PILL_CY = 1560
Z.SUB_CY = PILL_CY
NOTE_W, NOTE_H = 860, 640
NOTE_BIG_CY, NOTE_SMALL_CY, NOTE_SMALL = 900, 360, 0.55
COUNT_CY = 650
ROW_Y0, ROW_DY = 800, 120
TOTAL_PRE_CY, TOTAL_NUM_CY, TOTAL_UNIT_CY = 1050, 1205, 1385
END_CY = 1600  # エンドカードは単位と重ならないよう帯より少し下
INK = (34, 38, 52)
GRAY = (120, 126, 140)
RED = (214, 48, 58)
YELLOW = (255, 236, 140)
ENDCARD = {'受験生': 'コメント『計画表』で\n学習計画表を無料でお届けします',
           '保護者': 'コメント『ロードマップ』で\n合格ロードマップを無料でお届け'}
PATTERNS = {'A': '足す', 'B': 'スキマ', 'C': '減らす'}
TAMEGUCHI = ('わかる？', 'してみて', 'しないで', 'やめて', 'だよね', 'するね')


def check(p):
    e = []
    for k in ('key', 'datetime', 'account', 'pattern', 'hook', 'days', 'rows', 'total', 'pill', 'caption'):
        if k not in p:
            e.append(f'{k} がない')
    if e:
        return e
    if p['account'] not in Z.ACCENT:
        e.append('account は 保護者／受験生')
    if p['pattern'] not in PATTERNS:
        e.append('pattern は A／B／C')
    if len(p['hook']) != 3 or any(Z.zlen(h) > 9 for h in p['hook']):
        e.append('hook は3行・各9字まで')
    if not 2 <= len(p['rows']) <= 3:
        e.append('rows は2〜3行')
    for r in p['rows']:
        if Z.zlen(r['label']) > 6 or Z.zlen(r['value']) > 7:
            e.append(f'rows「{r["label"]}／{r["value"]}」が長い（6字／7字まで）')
    t = p['total']
    if not re.fullmatch(r'[0-9,.]+', t['num']) or len(t['num']) > 6:
        e.append('total.num は数字・カンマ・小数点で6字まで')
    if Z.zlen(t.get('pre', '')) > 8 or Z.zlen(t.get('unit', '')) > 4:
        e.append('total.pre 8字・unit 4字まで')
    if Z.zlen(p['pill']) > 14:
        e.append('pill は14字まで')
    screen = ''.join(p['hook']) + p['pill'] + ''.join(r['label'] + r['value'] for r in p['rows'])
    for w in TAMEGUCHI:
        if w in screen:
            e.append(f'画面の文字にタメ口「{w}」')
    if p['account'] == '保護者':
        if not any(f'『{w}』とコメント' in p['caption'] for w in ('ロードマップ', 'チェック')):
            e.append('保護者用キャプションに『ロードマップ』か『チェック』のコメント案内がない')
    elif '『計画表』とコメント' not in p['caption']:
        e.append('受験生用キャプションに『計画表』のコメント案内がない')
    for w in ('円', '半額', 'note.com', '無料個別相談', '無料相談'):
        if w in p['caption']:
            e.append(f'キャプションに「{w}」がある')
    if len(p['caption']) > 2200:
        e.append('キャプションが2200字を超えている')
    return e


def F(w, s):
    return Z.F(w, s)


def fit(s, w, size, minsize, maxw):
    for sz in range(size, minsize - 1, -2):
        f = F(w, sz)
        if line_width(s, f) <= maxw:
            return f
    return F(w, minsize)


def background(acc):
    im = Image.new('RGBA', (W, H), (251, 248, 238, 255))
    d = ImageDraw.Draw(im)
    for y in range(200, H, 64):
        d.line([(0, y), (W, y)], fill=(176, 200, 226, 255), width=2)
    d.line([(112, 0), (112, H)], fill=(236, 150, 150, 255), width=3)
    return im


def note_image(p):
    n = Image.new('RGBA', (NOTE_W + 60, NOTE_H + 60), (0, 0, 0, 0))
    sd = ImageDraw.Draw(n)
    sd.rectangle([40, 44, NOTE_W + 40, NOTE_H + 44], fill=(0, 0, 0, 70))
    n = n.filter(ImageFilter.GaussianBlur(10))
    d = ImageDraw.Draw(n)
    d.rectangle([24, 24, NOTE_W + 24, NOTE_H + 24], fill=YELLOW + (255,))
    d.rectangle([24, 24, NOTE_W + 24, 90], fill=(246, 222, 110, 255))
    cx = 24 + NOTE_W / 2
    lines = [('もしも', F('Bold', 64), GRAY, 140),
             (p['hook'][0], fit(p['hook'][0], 'Black', 78, 56, NOTE_W - 80), INK, 270),
             (p['hook'][1], fit(p['hook'][1], 'Black', 112, 70, NOTE_W - 80), RED, 420),
             (p['hook'][2], fit(p['hook'][2], 'Black', 78, 56, NOTE_W - 80), INK, 570)]
    for s, f, c, y in lines:
        d.text((cx, y), s, font=f, fill=c + (255,), anchor='mm')
    return n


def place_note(im, note, cy, scale, alpha=1.0):
    nn = note.rotate(2.5, resample=Image.BICUBIC, expand=True)
    if scale != 1.0:
        nn = nn.resize((max(1, int(nn.width * scale)), max(1, int(nn.height * scale))), Image.LANCZOS)
    im.alpha_composite(nn, (int(W / 2 - nn.width / 2), int(cy - nn.height / 2)))


def clock(d, cx, cy, r, t):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 255), outline=INK + (255,), width=8)
    a = t * 8
    d.line([(cx, cy), (cx + r * 0.75 * math.sin(a), cy - r * 0.75 * math.cos(a))], fill=RED + (255,), width=7)
    d.line([(cx, cy), (cx + r * 0.5 * math.sin(a / 12), cy - r * 0.5 * math.cos(a / 12))], fill=INK + (255,), width=9)


def flip_num(num, t, seed):
    """左の桁から止まるめくり数字"""
    digits = [i for i, c in enumerate(num) if c.isdigit()]
    out = list(num)
    rnd = random.Random(seed + int(t * FPS))
    for k, i in enumerate(digits):
        stop = 5.0 + 0.9 * (k + 1) / len(digits)
        if t < stop:
            out[i] = str(rnd.randint(0, 9))
    return ''.join(out)


def frame(p, bg, note, t):
    acc = Z.ACCENT[p['account']]
    im = bg.copy()
    # 付せん
    if t < 0.35:
        q = t / 0.35
        sc = 0.6 + 0.5 * Z.ease(q) - 0.1 * max(0, q - 0.7) / 0.3
        place_note(im, note, NOTE_BIG_CY, sc)
    elif t < 1.6:
        place_note(im, note, NOTE_BIG_CY, 1.0)
    else:
        q = Z.ease((t - 1.6) / 0.45)
        place_note(im, note, NOTE_BIG_CY + (NOTE_SMALL_CY - NOTE_BIG_CY) * q, 1.0 + (NOTE_SMALL - 1.0) * q)
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    # 日数カウンター
    if t >= 1.9:
        q = min(1.0, (t - 1.9) / 1.3)
        n = max(1, int(round(1 + (p['days']['n'] - 1) * Z.ease(q))))
        a = min(1.0, (t - 1.9) / 0.25)
        clock(d, 230, COUNT_CY, 70, t)
        fN = F('Black', 150)
        s = f'{n:,}'
        d.text((330, COUNT_CY), s, font=fN, fill=INK + (int(255 * a),), anchor='lm')
        d.text((330 + line_width(s, fN) + 16, COUNT_CY + 30), p['days'].get('label', '日目'), font=F('Black', 64),
               fill=GRAY + (int(255 * a),), anchor='lm')
    # 計算の行
    for i, r in enumerate(p['rows']):
        st = 3.4 + 0.35 * i
        if t < st:
            continue
        a = Z.ease((t - st) / 0.3)
        y = ROW_Y0 + ROW_DY * i
        last = i == len(p['rows']) - 1
        d.text((150 - 30 * (1 - a), y), r['label'], font=F('Bold', 62), fill=GRAY + (int(255 * a),), anchor='lm')
        d.text((W - 110 + 30 * (1 - a), y), r['value'], font=F('Black', 92),
               fill=(RED if last else INK) + (int(255 * a),), anchor='rm')
        if last:
            d.line([(150, y + 70), (W - 110, y + 70)], fill=INK + (int(200 * a),), width=5)
    # 合計
    tot = p['total']
    if t >= 5.0:
        a = Z.ease((t - 5.0) / 0.3)
        fp = F('Black', 84)
        pw = line_width(tot.get('pre', ''), fp)
        d.rectangle([W / 2 - pw / 2 - 10, TOTAL_PRE_CY + 22, W / 2 + pw / 2 + 10, TOTAL_PRE_CY + 46],
                    fill=(255, 214, 64, int(255 * a)))
        d.text((W / 2, TOTAL_PRE_CY), tot.get('pre', ''), font=fp, fill=INK + (int(255 * a),), anchor='mm')
        s = flip_num(tot['num'], t, sum(map(ord, p['key'])))
        fn = fit(tot['num'], 'Black', 230, 120, W - 160)
        d.text((W / 2, TOTAL_NUM_CY), s, font=fn, fill=RED + (int(255 * a),), anchor='mm',
               stroke_width=4, stroke_fill=(255, 255, 255, int(255 * a)))
        d.text((W / 2, TOTAL_UNIT_CY), tot.get('unit', ''), font=F('Black', 120), fill=INK + (int(255 * a),), anchor='mm')
    # 帯（pill）
    if t < END:
        fpill = F('Bold', 56)
        w = line_width(p['pill'], fpill) + 90
        d.rounded_rectangle([W / 2 - w / 2, PILL_CY - 60, W / 2 + w / 2, PILL_CY + 60], 60, fill=(255, 255, 255, 245),
                            outline=acc + (255,), width=6)
        d.text((W / 2, PILL_CY), p['pill'], font=fpill, fill=INK + (255,), anchor='mm')
    else:
        Z.SUB_CY = END_CY
        Z.draw_sub(L, d, p.get('endcard') or ENDCARD[p['account']], Z.ease((t - END) / 0.4))
    im.alpha_composite(L)
    od = ImageDraw.Draw(im)
    od.rectangle([0, 0, W, 170], fill=(20, 26, 44, 255))
    od.rectangle([0, 0, W * t / TOTAL, 9], fill=Z.rgba(acc, 1))
    Z.draw_brand(im)
    return im.convert('RGB')


def render(p, repo, bgm_dir, idx=0, frames_dir=None):
    bg = background(Z.ACCENT[p['account']])
    note = note_image(p)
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
        pr.stdin.write(frame(p, bg, note, i / FPS).tobytes())
    pr.stdin.close()
    if pr.wait():
        raise SystemExit('ffmpeg 失敗: ' + p['key'])
    if frames_dir:
        os.makedirs(frames_dir, exist_ok=True)
        for tt in (0.2, 0.6, 1.5, 2.2, 3.3, 4.2, 4.9, 5.4, 6.4, 7.7):
            frame(p, bg, note, tt).save(os.path.join(frames_dir, f'{p["key"]}_{tt:04.1f}.png'))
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
        title = p.get('title') or '\n'.join(p['hook'])
        item = {'key': p['key'], 'datetime': p['datetime'], 'account': p['account'], 'title': title, 'caption': p['caption']}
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
