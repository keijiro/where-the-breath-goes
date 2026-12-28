# 息のゆくえ — リリックビデオ

[デザイン画](Docs/concept.png) を参照して Codex で生成した
[15 枚の原画](Assets/Plates) を、歌声（VOICEVOX:四国めたん）に合わせて切り替えます。
各カットの[生成プロンプト](Docs/Prompts.md)も収録しています。

## 再生と書き出し

Unity 6000.7.1f1 で `unity/` をプロジェクトとして開き、
[Assets/Main.unity](Assets/Main.unity) を読み込みます。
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

## 音源の更新

再生と書き出しには同梱の [歌入り MP3](Assets/Film/where-the-breath-goes.mp3) を使います。
[Studio](../studio/README.md) で曲を再生成したら、`unity/` で次のコマンドを実行し、
上書きを承認します。音声は歌入り WAV から 256 kbps（CBR）でエンコードし、
タイトルや歌唱クレジットは Studio の MP3 から引き継ぎます。

```sh
song=../studio/dist/where-the-breath-goes
ffmpeg -i "$song.wav" -i "$song.mp3" -map 0:a -map_metadata 1 \
  -c:a libmp3lame -b:a 256k -id3v2_version 3 Assets/Film/where-the-breath-goes.mp3
```

## 歌詞と画の編集

[Lyrics.txt](Assets/Film/Lyrics.txt) の歌詞は [material.py](../studio/songs/where_breath_goes/material.py)
の表記に合わせています。1 行が 1 画面で、語の前の数値は表示時刻（秒）、`/` は改行です。
表示時刻は主旋律の MIDI 歌詞イベントの時刻に、音源の冒頭から第 1 小節までの
0.600 秒を加えた値です。

[Storyboard.cs](Assets/Film/Storyboard.cs) で絵の切り替え、カメラの寄り引き、
文字の位置と組み方向を調整できます。画像名は拡張子を除いたファイル名に対応します。

歌詞に新しい文字を追加したときは、macOS で `unity/` から
`swift Tools/Typeset.swift` を実行します。ヒラギノ明朝と Baskerville を使って
`Lettering.png` と `Alphabet.txt` を更新したら、シーンを開き直します。
