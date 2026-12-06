#!/usr/bin/env python3
"""物語リール（実話の時系列カード・8秒）。仕様は Notion「仕様書｜物語リール（実話の時系列カード・8秒）」。
  python3 types/story/render_story.py posts.json REPO_DIR [--bgm-dir BGM_DIR] [--frames-dir DIR]
posts の各要素: key, datetime, account(保護者/受験生), pattern(A/B/C), grade,
  title([2行] 各11字), tag(4字), steps([3つ] {when(6字), head(12字), sub(18字)}),
  lesson([2〜3行] 各12字), hl(lesson の中の語), caption
（2026-12-06夜、分析タスク版が Project にありこの環境から読めないため、毎晩の投稿作成タスクが仕様書3・5・6・8章から作成。
  render() と __main__ は moshimo と同じ）
"""
import json, os, subprocess, sys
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
LESSON_T = 6.0
STEP_T = (1.5, 3.0, 4.5)
CARD_CY = (670, 930, 1190)
CARD_X0, CARD_X1, CARD_H = 230, 1010, 244
LINE_X = 150
TITLE_BIG_CY, TITLE_SMALL_CY, TITLE_SMALL = 820, 330, 0.75
LESSON_CY = 1000
END_CY = 1600
TYPE = '物語リール'
INK = (34, 38, 52)
NAVY = (24, 34, 66)
GRAY = (150, 154, 166)
HL = (255, 214, 64)
ENDCARD = {'受験生': 'コメント『計画表』で\n学習計画表を無料でお届けします',
           '保護者': 'コメント『ロードマップ』で\n合格ロードマップを無料でお届け'}
PATTERNS = {'A': '告白', 'B': '結論から', 'C': '問い'}
TAMEGUCHI = ('わかる？', 'してみて', 'しないで', 'やめて', 'だよね', 'するね', 'じゃん')
FRAME_TIMES = (0.2, 1.0, 1.4, 1.9, 3.4, 4.9, 5.8, 6.4, 7.2, 7.9)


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
    for k in ('key', 'datetime', 'account', 'pattern', 'title', 'steps', 'lesson', 'hl', 'caption'):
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
    if Z.zlen(p.get('tag', '実話')) > 4:
        e.append('tag は4字まで')
    if len(p['steps']) != 3:
        e.append('steps はちょうど3つ')
    for s in p['steps']:
        if Z.zlen(s['when']) > 6 or Z.zlen(s['head']) > 12 or Z.zlen(s['sub']) > 18:
            e.append(f'step「{s["when"]}／{s["head"]}／{s["sub"]}」が長い（6／12／18字まで）')
    if not 2 <= len(p['lesson']) <= 3 or any(Z.zlen(s) > 12 for s in p['lesson']):
        e.append('lesson は2〜3行・各12字まで')
    if p['hl'] not in ''.join(p['lesson']) or not any(p['hl'] in s for s in p['lesson']):
        e.append('hl は lesson の1行の中の語')
    screen = ''.join(p['title']) + ''.join(s['when'] + s['head'] + s['sub'] for s in p['steps']) + ''.join(p['lesson'])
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
    return im


