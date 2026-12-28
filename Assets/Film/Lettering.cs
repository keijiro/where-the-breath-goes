using System;
using System.Globalization;
using System.Linq;
using UnityEngine;
using static Breath.Storyboard;

namespace Breath {

sealed class Lettering
{
    readonly struct Word
    {
        public readonly float Onset;
        public readonly string Text;

        public Word(string seconds, string text)
        {
            Onset = float.Parse(seconds, CultureInfo.InvariantCulture);
            Text = text;
        }
    }

    sealed class Page
    {
        public readonly Word[][] Lines;
        public readonly float Start;
        public float End;

        public Page(string text)
        {
            Start = float.Parse(text.Split(' ')[0], CultureInfo.InvariantCulture);
            Lines = text.Contains(' ') ? text.Split('/').Select(Parse).ToArray() : null;
        }

        static Word[] Parse(string line)
        {
            var fields = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            return Enumerable.Range(0, fields.Length / 2)
                             .Select(i => new Word(fields[2*i], fields[2*i+1])).ToArray();
        }
    }

    readonly string _alphabet;
    readonly Page[] _pages;

    static readonly Color Ink = new Color32(60, 50, 92, 255);
    static readonly Color Pearl = new Color32(255, 249, 236, 255);
    static readonly Color Rose = new Color32(162, 73, 96, 255);
    static readonly Color Gold = new Color32(255, 206, 137, 255);

    public Lettering(string alphabet, string lyrics)
    {
        _alphabet = alphabet;
        _pages = lyrics.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries)
                       .Select(line => new Page(line)).ToArray();

        // A bare time on the cue sheet clears the page for an instrumental.
        for (var i = 1; i < _pages.Length; i++)
            _pages[i - 1].End = _pages[i].Start;
    }

    static void Stamp(Vector2 p, float u, float v, float w, float h, float scale,
                      Color color, float opacity)
    {
        if (opacity <= 0) return;
        var dx = w * scale / 2;
        var dy = h * scale / 2;
        var left = (u - w / 2) / 2048;
        var right = (u + w / 2) / 2048;
        var top = 1 - (v - h / 2) / 2048;
        var bottom = 1 - (v + h / 2) / 2048;
        color.a = opacity;
        GL.Color(color);
        GL.TexCoord2(left, top);
        GL.Vertex3(p.x - dx, p.y - dy, 0);
        GL.TexCoord2(right, top);
        GL.Vertex3(p.x + dx, p.y - dy, 0);
        GL.TexCoord2(right, bottom);
        GL.Vertex3(p.x + dx, p.y + dy, 0);
        GL.TexCoord2(left, bottom);
        GL.Vertex3(p.x - dx, p.y + dy, 0);
    }

    void Character(char c, Vector2 p, float size, Color color, float opacity)
    {
        var i = _alphabet.IndexOf(c);
        Stamp(p, i % 16 * 128 + 64, i / 16 * 128 + 64, 128, 128, size / 98, color, opacity);
    }

    static void Ornament(Vector2 center, float scale, Color color, float opacity)
      => Stamp(center, 1024, 1856, 960, 208, scale, color, opacity);

    void Title(Vector2 p, float time)
    {
        var a = Ease(14, 11.8f, time);
        for (var i = 0; i < 5; i++)
        {
            var f = Ease(1.2f, 3.4f, time - .23f * i);
            var offset = new Vector2((i - 2) * 139, 15 * (1 - f));
            Stamp(p + offset, i * 256 + 128, 1536, 256, 256,
                  i == 0 ? .645f : .525f, Ink, a * f);
        }
        Ornament(p + new Vector2(0, -139), .38f, Rose, a * Ease(.8f, 2.9f, time));
        Stamp(p + new Vector2(0, 127), 1024, 832, 1024, 128, .51f, Rose,
              a * Ease(3.2f, 5.4f, time));

        var b = Ease(14, 15.8f, time) * Ease(22.1f, 20.2f, time);
        Stamp(p + new Vector2(0, -85), 1024, 960, 512, 128, .54f, Rose, b);
        const string name = "四国めたん";
        for (var i = 0; i < name.Length; i++)
            Character(name[i], p + new Vector2((i - 2) * 90, 12), 68, Ink,
                      b * Ease(14, 15.8f, time - .16f * i));
        Ornament(p + new Vector2(0, 116), .29f, Rose, b);
    }

