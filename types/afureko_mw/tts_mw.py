#!/usr/bin/env python3
"""定石アフレコの声を作る（MacのCowork作業環境で実行。クラウドからは edge-tts に接続できない）
  python3 tts_mw.py post.json OUTDIR [--check]
各カットの "yomi"（声用の読み）を読み上げる。yomi がなければ止まる（字幕をそのまま読ませない）。
--check：声を作らず、読みに残った数字・記号・英字を一覧にする（読み間違いの確認用）"""
import json, os, re, subprocess, sys
post = json.load(open(sys.argv[1], encoding='utf-8')); out = sys.argv[2]
check = '--check' in sys.argv
os.makedirs(out, exist_ok=True)
bad = []
for i, c in enumerate(post['cuts']):
    y = c.get('yomi')
    if not y:
        raise SystemExit(f'カット{i+1}: yomi がない')
    left = re.findall(r'[0-9A-Za-z/\-+×÷=<>%]+', y)
    if left:
        bad.append(f'カット{i+1}: 読みに残っている → {left}')
    if not check:
        subprocess.run([sys.executable, '-m', 'edge_tts', '--voice', 'ja-JP-KeitaNeural', '--rate=+35%',
                        '--text', y, '--write-media', os.path.join(out, c['audio'])], check=True)
print('\n'.join(bad) if bad else '読みの確認OK（数字・記号・英字なし）')
