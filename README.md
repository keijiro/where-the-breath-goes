# 息のゆくえ — Where the Breath Goes

四国めたんと、凍った湖のほとりにある白鳥の回転木馬。薄暮から夜明けまでを
15 枚の水彩画でつないだリリックビデオです。

- 歌唱　VOICEVOX:四国めたん
- 作曲・プロデュース　Claude Opus 5.6
- 原画　[デザイン画](Docs/concept.png) を参照して Codex で生成した [15 枚](Assets/Plates) と [生成プロンプト](Docs/Prompts.md)

## 再生と書き出し

Unity 6000.7.1f1 で [Assets/Main.unity](Assets/Main.unity) を開きます。
編集時は Hierarchy の **Music Video** を選び、Film の **Preview** を動かすと
Game ビューで任意の秒数を確認できます。Play で曲の冒頭から再生します。

| キー | 操作 |
| --- | --- |
| Space | 一時停止・再開、曲の終了後は先頭から再生 |
| ← / → | 5 秒戻る・進む |
| Home | 先頭へ移動 |

編集モードで **Film → Export MP4** を選ぶと、映像を 1920 × 1080、30 fps で
書き出します。保存先の初期値は `Recordings` です。書き出しには libx264 と AAC が
使える FFmpeg が必要です。再生には Unity プロジェクト内のファイルだけを使います。

## 曲と画の編集

再生と書き出しには [歌入り MP3](Assets/Film/where-the-breath-goes.mp3) を使います。
`../agentic-music-studio/dist/where-the-breath-goes.wav` の歌入りマスターから
256 kbps（CBR）、48 kHz ステレオでエンコードしています。

[歌詞](Assets/Film/Lyrics.txt) は同曲の `material.py` の表記を使い、主旋律の MIDI
歌詞イベントに、音源の冒頭から第 1 小節までの 0.600 秒を加えて配置しています。
1 行が 1 画面で、語の前の数値は秒、`/` は改行です。

[Storyboard.cs](Assets/Film/Storyboard.cs) で絵の切り替え、カメラの寄り引き、
文字の位置と組み方向を調整できます。画像名は拡張子を除いたファイル名に対応します。

歌詞に新しい文字を追加したときは、macOS でプロジェクト直下から
`swift Tools/Typeset.swift` を実行します。ヒラギノ明朝と Baskerville を使って
`Lettering.png` と `Alphabet.txt` を更新したら、シーンを開き直します。