    static void Credits(Vector2 p, float time)
    {
        var a = Ease(288.5f, 290.1f, time) * Ease(298, 296, time);
        Stamp(p + new Vector2(0, -81), 1024, 1088, 1024, 128, .49f, Ink, a);
        Ornament(p, .29f, Rose, a);
        Stamp(p + new Vector2(0, 77), 1024, 1216, 1024, 128, .5f, Rose, a);
        Stamp(p + new Vector2(0, 141), 1024, 1344, 1024, 128, .51f, Ink, a);
    }

    void Lyrics(Shot shot, Page page, float time)
    {
        var vertical = shot.Vertical;
        var ink = shot.Night ? Pearl : Ink;
        var accent = shot.Night ? Gold : Rose;
        var axis = vertical ? Vector2.up : Vector2.right;
        // Leave the old margin before the next portrait takes its place.
        // In the quick pre-chorus let even the last word reach full opacity.
        var next = ShotAt(page.End);
        var clear = page.End - (next.Start > shot.Start ? .34f * next.Dissolve : .27f);
        var fade = Ease(clear, Mathf.Max(clear - .81f, page.Lines[^1][^1].Onset + .66f), time);
        var center = shot.Text;
        var paired = page.Lines.Length == 2;
        var rule = Ease(page.Start, page.Start + 1.45f, time) * fade;
        if (!vertical)
            Ornament(center + new Vector2(0, paired ? 0 : -91), .223f, accent, rule * .93f);

        for (var row = 0; row < page.Lines.Length; row++)
        {
            var words = page.Lines[row];
            var slots = .48f * (words.Length - 1);
            foreach (var word in words) slots += word.Text.Length;
            var step = Mathf.Min(vertical ? 72 : 82, (vertical ? 580 : 630) / slots);
            var offset = row == 0 ? -1 : 1;
            var p = center - axis * (step * (slots - 1) / 2);
            if (paired)
                p += offset * (vertical ? new Vector2(-65, 50) : new Vector2(29, 82));

            // The long first column in the bridge extends further up the
            // page. Hang the snowflake above the type, clear of its first stroke.
            if (vertical && row == 0)
                Ornament(new Vector2(center.x, p.y - 76), .195f, accent, rule * .93f);

            foreach (var word in words)
            {
                // The word appears as one gesture. A small stagger keeps
                // the ink moving through sustained vowels without karaoke.
                for (var i = 0; i < word.Text.Length; i++)
                {
                    var f = Ease(-.27f, .47f, time - word.Onset - .064f * i);
                    var at = p + new Vector2(0, (1 - f) * 12 + (fade - 1) * 7);
                    Character(word.Text[i], at, step * .78f, Color.Lerp(accent, ink, f), f * fade);
                    p += axis * step;
                }
                p += axis * (.48f * step);
            }
        }
    }

    public void Print(Material paint, Shot shot, float time)
    {
        GL.PushMatrix();
        GL.LoadPixelMatrix(0, 1920, 1080, 0);
        paint.SetPass(1);
        GL.Begin(GL.QUADS);
        if (time < 23) Title(shot.Text, time);
        if (time >= 288.5f) Credits(shot.Text, time);
        foreach (var page in _pages)
            if (page.Lines != null && time >= page.Start - .27f && time < page.End)
                Lyrics(ShotAt(page.Start), page, time);
        GL.End();
        GL.PopMatrix();
    }
}

} // namespace Breath
