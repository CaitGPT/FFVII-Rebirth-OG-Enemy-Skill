"""Offline tests for OG Enemy Skill. No game, no input: files only.

    python tests/test_offline.py [--tables <DataBuilder CSV exports>] [--library <folder of saves>]
                                 [--pak <the pak's BuildRoot>]

1. data/skills.json is well formed and native/src/skills.hpp is generated from it (with --tables: every row and
   source ability exists in the game's tables).
2. The function patterns match exactly once in every game executable found (Epic and Steam 1.005), and the learned
   list's offset read from the game's code is the one the save files show.
3. With the save library and a built save_test.exe: save.hpp's reading of four library saves, checked against a
   separate Python reading of the same bytes and against what we know of those saves (learned skills by Biological
   Intel story flags; Enemy Skill on Cloud or on nobody).
4. The pak's spec checks catch a disabled skill with rows, a missing row and a repeated UniqueId.
5. With a built pak (tools/Build-OGEnemySkillPak.ps1): it was built from the current spec, its files match its
   manifest, and every value the spec sets reads back from the built tables (DataBuilder inspect).
6. With a built rule_test.exe: Goblin Beatdown's rule on a stand-in formula, and, for each game executable, everything the mod finds in the
   game's code: the offsets it reads, the functions it takes over and those it calls by name.
7. With the pak's Work folder and the clips it was built from (tools/anim/check_clips.py): the new packages can be read
   the way the game's loader reads them, every fist is out where a target stands when the hit comes, every sound and
   effect exists in its enemy's own bank or pack, and Doom's thrust and Roulette's faces are where they should be.
8. With a built animset_test.exe and tables_test.exe: our entries in a motion set, and our rows in the game's tables (and with --other-tables in other
   mods'), added in memory by the mod's own code and compared with what DataBuilder makes (tests/tables_check.py).
9. The settings page for reLink and the INI name the same settings, the code reads every one, and both show the code's defaults.
Steps whose inputs are missing are reported as skipped, not passed.
"""
import argparse, copy, gzip, hashlib, json, os, pathlib, struct, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gen_skills  # noqa: E402
_local = ROOT / "tools" / "build-config.local.json"
CONFIG = json.loads(_local.read_text(encoding="utf-8-sig")) if _local.exists() else {}
EXES = [os.path.join(CONFIG[k], "End", "Binaries", "Win64", "ff7rebirth_.exe") for k in ("GameRoot", "OtherGameRoot") if CONFIG.get(k)]
SAVE_TEST = ROOT / "build" / "native" / "save_test.exe"
RULE_TEST = SAVE_TEST.with_name("rule_test.exe")
BLOCK = 0x10
RECORDS, RECORD, ITEM_AT, OWNER_AT = 0xBFA58, 32, 4, 0x11
LIST, PLACES = 0x4471C, 100
FLAGS = 0x448AC
ENEMY_SKILL = 12003
# Library saves: (id, holders mask, copies, learned places). Learned places follow the Biological Intel flags
# (stfCOL30_GRASA_00 gives the Materia and Sonic Boom, the six *_07 courses one skill each).
SAVES = [
    ("19b6ac9bf863", 0x0, 0, 0),   # before Enemy Skill
    ("6f11cc14d9cc", 0x0, 1, 1),   # Materia owned, unequipped, Sonic Boom only
    ("a470a6531c52", 0x1, 1, 7),   # all seven, on Cloud
    ("13d6829bc75b", 0x1, 2, 7),   # two copies, one on Cloud
]
INTEL = [13800, 13807, 13817, 13827, 13837, 13847, 13857]

results = []


def report(name, ok, detail=""):
    results.append((name, ok))
    print(f"{'PASS' if ok is True else 'SKIP' if ok is None else 'FAIL'} {name}{': ' + detail if detail else ''}")


