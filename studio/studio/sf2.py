"""Minimal SoundFont 2 reader: lists presets, their key ranges and velocity layers.

usage: uv run python -m studio.sf2 soundfonts/GeneralUser-GS.sf2 [filter]
"""
import struct
import sys


def _chunks(data, pos, end):
    while pos + 8 <= end:
        cid = data[pos:pos + 4].decode("latin1")
        size = struct.unpack_from("<I", data, pos + 4)[0]
        yield cid, pos + 8, size
        pos += 8 + size + (size & 1)


def _name(raw):
    return raw.split(b"\0")[0].decode("latin1").strip()


def load(path):
    data = open(path, "rb").read()
    pdta = {}
    for cid, pos, size in _chunks(data, 12, len(data)):
        if cid == "LIST" and data[pos:pos + 4] == b"pdta":
            for c, p, s in _chunks(data, pos + 4, pos + size):
                pdta[c] = data[p:p + s]

    def zones(bag, gen, start, stop):
        for b in range(start, stop):
            g0 = struct.unpack_from("<H", pdta[bag], b * 4)[0]
            g1 = struct.unpack_from("<H", pdta[bag], b * 4 + 4)[0]
            yield {o: a for o, a in (struct.unpack_from("<HH", pdta[gen], g * 4) for g in range(g0, g1))}

    inst = [struct.unpack_from("<20sH", pdta["inst"], i * 22) for i in range(len(pdta["inst"]) // 22)]
    phdr = [struct.unpack_from("<20sHHHIII", pdta["phdr"], i * 38) for i in range(len(pdta["phdr"]) // 38)]
    out = []
    for a, b in zip(phdr, phdr[1:]):
        lo, hi, vel, names = 127, 0, set(), []
        for z in zones("pbag", "pgen", a[3], b[3]):
            if 41 not in z:
                continue
            i = z[41]
            names.append(_name(inst[i][0]))
            pk = z.get(43, 0x7F00)
            for iz in zones("ibag", "igen", inst[i][1], inst[i + 1][1]):
                if 53 not in iz:
                    continue
                k = iz.get(43, 0x7F00)
                l, h = max(k & 255, pk & 255), min(k >> 8, pk >> 8)
                if l <= h:
                    lo, hi = min(lo, l), max(hi, h)
                v = iz.get(44, z.get(44, 0x7F00))
                vel.add((v & 255, v >> 8))
        out.append(dict(name=_name(a[0]), bank=a[2], program=a[1], lo=lo, hi=hi,
                        layers=sorted(vel), instruments=names))
    return sorted(out, key=lambda p: (p["bank"], p["program"]))


if __name__ == "__main__":
    flt = sys.argv[2].lower() if len(sys.argv) > 2 else ""
    for p in load(sys.argv[1]):
        if flt in p["name"].lower():
            print(f'{p["bank"]:3d}:{p["program"]:03d} {p["name"]:<22} keys {p["lo"]}-{p["hi"]} vel-layers {len(p["layers"])}')
