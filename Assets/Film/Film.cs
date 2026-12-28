using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;

namespace Breath {

[ExecuteAlways]
public sealed class Film : MonoBehaviour
{
    [SerializeField, Range(0, 301.431f)] float _preview = 8;
    [SerializeField] AudioSource _song = null;
    [SerializeField] Renderer _screen = null;
    [SerializeField] Texture2D[] _plates = null;
    [SerializeField] Texture2D _lettering = null;
    [SerializeField] TextAsset _alphabet = null;
    [SerializeField] TextAsset _lyrics = null;
    [SerializeField, HideInInspector] Shader _shader = null;

    public AudioClip Master => _song.clip;
    public RenderTexture Frame { get; private set; }

    // Unity 6000.7 imports the full MP3 frames. Against the WAV, all six
    // waveform checks put the start 2257 samples late, with 471 left at
    // the tail. FFmpeg trims both. Skip them only on the padded decode.
    const int LeadIn = 2257;
    const int Tail = 471;
    bool HasPadding => Master.samples == 14468696 + LeadIn + Tail;
    int FirstSample => HasPadding ? LeadIn : 0;
    public int SampleCount => Master.samples - (HasPadding ? LeadIn + Tail : 0);
    float Duration => (float)SampleCount / Master.frequency;
    public float Position => (float)Mathf.Clamp(_song.timeSamples - FirstSample, 0, SampleCount)
                             / Master.frequency;

    Material _paint;
    Texture2D[] _ordered;
    Camera _camera;
    Lettering _type;
    bool _paused;
    bool _ended;

    void OnEnable()
    {
        if (_shader == null) return;

        _camera = GetComponent<Camera>();
        _ordered = Storyboard.Order(_plates);
        _paint = new Material(_shader) { hideFlags = HideFlags.HideAndDontSave };
        _paint.SetTexture("_Lettering", _lettering);
        _type = new Lettering(_alphabet.text, _lyrics.text);

        Frame = new RenderTexture(1920, 1080, 0, RenderTextureFormat.ARGB32)
        {
            hideFlags = HideFlags.HideAndDontSave,
            useMipMap = true,
            autoGenerateMips = false
        };
        Frame.Create();

        var props = new MaterialPropertyBlock();
        props.SetTexture("_BaseMap", Frame);
        _screen.SetPropertyBlock(props);
        Render(Application.isPlaying ? 0 : _preview);
    }

    void OnDisable()
    {
        if (_camera != null) _camera.ResetProjectionMatrix();
        if (_screen != null) _screen.SetPropertyBlock(null);
        if (Frame != null) Frame.Release();
        CoreUtils.Destroy(Frame);
        CoreUtils.Destroy(_paint);
        Frame = null;
    }

    void Start()
    {
        if (Application.isPlaying && _song != null) Seek(0);
    }

    public void Seek(float seconds)
    {
        _ended = false;
        if (!_song.isPlaying && !_paused) _song.Play();
        var sample = Mathf.RoundToInt(seconds * Master.frequency);
        _song.timeSamples = FirstSample + Mathf.Clamp(sample, 0, SampleCount - 1);
        Render(Position);
    }

    void Update()
    {
        if (Frame == null) return;

        // Fit a 16:9 sheet even in a portrait or ultrawide Game view.
        var x = Mathf.Max(_camera.aspect, 16f / 9);
        var y = x / _camera.aspect;
        _camera.projectionMatrix = Matrix4x4.Ortho(-x, x, -y, y, .1f, 20);

        if (!Application.isPlaying)
        {
            Render(_preview);
            return;
        }

        var keys = Keyboard.current;
        if (keys != null)
        {
            if (keys.spaceKey.wasPressedThisFrame)
            {
                if (_ended) Seek(0);
                else if (_paused) _song.UnPause();
                else _song.Pause();
                _paused = !_song.isPlaying;
            }
            if (keys.homeKey.wasPressedThisFrame) Seek(0);
            if (keys.leftArrowKey.wasPressedThisFrame) Seek((_ended ? Duration : Position) - 5);
            if (keys.rightArrowKey.wasPressedThisFrame && !_ended) Seek(Position + 5);
        }

        if (_ended || _paused) return;
        // AudioSource resets its cursor to zero after the last sample.
        _ended = !_song.isPlaying;
        Render(_ended ? Duration : Position);
    }

    public void Render(float seconds)
    {
        var previous = RenderTexture.active;
        var write = GL.sRGBWrite;
        try
        {
            GL.sRGBWrite = true;
            var shot = Storyboard.Paint(_paint, _ordered, seconds);
            Graphics.Blit(null, Frame, _paint, 0);
            RenderTexture.active = Frame;
            _type.Print(_paint, shot, seconds);
            Frame.GenerateMips();
        }
        finally
        {
            RenderTexture.active = previous;
            GL.sRGBWrite = write;
        }
    }
}

} // namespace Breath