def run(args):
    p = subprocess.run(args, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def py_read(data):
    b = data[BLOCK:]
    mask, copies = 0, 0
    for i in range(4096):
        at = RECORDS + i * RECORD
        cid, item = struct.unpack_from("<ii", b, at)
        expected = (i // 1024) * 10000000 + 600000 + i % 1024
        if cid == expected and item == ENEMY_SKILL:
            copies += 1
            if b[at + OWNER_AT] < 9:
                mask |= 1 << b[at + OWNER_AT]
    learned = [x for x in struct.unpack_from(f"<{PLACES}i", b, LIST) if x]
    intel = sum((b[FLAGS + f // 8] >> (f % 8)) & 1 for f in INTEL)
    return mask, copies, len(learned), intel


def check_pak_rules():
    """The pak's spec checks must catch these mistakes (the real files pass them in step 1)."""
    data, pak = gen_skills.load(gen_skills.DATA), gen_skills.pak_rows()
    new = [sk for sk in data["skills"] if not sk["vanilla"] and sk["enabled"]]
    if not new:
        report("pak spec checks", None, "no new skill enabled")
        return
    row = new[0]["row"]
    cases = []
    d = copy.deepcopy(data)
    next(sk for sk in d["skills"] if sk["row"] == row)["enabled"] = False
    cases.append(("disabled skill with rows", gen_skills.validate_pak(d, pak), "no enabled new skill"))
    p = copy.deepcopy(pak)
    del p["BattleAbility"][row]
    cases.append(("missing BattleAbility row", gen_skills.validate_pak(data, p), "adds no BattleAbility row"))
    p = copy.deepcopy(pak)
    p["BattleAbility"]["M_CMD_003_atk099_01"] = copy.deepcopy(p["BattleAbility"][row])
    cases.append(("repeated UniqueId", gen_skills.validate_pak(data, p), "UniqueId"))
    bad = [f"{name}: {probs}" for name, probs, want in cases if not any(want in x for x in probs)]
    report("pak spec checks catch 3 mistakes", not bad, "; ".join(bad))


def inspect_row(builder, table_file, row):
    code, out = run(["dotnet", str(builder), "inspect", str(table_file), row, "."])
    if code != 0:
        return None
    return json.loads(out)


def check_built_pak(build):
    manifest_path = build / "Package" / "manifest.json"
    builder = build / "DataBuilderBin" / "DataBuilder.dll"
    if not manifest_path.exists() or not builder.exists():
        report("built pak", None, f"no build in {build} (tools/Build-OGEnemySkillPak.ps1)")
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    spec = ROOT / "data" / "og-enemy-skill.json"
    built_from = {x["Path"]: x["SHA256"] for x in manifest["Specs"]}
    # The same text with either line ending (git may convert it on checkout).
    lf = spec.read_bytes().replace(b"\r\n", b"\n")
    current = {hashlib.sha256(x).hexdigest().upper() for x in (lf, lf.replace(b"\n", b"\r\n"))}
    same = built_from.get(spec.name) in current
    report("built pak is from the current spec", same, "" if same else "rebuild: the spec changed since")
    bad = [f["Name"] for f in manifest["Files"]
           if hashlib.sha256((build / "Package" / f["Name"]).read_bytes()).hexdigest().upper() != f["SHA256"]]
    report(f"built pak files match the manifest ({len(manifest['Files'])})", not bad, ", ".join(bad))
    problems, checked = [], 0
    for table, rows in gen_skills.pak_rows(spec).items():
        table_file = build / "Staging" / "End" / "Content" / "DataObject" / "Resident" / f"{table}.uasset"
        for row, (_, values) in rows.items():
            got = inspect_row(builder, table_file, row)
            if got is None:
                problems.append(f"{table} {row}: not in the built table")
                continue
            for field, want in values.items():
                checked += 1
                if (got.get(field) if not isinstance(want, list) else list(got.get(field) or [])) != want:
                    problems.append(f"{table} {row}.{field}: {got.get(field)!r}, spec {want!r}")
    report(f"built tables hold the spec's {checked} values", not problems, "; ".join(problems))


def check_settings():
    """reFramework.json, the INI beside it and native/src/settings.hpp must agree."""
    folder = ROOT / "package" / "End" / "Mods" / "OGEnemySkill"
    page = json.loads((folder / "reFramework.json").read_text(encoding="utf-8"))
    ini = dict(line.split("=", 1) for line in (folder / "OGEnemySkill.ini").read_text(encoding="utf-8").splitlines() if "=" in line and not line.startswith(";"))
    code = (ROOT / "native" / "src" / "settings.hpp").read_text(encoding="utf-8")
    version = (ROOT / "native" / "src" / "dllmain.cpp").read_text(encoding="utf-8")
    bad = [f"{k}: only on one side" for k in {s["key"] for s in page["settings"]} ^ set(ini)]
    for s in page["settings"]:
        shown = str(int(s["default"])) if isinstance(s["default"], bool) else str(s["default"])
        if ini.get(s["key"]) != shown:
            bad.append(f"{s['key']}: page {shown}, INI {ini.get(s['key'])}")
        if f'key == "{s["key"].lower()}"' not in code:
            bad.append(f"{s['key']}: not read by the code")
        if "min" in s and ((s["max"] - s["min"]) % s["step"] or (s["max"] - s["min"]) // s["step"] > 10 or (s["default"] - s["min"]) % s["step"]):
            bad.append(f"{s['key']}: reLink's slider takes up to ten steps, with the default on one")
    if f'Version = "{page["version"]}"' not in version:
        bad.append("the page's version is not the mod's")
    report(f"settings page, INI and code agree ({len(ini)} settings)", not bad, "; ".join(bad))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables")
    ap.add_argument("--library", default=CONFIG.get("SaveLibrary", ""))
    ap.add_argument("--pak", default=CONFIG.get("BuildRoot", str(ROOT / "build" / "pak")))
    ap.add_argument("--other-tables", action="append", default=[], help="a folder of another mod's .uasset tables; may be given more than once")
    a = ap.parse_args()

    args = [sys.executable, str(ROOT / "tools" / "gen_skills.py"), "--check"] + (["--tables", a.tables] if a.tables else [])
    code, out = run(args)
    report("skills.json valid, skills.hpp current" + (" (tables checked)" if a.tables else ""), code == 0, out.strip().splitlines()[-1] if out.strip() else "")

    if a.tables:
        code, out = run([sys.executable, str(ROOT / "tools" / "gen_bosses.py"), "--check", "--tables", a.tables])
        report("bosses.hpp current", code == 0, out.strip())
    else:
        report("bosses.hpp", None, "needs --tables")

    exes = [e for e in EXES if os.path.exists(e)]
    if exes:
        code, out = run([sys.executable, str(ROOT / "tools" / "check_patterns.py")] + exes)
        ok = code == 0 and out.count(f"save block +{hex(LIST)}") == len(exes)
        report(f"patterns unique in {len(exes)} executable(s), learned list at +{hex(LIST)}", ok, "" if ok else out)
    else:
        report("patterns", None, "no game executable found")

    lib = pathlib.Path(a.library)
    if not lib.exists():
        report("save reading", None, "no save library")
    elif not SAVE_TEST.exists():
        report("save reading", None, f"build {SAVE_TEST.relative_to(ROOT)} first (native/Build.ps1)")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            argv = [str(SAVE_TEST)]
            for sid, mask, copies, learned in SAVES:
                entry = json.loads((lib / "entries" / f"{sid}.json").read_text(encoding="utf-8"))
                data = gzip.open(lib / "blobs" / f"{entry['sha256']}.sav.gz").read()
                pm, pc, pl, intel = py_read(data)
                report(f"python reading {sid}", (pm, pc, pl) == (mask, copies, learned) and intel == learned,
                       f"holders {pm:#x}, copies {pc}, learned {pl}, Biological Intel flags {intel}")
                path = pathlib.Path(tmp) / f"{sid}.sav"
                path.write_bytes(data)
                argv += [str(path), hex(mask), str(copies), str(learned)]
            code, out = run(argv)
            report("save_test (native save.hpp) on 4 library saves", code == 0, out.strip())

    if RULE_TEST.exists():
        for argument in [[]] + [[e] for e in exes]:
            code, out = run([str(RULE_TEST)] + argument)
            report("rule_test " + (argument[0] if argument else "(Goblin Beatdown's rule, the settings)"), code == 0, "" if code == 0 else out.strip())
    else:
        report("rule_test", None, "not built")

    animset, tables, pak = RULE_TEST.with_name("animset_test.exe"), RULE_TEST.with_name("tables_test.exe"), pathlib.Path(a.pak)
    if animset.exists():
        code, out = run([str(animset)])
        report("animset_test (our entries in a motion set)", code == 0, "" if code == 0 else out.strip())
    else:
        report("animset_test", None, "not built")
    if tables.exists() and (pak / "Package" / "rows.bin").exists():
        resident = pathlib.Path("End") / "Content" / "DataObject" / "Resident"
        code, out = run([sys.executable, str(ROOT / "tests" / "tables_check.py"), str(tables), str(pak / "Package" / "rows.bin"), str(pak / "Staging" / resident), str(pak / "Base" / resident)] + a.other_tables)
        report(f"tables_test (our rows in the game's tables{f' and {len(a.other_tables)} other mods' if a.other_tables else ''}, in memory)", code == 0, "" if code == 0 else out.strip())
    else:
        report("tables_test", None, "not built, or no rows.bin")

    check_settings()
    check_pak_rules()
    check_built_pak(pathlib.Path(a.pak))
    work = pathlib.Path(a.pak) / "Work"
    if (work / "readback" / "manifest.json").exists():
        code, out = run([sys.executable, str(ROOT / "tools" / "anim" / "check_clips.py"), str(work)])
        report("clips: loader alignment, reach at the hit, sounds, effects, Doom and Roulette poses", code == 0, " | ".join(out.strip().splitlines()[-5:]))
    else:
        report("clips", None, f"no work folder in {a.pak}")

    failed = [n for n, ok in results if ok is False]
    print(f"{len(results) - len(failed)} of {len(results)} passed or skipped; {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
