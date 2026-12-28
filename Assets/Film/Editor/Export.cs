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

    [MenuItem("Film/Export MP4")]
    static async void ExportMovie()
    {
        var movie = Object.FindAnyObjectByType<Film>();
        Directory.CreateDirectory("Recordings");
        var filename = EditorUtility.SaveFilePanel("Export MP4", "Recordings", movie.Master.name, "mp4");
        if (string.IsNullOrEmpty(filename)) return;
        await Render(movie, filename);
    }

    [MenuItem("Film/Export MP4", true)]
    static bool CanExport()
      => !EditorApplication.isPlayingOrWillChangePlaymode && Object.FindAnyObjectByType<Film>() != null;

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
        var clip = film.Master;
        var count = (int)Math.Ceiling((double)film.SampleCount * FrameRate / clip.frequency);
        var source = Path.GetFullPath(AssetDatabase.GetAssetPath(clip));
        var output = Path.Combine(Path.GetDirectoryName(filename), $"{Guid.NewGuid()}.mp4");
        using var encoder = StartEncoder(source, output);
        var errors = encoder.StandardError.ReadToEndAsync();
        var pixels = new Texture2D(1920, 1080, TextureFormat.RGBA32, false);
        var buffer = new byte[1920 * 1080 * 4];

        // Feed FFmpeg the source clip and render on the exact frame grid so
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
