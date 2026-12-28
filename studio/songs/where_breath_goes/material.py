"""Tune, words and changes, all written as if in C. The song is in A (-3), the last chorus in B (-1).

The tune is made of breaths: three notes up and a long one (in), three notes down and a long one (out). Nearly every word has
three or four morae, so one word fills one bar and the rest of the bar belongs to the echo.
The kana are spelt as they are sung (particles わ and え); WORDS holds the proper text.
"""

# ---- changes ---------------------------------------------------------------------------------------------------------
INTRO = "Fmaj9 | Em7 | Fmaj9 | Em7 | Fmaj9 | Em7 | Dm7 | G13sus"
VERSE = "Cadd9 | G/B | Am9 | Em7/G | Fmaj9 | C/E | Dm9 | G9"
PRE = "Am9 | D9/F# | Dm9 | G13sus"
# Chorus: the royal road IV-V-iii-vi, home through ii-V. The second half darkens it with secondary dominants.
CHORUS_A = "Fmaj9 | G6 | Em7 | Am7 | Fmaj9 | Em7:2 Am9:2 | Dm7:2 G13sus:2 | C6"
CHORUS_B = "Fmaj9 | G6 | E7/G# | Am7:3 C9:1 | Fmaj9:2 F#m7b5:2 | Em7:2 A7:2 | Dm7:2 G13sus:2 | C6"
CHORUS_BX = CHORUS_B[:-2] + "Am7"                                         # last time: deceptive cadence, then the tag
INTER = "Fmaj9 | Em7 | Fmaj9 | G13sus"
MIDDLE = "Abmaj9 | Bb9 | Gm7 | Cm7 | Abmaj9 | Fm7 | Dbmaj9 | G13sus"      # borrowed from the minor
DROP = CHORUS_A[:-2] + "C6:2 A13sus:2"                                    # the held ninth becomes the fourth of the new dominant
TAG = "Dm7 | Fmin6 | C6 | C6"
OUTRO = "Fmaj9 | Em7 | Fmaj9 | Fmin6 | Cadd9 | Cadd9"

# ---- the singer ----------------------------------------------------------------------------------------------------------
V = ("E4:.5 G4 C5:2.5 r:.5 | D5:.5 B4 G4:2.5 r:.5 | E4:.5 G4 B4:2.5 r:.5 | D5:.5 B4 E4:2.5 r:.5 |"
     " A4:.5 C5 E5:2.5 r:.5 | D5:.5 C5 G4:2.5 r:.5 |")
V1 = V + "F4:.5 A4 C5:1 A4:1.5 r:.5 | D5:1 B4:2.5 r:.5 |"
V1_L = "しろい いきが そらに とけて とおい ほしが まつげに ふる"
V2 = V + "F4:.5 A4 C5:2.5 r:.5 | D5:.5 C5 B4:2.5 r:.5 |"
V2_L = "あおい よるが おとを けして ふゆの みちに こだま ひとつ"

P = ("E4:.5 A4 B4 C5 B4 A4 B4:.75 r:.25 | F#4:.5 A4 C5 D5 C5 A4 D5:.75 r:.25 | A4:.5 C5 D5:1 C5:1.5 r:.5 |"
     " A4:.5 C5 D5 D5:1.5 r:1 |")
P1_L = "つめたい かぜが わたしを ぬける かたちが ほどける"
P2_L = "ちいさな いのち しずかに もえる むねまで すみきる"

CA = ("E5:1.5 D5:.5 C5 G4:1.5 | D5:1.5 C5:.5 B4 D5:1 r:.5 | B4:.5 D5 E5:1 D5:2 | C5:.5 D5 E5:2.5 r:.5 |"
      " A4:.5 C5 G5:1 E5:2 | D5:.5 E5 D5:1 B4:1.5 r:.5 | A4:.5 B4 C5 D5 E5 D5 C5 D5 |")
CA_END = "E5:1 C5:2.5 r:.5 |"
CA_LIFT = "E5:1 D5:2.5 r:.5 |"
CB = ("E5:1.5 D5:.5 C5 G4:1.5 | D5:1.5 C5:.5 B4 D5:1 r:.5 | B4:.5 D5 E5:1 D5:2 | C5:.5 D5 E5:2.5 r:.5 |"
      " A4:.5 C5 G5:1 E5:2 | D5:.5 E5 G5:1 E5:1.5 r:.5 | A4:.5 C5 D5 F5 E5 D5 C5:1 | G4:1 C5:2.5 r:.5 |")
