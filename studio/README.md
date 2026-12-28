# Agentic Music Studio

「息のゆくえ」(Where the Breath Goes) を譜面からレンダリングする環境です。
作曲・プロデュースは Claude Opus 5.6、主旋律とハモリは **VOICEVOX:四国めたん**。
`claude-music` からこの曲と制作ツールを移植し、楽器の発音に
[SpessaSynth Core](https://github.com/spessasus/spessasynth_core) 4.4.16 の GS モードと
[GeneralUser GS](https://www.schristiancollins.com/generaluser) 2.0.3 を使っています。

## レンダリング

このページのコマンドはすべてリポジトリ直下の `studio/` で実行します。
初回は[セットアップ](#セットアップ)で依存関係と音源を用意してください。

```sh
.venv/bin/python -m studio.build songs/where_breath_goes
```

| 出力 | 内容 |
| --- | --- |
| `dist/where-the-breath-goes.{wav,mp3}` | 主旋律、上下のハモリ、伴奏 |
| `dist/where-the-breath-goes-offvocal.{wav,mp3}` | 伴奏のみ |
| `dist/where-the-breath-goes.mid` | DAW 用。テンポ、歌詞、バンク、プログラムを含むマルチポート MIDI |
| `build/where-the-breath-goes/overview.png` | 波形、ラウドネス、スペクトログラム。同じフォルダに各区間のピアノロールと `marks.json` も出力 |

WAV は 48 kHz / 24 bit ステレオ、MP3 は 320 kbps です。MIDI には歌声やミックス処理は含まれません。
歌入り MP3 のコメントには VOICEVOX のクレジットを入れています。

[Unity での MP4 書き出し](../unity/README.md#mp4-の書き出し)には、上で生成した
歌入りの `dist/where-the-breath-goes.wav` をそのまま使います。
Unity での再生にも変更を反映する場合は、[プレビュー用 MP3 を更新](../unity/README.md#プレビュー用-mp3-の更新)してください。

## GS 音色の選び方

`songs/where_breath_goes/track.py` の `s.part` に、0 始まりの `(バンク, プログラム)` を指定します。
例えば `(0, 80)` は Square Lead、同じプログラムの `(8, 80)` は Sine Wave です。

```python
guitar = s.part("guitar", (8, 27))                  # Chorused Clean Gt.
wind = s.part("wind", (11, 122))                    # Howling Winds
snare = s.part("snare", (128, 8), drum=True)        # Room
```

メロディー楽器は CC0 でバンクを選択してからプログラムチェンジを送ります。
128 は SoundFont のドラムバンクを表す値です。ドラムは MIDI チャンネル 10 のプログラムチェンジでキットを選びます。

`studio/spessa.mjs` は各ステムの先頭で GS リセットを行い、実際に選択されたプリセットを照合します。
未収録のバンクで別の音色が選ばれた場合はエラーになります。内蔵エフェクトは無効にし、残響やコーラスは
`studio/mix.py` で処理します。逆再生シンバルはこの音源でピークが 2 ms 早くなるため、ミックス時に補正しています。

```sh
# 全プリセットの一覧。末尾に guitar などを付けると名前で絞り込めます。
.venv/bin/python -m studio.sf2 soundfonts/GeneralUser-GS.sf2
# 使用する旋律楽器の音程とアタックを測定
.venv/bin/python -m studio.audition songs/where_breath_goes
# 譜面の検査とピアノロールの生成
.venv/bin/python -m studio.build songs/where_breath_goes --check
# 実際の音源を使ったテスト
.venv/bin/python -m unittest discover -s tests -v
```

## 曲の編集

[songs/where_breath_goes/](songs/where_breath_goes/) に曲の設定をまとめています。

- `material.py` に旋律、かな歌詞、コード進行があります。
- `track.py` に編曲、テンポ、各パートの音色とミックスがあります。`rides` の各行は区間名、主旋律のゲイン、声の柔らかさ、下ハモと上ハモのゲインです。
- `chorus_mix.py` はサビ1・サビ2・大サビで、パートごとのラウドネス調整後に適用します。`RIDES` の各行は全体のゲイン、中央の低中域 (225〜570 Hz)、中央の中高域 (800〜4400 Hz) の順で、単位は dB です。帯域別の調整は主旋律の発音に合わせてかかり、フレーズの隙間で戻ります。歌入りとオフボーカルは同じ伴奏を使います。
- `vocal.py` で子音、ピッチ、ビブラートを調整し、ノーマル、ヒソヒソ、セクシーを使い分けます。調声ロジックを変えたら `TAKE` も更新してください。
- `song.py` にタイトル、クレジット、目標ラウドネス、書き出し設定があります。

サビへのつなぎは `chorus_mix.py` の `ENTRIES` で調整します。各行の値はサビの処理の強さ、
直前の言葉のゲイン、歌い出しのゲイン、歌い出しの高域のゲインです（後ろの 3 つは dB）。
声と残響のバランスは 2 小節前から変化し、歌い出しの補正は「綺麗だ 世界は」の 2 小節で消えます。
大サビの直前には「私も 世界に なる」に合わせた 3 小節の音量カーブもあります。

サビのスネアは `snare` (Room) と `brush` (Brush) の 2 パートです。Room のキー 38 だけを GS の NRPN で
1.5 半音下げています。元の高さに戻すには `snare` の `cc` で CC6 の値を 61 から 64 にします。
`groove()` で 3 拍目の強さとブラシの奏法を指定します。ブラシのキー 38 は軽いタップ、39 は主打、40 はスイープです。
オルゴールのフレーズには `vibes` (11:11、トレモロなしのビブラフォン) を使っています。

キックの 2 パートはどちらもリバーブを切っています。`short_kick()` は重ねた大太鼓の余韻を 320 ms で切り、
`soften_hats()` はクローズドハイハットの最初の 22 ms を弱めます。第 1・第 2 バイオリンには Slow Strings を使い、
`soften_high_bows()` で音域が上がるほど高域を抑えています。

`build/stems/` にパート別 MIDI と 32 bit float WAV、`build/voice/` に VOICEVOX のフレーズをキャッシュします。
楽器は MIDI、サウンドフォント、レンダラー、依存関係のロックファイル、サンプルレートに応じて再生成します。
歌声の推論結果は毎回わずかに変わるため、同じテイクを残したい場合は `build/voice/` を保管してください。

## セットアップ

Apple Silicon の macOS 用です。動作確認には Node.js 26、npm、uv、Python 3.15、FFmpeg (libmp3lame 付き) を使用しました。
依存関係は `package-lock.json` と `uv.lock` に固定しています。

```sh
npm ci --ignore-scripts
uv sync --locked
```

音源データは Git 管理外です。既存の制作環境から `soundfonts/GeneralUser-GS.sf2` と
`voicevox/` を同じ相対パスにコピーするか、以下の手順で用意します。実行時に元プロジェクトは参照しません。

1. [GeneralUser GS](https://www.schristiancollins.com/generaluser) 2.0.3 を入手し、`soundfonts/GeneralUser-GS.sf2` に配置します。[ライセンス](soundfonts/GeneralUser-GS-LICENSE.txt)も参照してください。
2. [VOICEVOX CORE 0.17.2](https://github.com/VOICEVOX/voicevox_core/releases/tag/0.17.2) の `download-osx-arm64` を使い、利用規約を確認して以下を実行します。

```sh
./download-osx-arm64 --only models onnxruntime dict --models-version 0.17.1 --models-pattern s0.vvm -o voicevox
```

歌唱指導用スタイル 6000 を含む VVM 0.17.1 の `voicevox/models/vvms/s0.vvm` を使います。
この曲のビルドでは VOICEVOX が見つからなければ停止します。
