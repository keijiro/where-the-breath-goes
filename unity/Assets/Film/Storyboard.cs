using Unity.Scripting.LifecycleManagement;
using UnityEngine;

namespace Breath {

static class Storyboard
{
    public readonly struct Shot
    {
        public readonly string Name;
        public readonly float Start;
        public readonly Vector2 Text;
        public readonly bool Vertical;
        public readonly bool Night;
        public readonly float Snow;
        public readonly float Dissolve;
        public readonly float Mist;

        readonly Vector2 _anchor;
        readonly Vector2 _zoom;

        public Shot(string name, float start, float x, float y, bool vertical, bool night,
                    float snow, float dissolve, float ax, float ay, float from, float to,
                    float mist = 0)
        {
            Name = name;
            Start = start;
            Text = new Vector2(x, y);
            Vertical = vertical;
            Night = night;
            Snow = snow;
            Dissolve = dissolve;
            Mist = mist;
            _anchor = new Vector2(ax, ay);
            _zoom = new Vector2(from, to);
        }

        public Vector4 Crop(Texture2D plate, float progress)
        {
            // Keep each drawing's focal point fixed through the dissolve.
            var scale = 1 / Mathf.SmoothStep(_zoom.x, _zoom.y, progress);
            var aspect = (float)plate.width / plate.height * 9 / 16;
            var sx = scale * Mathf.Min(1, 1 / aspect);
            var sy = scale * Mathf.Min(1, aspect);
            return new Vector4(sx, sy, (1 - sx) * _anchor.x, (1 - sy) * _anchor.y);
        }
    }

    // Text centers use 1080p page coordinates. Anchors and the height of
    // the mist bank use bottom-left UV, with zero for a clear view.
    [NoAutoStaticsCleanup]
    static readonly Shot[] Shots =
    {
        // Painting       Cut      Type center    Vertical Night Snow Mix    Anchor     Zoom        Mist
        new("Overture",     0,       476, 408,     false, false, .43f, 0,    .67f,.35f, 1, 1.08f,   .35f),
        new("Porcelain",   23.452f, 1385, 549,     true,  false, .21f, 2.6f, .22f,.58f, 1.14f, 1),
        new("Reeds",       46.311f,  402, 504,     false, false, .65f, 1.8f, .46f,.79f, 1, 1.05f),
        new("Rose",        57.741f,  478, 443,     false, false, .27f, 2.1f, .66f,.48f, 1.13f, 1,  .30f),
        new("BlueHour",    80.60f,     0,   0,     false, true,  0,    3.3f, .92f,.91f, 1, 1.12f),
        new("Nocturne",    92.035f, 1368, 537,     true,  true,  .58f, 2.6f, .16f,.61f, 1, 1.15f),
        new("Chime",      114.895f,  475, 558,     false, true,  .36f, 2,    .76f,.60f, 1.06f, 1),
        new("Lanterns",   126.317f,  465, 468,     false, true,  .12f, 2.1f, .67f,.47f, 1.14f, 1),
        new("Orbit",      149.168f, 1372, 505,     false, true,  0,    2.8f, .18f,.83f, 1, 1.11f),
        new("Umbra",      172.029f,  960, 605,     true,  true,  0,    3,    .52f,.94f, 1.07f, 1),
        new("Still",      194.898f,  473, 548,     true,  false, .09f, 3,    .60f,.36f, 1, 1.13f),
        new("Daybreak",   217.741f, 1422, 480,     false, false, .63f, 1.8f, .16f,.68f, 1.12f, 1),
        new("Flight",     240.611f,  495, 442,     false, false, 0,    2.5f, .80f,.76f, 1.14f, 1,  .31f),
        new("Home",       263.482f, 1400, 509,     false, false, 0,    2.4f, .30f,.29f, 1, 1.09f),
        new("Coda",       275.732f,  521, 441,     false, false, 0,    2.7f, .65f,.37f, 1.13f, 1,  .43f)
    };

    public static float Ease(float a, float b, float t)
      => Mathf.SmoothStep(0, 1, Mathf.InverseLerp(a, b, t));

    static Vector4 Crop(Texture2D[] plates, int i, float t)
    {
        var end = i + 1 < Shots.Length ? Shots[i + 1].Start : 301.431f;
        return Shots[i].Crop(plates[i], Mathf.InverseLerp(Shots[i].Start, end, t));
    }

    public static Texture2D[] Order(Texture2D[] assets)
    {
        var plates = new Texture2D[Shots.Length];
        for (var i = 0; i < plates.Length; i++)
        {
            var name = Shots[i].Name;
            plates[i] = System.Array.Find(assets, p => p != null && p.name == name);
            if (plates[i] == null) throw new MissingReferenceException(name);
        }
        return plates;
    }

    static int IndexAt(float time)
    {
        var i = 0;
        while (i + 1 < Shots.Length && time >= Shots[i + 1].Start) i++;
        return i;
    }

    public static Shot ShotAt(float time) => Shots[IndexAt(time)];

    public static Shot Paint(Material material, Texture2D[] plates, float time)
    {
        // The first word belongs to the incoming shot. The outgoing one
        // must still be sampled until its watercolor wash has dried away.
        var current = IndexAt(time);
        var i = current;
        if (time < Shots[current].Start + .28f * Shots[current].Dissolve && i > 0) i--;
        var j = Mathf.Min(i + 1, Shots.Length - 1);
        var shot = Shots[j];
        var mix = Ease(-.72f * shot.Dissolve, .28f * shot.Dissolve, time - shot.Start);
        material.SetTexture("_From", plates[i]);
        material.SetTexture("_To", plates[j]);
        material.SetVector("_FromRect", Crop(plates, i, time));
        material.SetVector("_ToRect", Crop(plates, j, time));
        material.SetVector("_Mist", new Vector2(Shots[i].Mist, shot.Mist));
        material.SetFloat("_Mix", mix);
        material.SetFloat("_Seconds", time);
        material.SetFloat("_Snow", Mathf.Lerp(Shots[i].Snow, shot.Snow, mix));
        material.SetFloat("_Night", Mathf.Lerp(Shots[i].Night ? 1 : 0, shot.Night ? 1 : 0, mix));
        material.SetFloat("_Veil", Ease(1.9f, 0, time) + Ease(296.4f, 301.3f, time));
        return Shots[current];
    }
}

} // namespace Breath
