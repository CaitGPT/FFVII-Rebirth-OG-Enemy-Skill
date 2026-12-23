"""Offline check of OG Enemy Skill's function patterns (native/src/sites.hpp) against game executables.
From Mastering Materia's tools/check_patterns.py; also prints the learned list's offset read from SkillUnlearned's code.

    python tools/check_patterns.py <ff7rebirth_.exe> [<another exe> ...]

Reads each file only. For every pattern in sites.hpp it counts the matches in the .text section and prints the
virtual address of the match. The mod finds its functions this way at runtime and stays off unless every pattern
matches exactly once; this tool shows that on the builds we have. Exit code 0 when every pattern is unique in every
file given. It also checks game_thread.hpp's loader pattern and prints the thread slot the mod reads from that code.
"""
import pathlib, re, struct, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = (ROOT / "native" / "src" / "sites.hpp").read_text(encoding="utf-8")


def patterns():
    out = []
    for m in re.finditer(r'\{"(\w+)",\s*"([0-9A-F? ]+)"\}', SRC):
        out.append((m.group(1), m.group(2)))
    return out


def regex(pattern):
    parts = []
    for tok in pattern.split():
        parts.append(b"." if tok == "??" else re.escape(bytes([int(tok, 16)])))
    return re.compile(b"".join(parts), re.DOTALL)


def text_section(data):
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    count = struct.unpack_from("<H", data, pe + 6)[0]
    opt = struct.unpack_from("<H", data, pe + 20)[0]
    image_base = struct.unpack_from("<Q", data, pe + 24 + 24)[0]
    sec = pe + 24 + opt
    for i in range(count):
        name, vsize, va, rsize, raw = struct.unpack_from("<8sIIII", data, sec + i * 40)
        if name.rstrip(b"\0") == b".text":
            return image_base, va, raw, min(vsize, rsize)
    raise SystemExit("no .text section")


def main():
    ok = True
    for path in sys.argv[1:]:
        data = pathlib.Path(path).read_bytes()
        base, va, raw, size = text_section(data)
        text = data[raw:raw + size]
        print(path)
        for name, pat in patterns():
            starts = []
            rx = regex(pat)
            pos = 0
            while True:
                m = rx.search(text, pos)
                if not m:
                    break
                starts.append(m.start())
                pos = m.start() + 1
            where = ", ".join(hex(base + va + s) for s in starts[:4])
            print(f"  {name:20} {len(starts)} match(es) {where}")
            ok &= len(starts) == 1
            if name == "SkillUnlearned" and len(starts) == 1:
                disp = struct.unpack_from("<I", text, starts[0] + 0x3A)[0]
                good = text[starts[0] + 0x37:starts[0] + 0x3A] == b"\x48\x8D\x90" and 0x1000 <= disp <= 0xBF000
                print(f"  {'learned list':20} save block +{hex(disp)}" + ("" if good else " (NOT a lea rdx,[rax+disp32] in range)"))
                ok &= good
        m = re.search(r'RegisterTablesPattern = "([0-9A-F? ]+)"', SRC); starts = [x.start() for x in regex(m.group(1)).finditer(text)]
        print(f"  {'RegisterTables':20} {len(starts)} match(es) " + ", ".join(hex(base + va + s) for s in starts[:4]))
        ok &= len(starts) == 1
        gt = (ROOT / "native" / "src" / "game_thread.hpp").read_text(encoding="utf-8")
        flush_pat = re.search(r'FlushPattern =\s*"([0-9A-F? ]+)"', gt).group(1)
        starts = [m.start() for m in regex(flush_pat).finditer(text)]
        line = f"  {'LoaderFlush':20} {len(starts)} match(es)"
        if len(starts) == 1:
            f = starts[0]
            good = text[f + 0xAC:f + 0xAE] == b"\x8B\x0D"
            disp = struct.unpack_from("<i", text, f + 0xAE)[0]
            slot_rva = va + f + 0xAC + 6 + disp
            line += f" {hex(base + va + f)}; thread slot rva {hex(slot_rva)}" + ("" if good else " (NOT a mov ecx,[rip+x])")
            ok &= good
        print(line)
        ok &= len(starts) == 1
    print("all unique" if ok else "NOT all unique")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
