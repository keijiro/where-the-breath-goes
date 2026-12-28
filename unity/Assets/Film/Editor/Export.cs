using System;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

namespace Breath.Editor {

public static class Export
{
    const int FrameRate = 30;
    const string SongName = "where-the-breath-goes";

    static string MasterPath
      => Path.GetFullPath(Path.Combine(Application.dataPath, "../../studio/dist", SongName + ".wav"));

    [MenuItem("Film/Export MP4")]
    static async void ExportMovie()
    {
        if (!File.Exists(MasterPath))
        {
            EditorUtility.DisplayDialog("Export MP4",
                $"The master WAV was not found at {MasterPath}\n\n" +
                "Follow studio/README.md to set up Studio, then run this command in studio/\n\n" +
                ".venv/bin/python -m studio.build songs/where_breath_goes", "OK");
            return;
        }

        var movie = Object.FindAnyObjectByType<Film>();
        Directory.CreateDirectory("Recordings");
        var filename = EditorUtility.SaveFilePanel("Export MP4", "Recordings", SongName, "mp4");
        if (string.IsNullOrEmpty(filename)) return;
        await Render(movie, filename);
    }

    [MenuItem("Film/Export MP4", true)]
    static bool CanExport()
      => !EditorApplication.isPlayingOrWillChangePlaymode && Object.FindAnyObjectByType<Film>() != null;

    // Studio writes interleaved PCM. Count complete sample frames in the data
    // chunk so metadata and the preview MP3's padding never affect the cut.
    static int CountFrames(string source)
    {
        using var file = File.OpenRead(source);
        using var reader = new BinaryReader(file, System.Text.Encoding.ASCII);
        string ReadTag() => new string(reader.ReadChars(4));

        if (ReadTag() != "RIFF") throw new InvalidDataException(source);
        reader.ReadUInt32(); // RIFF size
        if (ReadTag() != "WAVE") throw new InvalidDataException(source);

        uint rate = 0;
        ushort blockSize = 0;
        while (file.Position + 8 <= file.Length)
        {
            var tag = ReadTag();
            var size = reader.ReadUInt32();
            var end = file.Position + size;
            if (end > file.Length) break;
            if (tag == "fmt ")
            {
                if (size < 16 || reader.ReadUInt16() != 1) break;
                reader.ReadUInt16(); // Channels
                rate = reader.ReadUInt32();
                reader.ReadUInt32(); // Bytes per second
                blockSize = reader.ReadUInt16();
            }
            else if (tag == "data")
            {
                if (rate == 0 || blockSize == 0 || size == 0 || size % blockSize != 0) break;
                var samples = size / blockSize;
                return (int)Math.Ceiling((double)samples * FrameRate / rate);
            }
            file.Position = end + (size & 1); // RIFF chunks start on even offsets.
        }
        throw new InvalidDataException($"Invalid PCM master WAV: {source}");
    }

    static Process StartEncoder(string source, string destination)
    {
        // The Editor launched from Hub may not inherit the Homebrew PATH.
        var ffmpeg = File.Exists("/opt/homebrew/bin/ffmpeg") ? "/opt/homebrew/bin/ffmpeg" : "ffmpeg";
        var args = $"-nostdin -loglevel error -f rawvideo -pixel_format rgba " +
                   $"-video_size 1920x1080 -framerate {FrameRate} -i pipe:0 -i \"{source}\" " +
                   "-vf vflip,scale=out_color_matrix=bt709,format=yuv420p " +
                   "-colorspace bt709 -color_primaries bt709 -color_trc bt709 " +
                   "-c:v libx264 -preset fast -crf 16 -c:a aac -b:a 320k " +
                   "-metadata title=\"息のゆくえ\" -metadata artist=\"Claude Opus 5.6\" " +
                   $"-metadata comment=\"Vocal: VOICEVOX:四国めたん\" -movflags +faststart \"{destination}\"";
        return Process.Start(new ProcessStartInfo(ffmpeg, args)
        {
            UseShellExecute = false,
            RedirectStandardInput = true,
            RedirectStandardError = true,
            CreateNoWindow = true
        });
    }

    public static async Task Render(Film film, string filename)
    {
        var source = MasterPath;
        var count = CountFrames(source);
        var output = Path.Combine(Path.GetDirectoryName(filename), $"{Guid.NewGuid()}.mp4");
        using var encoder = StartEncoder(source, output);
        var errors = encoder.StandardError.ReadToEndAsync();
        var pixels = new Texture2D(1920, 1080, TextureFormat.RGBA32, false);
        var buffer = new byte[1920 * 1080 * 4];

        // Feed FFmpeg the master WAV and render on the exact frame grid so
        // neither Editor scheduling nor the encoder's speed can move a cue.
        EditorApplication.LockReloadAssemblies();
        try
        {
            using (var pipe = encoder.StandardInput.BaseStream)
            {
                for (var i = 0; i < count; i++)
                {
                    if (i % 30 == 0)
                    {
                        if (EditorUtility.DisplayCancelableProgressBar("息のゆくえ", $"Frame {i + 1} / {count}",
                                                                       (float)i / count)) return;
                        await Task.Yield();
                    }
                    film.Render((float)i / FrameRate);
                    var previous = RenderTexture.active;
                    RenderTexture.active = film.Frame;
                    pixels.ReadPixels(new Rect(0, 0, 1920, 1080), 0, 0, false);
                    RenderTexture.active = previous;
                    pixels.GetRawTextureData<byte>().CopyTo(buffer);
                    pipe.Write(buffer, 0, buffer.Length);
                }
            }
            encoder.WaitForExit();
            if (encoder.ExitCode != 0) throw new IOException(await errors);
            if (File.Exists(filename)) File.Replace(output, filename, null);
            else File.Move(output, filename);
        }
        finally
        {
            if (!encoder.HasExited) encoder.Kill();
            if (File.Exists(output)) File.Delete(output);
            Object.DestroyImmediate(pixels);
            EditorUtility.ClearProgressBar();
            EditorApplication.UnlockReloadAssemblies();
            EditorApplication.QueuePlayerLoopUpdate();
        }
    }
}

} // namespace Breath.Editor
