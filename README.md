# 息のゆくえ — Where the Breath Goes

夕暮れの湖畔から、雪の森、月明かりの差す氷の下、白鳥が渡る朝の空へ。
凍った湖の一夜を 15 枚の水彩画でつないだリリックビデオです。

歌唱は **VOICEVOX:四国めたん**、作曲・プロデュースは Claude Opus 5.6、
原画の生成は Codex です。

- [unity/](unity/README.md) — Unity 6000.7.1f1 で映像を再生・編集し、MP4 に書き出せます。
- [studio/](studio/README.md) — Python で記述した譜面から歌声と伴奏を合成し、WAV・MP3・MIDI を書き出せます。

クローン後すぐに、Unity に同梱の [歌入り MP3](unity/Assets/Film/where-the-breath-goes.mp3)
で再生・編集できます。プレビューに Studio のセットアップは不要です。

最終動画を書き出すには、先に [Studio で楽曲をレンダリング](studio/README.md#レンダリング)し、
歌入りの `studio/dist/where-the-breath-goes.wav` を生成します。その後、Unity で
[Film → Export MP4](unity/README.md#mp4-の書き出し) を選びます。