CA_L = "きれいだ せかいわ こごえる ほどに ひかりが とどいて わたしも せかいに なる"
CB_L = "なみだも こおりも やがてわ そらえ ひとつに とけてく いきして ここに いる"
CX_L = "きれいだ せかいわ ふるえる ほどに いのちが かさなる わたしも ひかりに なる"
# The second voice: below the tune in thirds and fourths, from the first word to the last. Where the tune sinks to its lowest
# note (bar 4 of the verse) it stays above instead of following into the basement.
LV = ("C4:.5 E4 G4:2.5 r:.5 | B4:.5 G4 D4:2.5 r:.5 | C4:.5 E4 G4:2.5 r:.5 | B4:.5 G4 G4:2.5 r:.5 |"
      " E4:.5 A4 C5:2.5 r:.5 | G4:.5 G4 E4:2.5 r:.5 |")
LV1 = LV + "D4:.5 F4 A4:1 F4:1.5 r:.5 | B4:1 G4:2.5 r:.5 |"
LV2 = LV + "D4:.5 F4 A4:2.5 r:.5 | B4:.5 A4 G4:2.5 r:.5 |"
LP = ("C4:.5 E4 G4 A4 G4 E4 G4:.75 r:.25 | D4:.5 F#4 A4 A4 A4 F#4 A4:.75 r:.25 | F4:.5 A4 A4:1 A4:1.5 r:.5 |"
      " F4:.5 A4 A4 G4:1.5 r:1 |")
LA7 = ("C5:1.5 A4:.5 G4 E4:1.5 | B4:1.5 A4:.5 G4 B4:1 r:.5 | G4:.5 B4 B4:1 B4:2 | A4:.5 B4 C5:2.5 r:.5 |"
      " F4:.5 A4 E5:1 C5:2 | B4:.5 B4 B4:1 G4:1.5 r:.5 | F4:.5 G4 A4 A4 C5 A4 G4 A4 |")
LA = LA7 + "C5:1 G4:2.5 r:.5 |"
LA_LIFT = LA7 + "C5:1 A4:2.5 r:.5 |"
LB = ("C5:1.5 A4:.5 G4 E4:1.5 | B4:1.5 A4:.5 G4 B4:1 r:.5 | G#4:.5 B4 B4:1 B4:2 | A4:.5 B4 C5:2.5 r:.5 |"
      " F4:.5 A4 E5:1 C5:2 | B4:.5 B4 D5:1 C#5:1.5 r:.5 | F4:.5 A4 A4 D5 C5 A4 G4:1 | E4:1 G4:2.5 r:.5 |")

M = ("G4:.5 C5 Eb5:1 C5:1.5 r:.5 | D5:.5 C5 D5:2.5 r:.5 | F5:.5 D5 Bb4:1 D5:1.5 r:.5 | Eb5:.5 F5 G5:2.5 r:.5 |"
     " C5:.5 Eb5 G5:1 C5:.5 Eb5 F5:1 | Ab4:.5 C5 Eb5:2.5 r:.5 | F5:.5 Eb5 C5:2.5 r:.5 | A4:.5 C5 D5 D5:1.5 r:1 |")
LM = ("Eb4:.5 Ab4 C5:1 Ab4:1.5 r:.5 | Bb4:.5 Ab4 Bb4:2.5 r:.5 | D5:.5 Bb4 G4:1 Bb4:1.5 r:.5 | C5:.5 D5 Eb5:2.5 r:.5 |"
      " Ab4:.5 C5 Eb5:1 Ab4:.5 C5 C5:1 | F4:.5 Ab4 C5:2.5 r:.5 | Db5:.5 C5 Ab4:2.5 r:.5 | F4:.5 A4 A4 G4:1.5 r:1 |")
M_L = "さみしい むねに せかいが みちる かぜも きぎも ほしも いきを している"

T = "A4:.5 C5 D5:1 F5:2 | Ab4:1 C5 D5:2 | G4:1 C5:3 | _:2 r:2 |"
LT = "F4:.5 A4 A4:1 D5:2 | F4:1 Ab4 Ab4:2 | E4:1 G4:3 | _:2 r:2 |"
T_L = "いきして ここに いる"
O = "E4:.5 G4 C5:2.5 r:.5 | D5:.5 B4 G4:2.5 r:.5 | E4:.5 G4 C5:2.5 r:.5 | D5:.5 C5 Ab4:2.5 r:.5 |"
LO = "C4:.5 E4 A4:2.5 r:.5 | B4:.5 G4 E4:2.5 r:.5 | C4:.5 E4 A4:2.5 r:.5 | Ab4:.5 Ab4 F4:2.5 r:.5 |"
O_L = "しろい いきが そらに とける"