def title_image(p, acc):
    L = Image.new('RGBA', (W, 460), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    tag = p.get('tag', '実話')
    ft = F('Black', 52)
    tw = line_width(tag, ft) + 70
    d.rounded_rectangle([W / 2 - tw / 2, 10, W / 2 + tw / 2, 96], 43, fill=acc + (255,))
    d.text((W / 2, 53), tag, font=ft, fill=NAVY + (255,), anchor='mm')
    f = min((fit(s, 'Black', 104, 70, W - 100) for s in p['title']), key=lambda f: f.size)
    for i, s in enumerate(p['title']):
        d.text((W / 2, 200 + 138 * i), s, font=f, fill=INK + (255,), anchor='mm',
               stroke_width=6, stroke_fill=(255, 255, 255, 255))
    return L


def place(im, layer, cy, scale, alpha=1.0):
    l = layer
    if scale != 1.0:
        l = l.resize((int(l.width * scale), int(l.height * scale)), Image.LANCZOS)
    if alpha < 1.0:
        a = l.split()[3].point(lambda v: int(v * alpha))
        l = l.copy(); l.putalpha(a)
    im.alpha_composite(l, (int(W / 2 - l.width / 2), int(cy - l.height / 2)))


def draw_card(d, s, cy, cur, acc, a, dy):
    y0, y1 = cy - CARD_H / 2 + dy, cy + CARD_H / 2 + dy
    A = int(255 * a)
    fill = (255, 255, 255, A) if cur else (236, 236, 240, A)
    d.rounded_rectangle([CARD_X0, y0, CARD_X1, y1], 28, fill=fill,
                        outline=(acc if cur else (214, 214, 220)) + (A,), width=7 if cur else 3)
    fc = F('Black', 40)
    cw = line_width(s['when'], fc) + 44
    d.rounded_rectangle([CARD_X0 + 30, y0 + 22, CARD_X0 + 30 + cw, y0 + 80], 16, fill=NAVY + (A,))
    d.text((CARD_X0 + 30 + cw / 2, y0 + 51), s['when'], font=fc, fill=(255, 255, 255, A), anchor='mm')
    maxw = CARD_X1 - CARD_X0 - 60
    d.text((CARD_X0 + 30, y0 + 128), s["head"], font=fit(s['head'], 'Black', 70, 50, maxw),
           fill=(INK if cur else GRAY) + (A,), anchor='lm')
    d.text((CARD_X0 + 30, y0 + 196), s["sub"], font=fit(s['sub'], 'Bold', 42, 32, maxw),
           fill=((90, 96, 110) if cur else GRAY) + (A,), anchor='lm')


def draw_lesson(L, d, p, a):
    A = int(255 * a)
    lines = p['lesson']
    f = min((fit(s, 'Black', 92, 60, 880) for s in lines), key=lambda f: f.size)
    lh = int(f.size * 1.35)
    h = lh * len(lines) + 190
    y0 = LESSON_CY - h / 2
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([70, y0 + 14, W - 50, y0 + h + 14], 36, fill=(0, 0, 0, int(90 * a)))
    L.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    d.rounded_rectangle([60, y0, W - 60, y0 + h], 36, fill=NAVY + (A,))
    d.text((W / 2, y0 + 70), '気づいたこと', font=F('Bold', 44), fill=(190, 200, 225, A), anchor='mm')
    for i, s in enumerate(lines):
        cy = y0 + 150 + lh * i + lh / 2 - 10
        x = W / 2 - line_width(s, f) / 2
        parts = s.split(p['hl'], 1) if p['hl'] in s else [s]
        segs = [(parts[0], (255, 255, 255))]
        if len(parts) == 2:
            segs += [(p['hl'], HL), (parts[1], (255, 255, 255))]
        for txt, c in segs:
            if txt:
                d.text((x, cy), txt, font=f, fill=c + (A,), anchor='lm')
                x += line_width(txt, f)


def frame(p, bg, tl, t):
    acc = Z.ACCENT[p['account']]
    im = bg.copy()
    # タイトル
    if t < 0.3:
        place(im, tl, TITLE_BIG_CY, 0.85 + 0.15 * Z.ease(t / 0.3), min(1.0, t / 0.2 + 0.2))
    elif t < 1.2:
        place(im, tl, TITLE_BIG_CY, 1.0)
    else:
        q = Z.ease(min(1.0, (t - 1.2) / 0.35))
        place(im, tl, TITLE_BIG_CY + (TITLE_SMALL_CY - TITLE_BIG_CY) * q, 1.0 + (TITLE_SMALL - 1.0) * q)
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    # 時間の線とカード
    shown = [i for i, st in enumerate(STEP_T) if t >= st]
    if shown:
        last = shown[-1]
        q = Z.ease(min(1.0, (t - STEP_T[last]) / 0.4))
        prev_y = CARD_CY[last - 1] if last else CARD_CY[0] - 110
        y_end = prev_y + (CARD_CY[last] - prev_y) * q
        d.line([(LINE_X, CARD_CY[0] - 110), (LINE_X, y_end)], fill=acc + (255,), width=10)
        for i in shown:
            a = Z.ease(min(1.0, (t - STEP_T[i]) / 0.35))
            r = 26
            d.ellipse([LINE_X - r, CARD_CY[i] - r, LINE_X + r, CARD_CY[i] + r], fill=(255, 255, 255, int(255 * a)),
                      outline=acc + (int(255 * a),), width=9)
            if i == last:
                d.ellipse([LINE_X - 11, CARD_CY[i] - 11, LINE_X + 11, CARD_CY[i] + 11], fill=acc + (int(255 * a),))
            draw_card(d, p['steps'][i], CARD_CY[i], i == last, acc, a, 90 * (1 - a))
    # 教訓
    if t >= LESSON_T:
        draw_lesson(L, d, p, Z.ease(min(1.0, (t - LESSON_T) / 0.35)))
    if t >= END:
        Z.SUB_CY = END_CY
        Z.draw_sub(L, d, p.get('endcard') or ENDCARD[p['account']], Z.ease(min(1.0, (t - END) / 0.4)))
    im.alpha_composite(L)
    od = ImageDraw.Draw(im)
    od.rectangle([0, 0, W, 170], fill=(20, 26, 44, 255))
    od.rectangle([0, 0, W * t / TOTAL, 9], fill=Z.rgba(acc, 1))
    Z.draw_brand(im)
    return im.convert('RGB')


def render(p, repo, bgm_dir, idx=0, frames_dir=None):
    bg = background()
    tl = title_image(p, Z.ACCENT[p['account']])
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
