"""Generate native/src/skills.hpp from data/skills.json.

    python tools/gen_skills.py [--tables <folder of DataBuilder CSV exports>] [--check]

A new (not vanilla) skill that is enabled must have its rows added by the pak's spec, data/og-enemy-skill.json:
LearningSkill, BattleAbility and the BattleDamageSource its ability names. The spec may add LearningSkill rows only for
enabled new skills, since each one becomes a line in the Enemy Skill materia's list.

With --tables, every vanilla skill's row must be in LearningSkill.csv and BattleAbility.csv, no new skill's row may be
there already, and every source ability must be a row of BattleAbility.csv or of a regional BattleAbility_<region>.csv
in that folder (or its regional\\ subfolder). The exports are DataBuilder's long format (Index,Name,Property,Value); they are game data, so they live
outside this repository. --check writes nothing and fails when skills.hpp is out of date.
"""
import argparse, csv, glob, json, os, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "skills.json"
PAK = ROOT / "data" / "og-enemy-skill.json"
OUT = ROOT / "native" / "src" / "skills.hpp"
LEARN = {"hit": "Learn::Hit", "use": "Learn::Use"}


def load(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def pak_rows(path=PAK):
    """{table: {row: (cloneFrom, set)}} from the pak's spec (its // comment lines removed, as the build does)."""
    text = "\n".join(line for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines()
                     if not line.lstrip().startswith("//"))
    out = {}
    for t in json.loads(text)["tables"]:
        table = t["asset"].rsplit("/", 1)[-1].removesuffix(".uasset")
        out[table] = {r["name"]: (r.get("cloneFrom"), r.get("set", {})) for r in t["rows"]}
    return out


def rows_of(path):
    names = set()
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        next(r, None)
        for line in r:
            if len(line) >= 2:
                names.add(line[1])
    return names


def validate_pak(data, pak):
    """Problems between skills.json and the pak's spec, independent of the game's tables."""
    problems = []
    learning, ability, damage = (pak.get(t, {}) for t in ("LearningSkill", "BattleAbility", "BattleDamageSource"))
    new = {s["row"]: s for s in data["skills"] if not s["vanilla"] and s["enabled"]}
    for s in data["skills"]:
        if s["vanilla"] and any(s["row"] in pak.get(t, {}) for t in pak):
            problems.append(f"{s['key']}: the pak must not change the game's own row {s['row']}")
    for row, s in new.items():
        for table, rows in (("LearningSkill", learning), ("BattleAbility", ability)):
            if row not in rows or rows[row][0] is None:
                problems.append(f"{s['key']}: the pak adds no {table} row {row}")
        source = ability.get(row, (None, {}))[1].get("ReplaceDamageSourceID")
        if source is not None and source not in damage:
            problems.append(f"{s['key']}: the pak adds no BattleDamageSource row {source}")
    for row in learning:
        if row not in new:
            problems.append(f"the pak adds LearningSkill row {row}, which is no enabled new skill")
    for field in ("UniqueId", "SortId"):
        seen = {}
        for row, (_, values) in ability.items():
            v = values.get(field)
            if v is None:
                problems.append(f"BattleAbility {row}: the pak keeps the cloned row's {field}")
            elif v in seen:
                problems.append(f"BattleAbility {row}: {field} {v} is also {seen[v]}'s")
            else:
                seen[v] = row
    return problems


def validate(data):
    """Problems with the file itself, independent of the game's tables."""
    problems = []
    keys, rows, abilities, damage = set(), set(), {}, set()
    for s in data["skills"]:
        for field in ("key", "row", "name", "vanilla", "enabled", "learn", "sources"):
            if field not in s:
                problems.append(f"{s.get('key', '?')}: missing {field}")
        if s["key"] in keys:
            problems.append(f"{s['key']}: duplicate key")
        keys.add(s["key"])
        if s["row"] in rows:
            problems.append(f"{s['key']}: duplicate row {s['row']}")
        rows.add(s["row"])
        if s["learn"] not in ("hit", "use", "intel"):
            problems.append(f"{s['key']}: learn must be hit, use or intel")
        if s["learn"] == "intel" and s["sources"]:
            problems.append(f"{s['key']}: an intel-only skill has no sources")
        if s["learn"] != "intel" and not s["sources"]:
            problems.append(f"{s['key']}: no sources")
        if not s["row"].startswith("M_CMD_003_atk"):
            problems.append(f"{s['key']}: row {s['row']} is not an Enemy Skill row")
        for src in s["sources"]:
            a = src["ability"]
            if a in abilities:
                problems.append(f"{s['key']}: ability {a} already teaches {abilities[a]}")
            abilities[a] = s["key"]
            if not a.isascii() or " " in a:
                problems.append(f"{s['key']}: ability {a!r} is not a row name")
        for src in s["sources"]:
            for row in src.get("damage", []):
                if abilities.get(row, s["key"]) != s["key"] or row in damage:
                    problems.append(f"{s['key']}: damage row {row} is listed twice")
                damage.add(row)
    return problems


def check_tables(data, folder):
    problems = []
    folder = pathlib.Path(folder)
    learning = rows_of(folder / "LearningSkill.csv")
    ability = rows_of(folder / "BattleAbility.csv")
    regional = set()
    for f in glob.glob(str(folder / "BattleAbility_*.csv")) + glob.glob(str(folder / "regional" / "BattleAbility_*.csv")):
        regional |= rows_of(f)
    hits = set()
    for f in glob.glob(str(folder / "BattleDamageSource*.csv")) + glob.glob(str(folder / "regional" / "BattleDamageSource*.csv")):
        hits |= rows_of(f)
    for s in data["skills"]:
        if s["vanilla"]:
            if s["row"] not in learning:
                problems.append(f"{s['key']}: {s['row']} is not in LearningSkill")
            if s["row"] not in ability:
                problems.append(f"{s['key']}: {s['row']} is not in BattleAbility")
        elif s["row"] in learning or s["row"] in ability:
            problems.append(f"{s['key']}: the game already has a row {s['row']}")
        for src in s["sources"]:
            if src["ability"] not in ability and src["ability"] not in regional:
                problems.append(f"{s['key']}: source {src['ability']} is in no BattleAbility table")
            for row in src.get("damage", []):
                if row not in hits:
                    problems.append(f"{s['key']}: {row} is in no BattleDamageSource table")
    return problems


def render(data):
    skills = [s for s in data["skills"] if s["enabled"]]
    lines = [
        "// Generated by tools/gen_skills.py from data/skills.json; do not edit.",
        f"// {len(skills)} skills enabled, {sum(len(s['sources']) for s in skills if s['learn'] != 'intel')} enemy abilities.",
        "#pragma once",
        "#include <cstdint>",
        "",
        "namespace OGEnemySkill",
        "{",
        "    // Hit: learned when the ability hits a party member who has Enemy Skill equipped. Use: learned when an enemy uses",
        "    // it while a party member in the fight has Enemy Skill equipped (abilities enemies only use on their own side).",
        "    enum class Learn : uint8_t { Hit, Use };",
        "    struct Skill { const wchar_t* row; const char* name; };",
        "    struct Source { const wchar_t* ability; uint8_t skill; Learn learn; };",
        f"    inline constexpr int32_t EnemySkillItem = {int(data['materia']['item'])};   // {data['materia']['row']}",
        "    inline constexpr Skill Skills[] = {",
    ]
    for s in skills:
        lines.append(f'        {{L"{s["row"]}", "{s["name"]}"}},')
    lines.append("    };")
    lines.append("    inline constexpr Source Sources[] = {")
    for i, s in enumerate(skills):
        if s["learn"] == "intel":
            continue
        for src in s["sources"]:
            lines.append(f'        {{L"{src["ability"]}", {i}, {LEARN[s["learn"]]}}},   // {src["enemy"]}: {src["shown_as"]}')
            for row in src.get("damage", []):
                if row == src["ability"]:
                    continue
                lines.append(f'        {{L"{row}", {i}, {LEARN[s["learn"]]}}},   // {src["enemy"]}: {src["shown_as"]}, damage row')
    lines += ["    };", "}"]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    data = load(DATA)
    problems = validate(data) + validate_pak(data, pak_rows())
    if a.tables:
        problems += check_tables(data, a.tables)
    for p in problems:
        print("problem:", p)
    if problems:
        return 1
    text = render(data)
    if a.check:
        current = OUT.read_text(encoding="utf-8").replace("\r\n", "\n") if OUT.exists() else ""
        if current != text:
            print("skills.hpp is out of date: run tools/gen_skills.py")
            return 1
        print("skills.hpp is up to date")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