WORDS = """
息のゆくえ

[1A]
白い 息が / 空に 溶けて
遠い 星が / まつげに 降る

[1B]
冷たい 風が / 私を 抜ける
形が ほどける

[サビ]
綺麗だ 世界は / 凍える ほどに
光が 届いて / 私も 世界に なる

[2A]
青い 夜が / 音を 消して
冬の 道に / こだま ひとつ

[2B]
小さな 命 / 静かに 燃える
胸まで 澄みきる

[サビ]
綺麗だ 世界は / 凍える ほどに
光が 届いて / 私も 世界に なる
涙も 氷も / やがては 空へ
ひとつに 溶けてく / 息して ここに いる

[C]
寂しい 胸に / 世界が 満ちる
風も 木々も 星も / 息を している

[落ちサビ]
綺麗だ 世界は / 凍える ほどに
光が 届いて / 私も 世界に なる

[大サビ]
綺麗だ 世界は / 震える ほどに
命が 重なる / 私も 光に なる
涙も 氷も / やがては 空へ
ひとつに 溶けてく / 息して ここに いる
息して ここに いる

[アウトロ]
白い 息が / 空に 溶ける
"""

# ---- instrumental tunes -----------------------------------------------------------------------------------------------------
BREATH = ("E5:.5 G5 C6:3 | D6:.5 B5 G5:3 | E5:.5 G5 C6:3 | D6:.5 E6 B5:3 | E5:.5 G5 C6:3 | D6:.5 B5 G5:3 |"
          " F5:.5 A5 E6:1 D6:2 | C6:1 D6:3 |")
BREATH_4 = "E5:.5 G5 C6:3 | D6:.5 B5 G5:3 | E5:.5 G5 E6:1 D6:2 | C6:1 D6:3 |"
# the bell answers while the singer holds
ANSWER = ("r:2.5 G5:.5 D6:1 | r:2.5 D6:.5 B5:1 | r:2.5 E6:.5 B5:1 | r:4 | r:2.5 C6:.5 G6:1 | r:2.5 G6:.5 D6:1 | r:4 |"
          " r:2 D6:.5 B5 A5:1 |")
STRINGS_A = ("A5:3 G5:1 | B5:3 D6:1 | D6:2 B5 | C6:3 B5:1 | C6:2.5 D6:.5 E6:1 | D6:2 B5 | A5:2 G5:1 A5 | G5:4 |")
STRINGS_B = ("A5:1 C6 E6:2 | D6:3 B5:1 | B5:2 G#5:1 B5 | C6:2 E6 | E6:3 C6:1 | D6:2 C#6 | D6:1 F6 E6 D6 | E6:4 |")
STRINGS_M = ("Eb5:3 G5:1 | F5:2 Bb5 | Bb5:2 D6 | Eb6:3 D6:1 | C6:2 Eb6 | Ab5:2 C6 | F6:2 Eb6 | D6:4 |")
# The third voice, above the tune: it joins with the words in the second half of 2A, and is wordless in the choruses.
HV2 = "C5:.5 E5 G5:2.5 r:.5 | G5:.5 E5 C5:2.5 r:.5 | A4:.5 C5 E5:2.5 r:.5 | F5:.5 E5 D5:2.5 r:.5 |"
HV2_L = "ふゆの みちに こだま ひとつ"
HP = ("A4:.5 C5 E5 E5 E5 C5 E5:.75 r:.25 | A4:.5 C5 E5 F#5 E5 C5 F#5:.75 r:.25 | C5:.5 E5 G5:1 E5:1.5 r:.5 |"
      " C5:.5 E5 G5 G5:1.5 r:1 |")
HIGH_A = "r:2 C5:1 E5 | D5:3 r:1 | r:2 G5:2 | E5:3 r:1 | r:2 E5:1 G5 | G5:2 E5:1.5 r:.5 | D5:2 E5:1.5 r:.5 | G5:3 r:1 |"
HIGH_B = "r:2 C5:1 E5 | D5:3 r:1 | r:2 E5:2 | E5:3 r:1 | r:2 E5:1 C5 | G5:2 E5:1.5 r:.5 | F5:2 E5:1.5 r:.5 | E5:3 r:1 |"
