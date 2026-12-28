Shader "Hidden/Breath/Winter"
{
HLSLINCLUDE

#include "UnityCG.cginc"

sampler2D _From, _To, _Lettering;
float4 _FromRect, _ToRect;
float _Mix, _Seconds, _Snow, _Night, _Veil;

void VertPainting(float4 position : POSITION, float2 uv : TEXCOORD0,
                  out float4 clip : SV_Position, out float2 texCoord : TEXCOORD0)
{
    clip = UnityObjectToClipPos(position);
    texCoord = uv;
}

float3 Hash(float2 p)
{
    float3 q = frac(p.xyx * float3(.1031, .1030, .0973));
    q += dot(q, q.yxz + 33.33);
    return frac((q.xxy + q.yzz) * q.zyx);
}

float Wash(float2 p)
{
    float2 c = floor(p);
    float2 f = smoothstep(0, 1, frac(p));
    float a = lerp(Hash(c).x, Hash(c + float2(1, 0)).x, f.x);
    float b = lerp(Hash(c + float2(0, 1)).x, Hash(c + 1).x, f.x);
    return lerp(a, b, f.y);
}

// Advect the grid with the wind. Each flake stays inside its own
// moving cell so it can't pop across a boundary when the breeze turns.
float Snow(float2 p, float density, float speed, float radius, float focus)
{
    float t = _Seconds;
    p.y += t * speed;
    p.x += sin(.29 * t + p.y * 2.1) * .021 - t * speed * .23;
    float2 grid = p * density;
    float3 seed = Hash(floor(grid));
    float2 d = frac(grid) - .5 - (seed.xy - .5) * .64;
    d.x += .058 * sin(t * (.4 + seed.z) + 28 * seed.x);
    d.y += .042 * sin(t * .32 + seed.y * 39);
    float size = radius * (.46 + .54 * seed.z);
    float alpha = 1 - smoothstep(size * focus, size, length(d));
    return alpha * (.59 + .31 * sin(15 * seed.y + t * (.51 + seed.x)));
}

float Glints(float2 p)
{
    float2 grid = p * 4.7;
    float3 seed = Hash(floor(grid));
    float2 d = abs(frac(grid) - .5 - .68 * (seed.xy - .5));
    float phase = frac(_Seconds * (.084 + .061 * seed.x) + seed.z);
    float flash = smoothstep(.78, 1, 1 - abs(phase * 2 - 1));
    float crossLight = max(0, 1 - (d.x + d.y * .68 + 95 * d.x * d.y) * 19);
    return flash * (crossLight + .15 * exp2(-dot(d, d) * 245));
}

float4 FragPainting(float4 position : SV_Position, float2 uv : TEXCOORD0) : SV_Target
{
    float2 p = uv * float2(16.0 / 9, 1);
    float3 paper = float3(1, .971, .946);
    float3 color = tex2D(_From, uv * _FromRect.xy + _FromRect.zw).rgb;
    if (_Mix > 0)
    {
        // A slightly uneven wet edge breaks up the overlap between faces.
        float grain = Wash(p * 3) * .64 + Wash(p * 13) * .25 + Wash(p * 47) * .11;
        float blend = smoothstep(0, 1, _Mix + (grain - .5) * 2.1 * _Mix * (1 - _Mix));
        float3 next = tex2D(_To, uv * _ToRect.xy + _ToRect.zw).rgb;
        color = lerp(color, next, blend);
        color = lerp(color, paper, blend * (1 - blend) * lerp(.46, .12, _Night));
    }

    // A soft patch of warmth travels over the painted bulbs and reflected
    // light. Keep the blue washes cool even at the peak of the pulse.
    float light = .5 + .5 * sin(p.x * 9 + p.y * 3 + _Seconds * 1.1);
    float amber = smoothstep(.03, .27, color.r - color.b) * smoothstep(.38, .90, color.g);
    color += amber * light * float3(.15, .12, .064);
    color += Glints(p) * float3(1, .81, .53) * _Snow;
    float snow = Snow(p, 13, .017, .036, .31) * .83
               + Snow(p, 7.2, .043, .038, .44)
               + Snow(p, 3.4, .071, .057, 0) * .52
               + Snow(p, 1.55, .112, .087, 0) * .26;
    color = lerp(color, 1, saturate(snow * _Snow * (1 - .47 * _Night)));
    return float4(lerp(color, paper, _Veil), 1);
}

void VertType(float4 position : POSITION, float2 uv : TEXCOORD0, float4 color : COLOR,
              out float4 clip : SV_Position, out float2 texCoord : TEXCOORD0, out float4 ink : COLOR)
{
    clip = UnityObjectToClipPos(position);
    texCoord = uv;
    ink = float4(GammaToLinearSpace(color.rgb), color.a);
}

float4 FragType(float4 position : SV_Position, float2 uv : TEXCOORD0, float4 ink : COLOR) : SV_Target
{
    float a = tex2D(_Lettering, uv).r;
    // Give the hairline strokes enough weight to survive the downsample
    // and the final chroma subsampling of the video.
    return float4(ink.rgb, smoothstep(.015, .72, a) * ink.a);
}

ENDHLSL

    SubShader
    {
        Cull Off ZTest Always ZWrite Off

        Pass
        {
            Name "Painting"
            HLSLPROGRAM
            #pragma vertex VertPainting
            #pragma fragment FragPainting
            ENDHLSL
        }

        Pass
        {
            Name "Lettering"
            Blend SrcAlpha OneMinusSrcAlpha
            ColorMask RGB
            HLSLPROGRAM
            #pragma vertex VertType
            #pragma fragment FragType
            ENDHLSL
        }
    }
}
