# 定石アフレコ（MW_afureko v2・約30秒）

2026-12-12 から毎日の本番枠（受験生 21:48／保護者 20:36）。仕様の正本は Project「現役医大生塾SNS総括」の claude/ig-reels_pending/afureko_mw/MW_afureko_v2.md と Notion 型カタログの先頭。毎晩の投稿作成タスクは Projects を読めないので、ここに同じファイルを置く（2026-12-11）。

## 毎晩の作り方（動画の作り直しはしない）
1. 台本 post.json を作る。見本は post_S.json（受験生）・post_P.json（保護者）。8カット・1カット1文。各カットに sub（字幕・漢字のまま）と yomi（声用。数字・記号・分数・英字・読みが2通りある語だけひらがな）を書く。尺は30秒前後をめざす（見本は35.6秒・32.5秒なのでセリフを短く）。
2. `python3 types/afureko_mw/tts_mw.py post.json tts/ --check` で読みに数字・記号が残っていないか確かめる（クラウドで可）。
3. 声を作る：edge-tts はクラウドからつながらない。Mac の device_bash で `pip install edge-tts` 済みの環境で `python3 tts_mw.py post.json tts/` を実行し、tts/ を device_stage_files で取り込む。
4. 教科書ページの背景（bg.type=page）：『数学解法大全』は部外秘なので、このリポジトリ（動画を公開している）に PDF やページ画像を置かない。Mac で `pdftoppm -r 150 -f N -l N -png 数学解法大全.pdf pgN` を作って取り込み、post.json の img にそのパスを書く。PDF に届かない日は、本題のカットの bg を broll にする。
5. 声が確定してから1回だけ書き出す：`python3 types/afureko_mw/afreel_mw.py post.json videos/（key）.mp4 --broll assets/broll --tts tts/ --bgm-style study`（保護者は calm）。
6. 静止画数枚で文字のはみ出しだけ確かめ、queue/（投稿日）.json に追記する。
7. Mac につながらない日だけ、その枠に採用中の型の次の1本を入れ、報告の1行目に「定石アフレコ未作成（Mac未接続）」と書く。

## 注意（2026-12-11 初回の本番で分かったこと）
- 顔出しなし：assets/broll の IMG_9555 は口元、IMG_9533 はあごが写る。bg に crop_top（IMG_9555＝220、IMG_9533＝100）を必ず入れる。ほかの素材も静止画で顔が写っていないか確かめる。
- 声のファイルは Mac の device_bash で作り、tar.gz を base64 にして分けて出力し、クラウドで戻す（Mac 側に書き込めるフォルダがない場合）。
- 中身を変えて差し替えるときは、新しいキー（_v2）で queue に足し、元の行はシートで「見送り」にする。
