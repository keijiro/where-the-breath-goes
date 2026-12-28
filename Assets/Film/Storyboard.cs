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

        readonly Vector2 _anchor;
        readonly Vector2 _zoom;

        public Shot(string name, float start, float x, float y, bool vertical, bool night,
                    float snow, float dissolve, float ax, float ay, float from, float to)
        {
            Name = name;
            Start = start;
            Text = new Vector2(x, y);
            Vertical = vertical;
            Night = night;
            Snow = snow;
            Dissolve = dissolve;
            _anchor = new Vector2(ax, ay);
            _zoom = new Vector2(from, to);
        }

        public Vector4 Crop(Texture2D plate, float progress)
        {
            // Pin the camera move to a point in the drawing. The carousel
            // and the portrait can then keep their own centers in a dissolve.
            var scale = 1 / Mathf.SmoothStep(_zoom.x, _zoom.y, progress);
            var aspect = (float)plate.width / plate.height * 9 / 16;
            var sx = scale * Mathf.Min(1, 1 / aspect);
            var sy = scale * Mathf.Min(1, aspect);
            return new Vector4(sx, sy, (1 - sx) * _anchor.x, (1 - sy) * _anchor.y);
        }
    }

    // Text centers use 1080p page coordinates, camera anchors use bottom-left UV.
    [NoAutoStaticsCleanup]
    static readonly Shot[] Shots =
    {
        // Painting       Cut      Type center    Vertical Night Snow Mix    Anchor     Zoom
        new("Overture",     0,       552, 477,     false, false, .76f, 0,    .75f,.51f, 1, 1.087f),
        new("Porcelain",   23.452f, 1420, 558,     true,  false, .77f, 2.6f, .28f,.74f, 1.11f, 1),
        new("Reeds",       46.311f,  460, 405,     false, false, .54f, 1.8f, .67f,.65f, 1, 1.09f),
        new("Rose",        57.741f,  469, 487,     false, false, .99f, 1.5f, .74f,.91f, 1.104f, 1),
        new("BlueHour",    80.60f,     0,   0,     false, true,  .41f, 3.3f, .56f,.62f, 1.17f, 1),
        new("Nocturne",    92.035f, 1330, 514,     true,  true,  .63f, 2.4f, .27f,.57f, 1, 1.14f),
        new("Chime",      114.895f,  498, 610,     false, true,  .43f, 2,    .68f,.73f, 1.12f, 1),
        new("Lanterns",   126.317f,  386, 428,     false, true,  .68f, 1.6f, .72f,.72f, 1, 1.086f),
        new("Orbit",      149.168f, 1440, 503,     false, true,  .68f, 2.3f, .28f,.67f, 1.13f, 1),
        new("Umbra",      172.029f,  958, 594,     true,  true,  .24f, 3,    .45f,.23f, 1, 1.19f),
        new("Still",      194.898f,  394, 535,     true,  false, .26f, 2.7f, .74f,.56f, 1.17f, 1),
        new("Daybreak",   217.741f, 1368, 508,     false, false, 1,    1.8f, .25f,.82f, 1, 1.09f),
        new("Flight",     240.611f,  403, 441,     false, false, .79f, 2.5f, .81f,.60f, 1.11f, 1),
        new("Home",       263.482f, 1450, 553,     false, false, .51f, 2.4f, .22f,.69f, 1, 1.066f),
        new("Coda",       275.732f,  536, 465,     false, false, .45f, 2.7f, .73f,.51f, 1.15f, 1)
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
        material.SetFloat("_Mix", mix);
        material.SetFloat("_Seconds", time);
        material.SetFloat("_Snow", Mathf.Lerp(Shots[i].Snow, shot.Snow, mix));
        material.SetFloat("_Night", Mathf.Lerp(Shots[i].Night ? 1 : 0, shot.Night ? 1 : 0, mix));
        material.SetFloat("_Veil", Ease(1.9f, 0, time) + Ease(296.4f, 301.3f, time));
        return Shots[current];
    }
}

} // namespace Breath
