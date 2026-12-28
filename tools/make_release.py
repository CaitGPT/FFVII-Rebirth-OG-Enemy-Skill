"""Build the release zip: python tools/make_release.py <folder with OGEnemySkill_P.pak/.ucas/.utoc and rows.bin> [--dll build/native/OGEnemySkill.mod.dll]
       [--starter ../FFVII-Rebirth-Mod-Base/build/starter/d3d9.dll] [--out build/release]

It lays the files out so that a player extracts the zip into the game folder, prints every file's hash, and refuses to overwrite a zip of
the same version (move that one aside first). The starter is the same file in all our mods: give the mod base's released one, don't rebuild it."""
import argparse, hashlib, json, pathlib, sys, zipfile
R = pathlib.Path(__file__).resolve().parents[1]
a = argparse.ArgumentParser(); a.add_argument("pak"); a.add_argument("--dll", default=str(R / "build/native/OGEnemySkill.mod.dll"))
a.add_argument("--starter", default=str(R.parent / "FFVII-Rebirth-Mod-Base/build/starter/d3d9.dll")); a.add_argument("--out", default=str(R / "build/release")); a = a.parse_args()
version = json.loads((R / "package/End/Mods/OGEnemySkill/reFramework.json").read_text(encoding="utf-8"))["version"]
out = pathlib.Path(a.out) / f"OGEnemySkill-v{version}.zip"
if out.exists(): sys.exit(f"{out} exists already")
files = [(p.relative_to(R / "package").as_posix(), p) for p in sorted((R / "package/End").rglob("*")) if p.is_file()]
files += [("End/Mods/OGEnemySkill/OGEnemySkill.mod.dll", pathlib.Path(a.dll)), ("End/Mods/OGEnemySkill/OGEnemySkill-reLink.dll", pathlib.Path(a.dll).with_name("OGEnemySkill-reLink.dll")), ("End/Mods/OGEnemySkill/rows.bin", pathlib.Path(a.pak) / "rows.bin")]
files += [("End/Binaries/Win64/d3d9.dll", pathlib.Path(a.starter))]
files += [(f"End/Content/Paks/~mods/OGEnemySkill_P.{x}", pathlib.Path(a.pak) / f"OGEnemySkill_P.{x}") for x in ("pak", "ucas", "utoc")]
files += [("README-OGEnemySkill.txt", R / "tools/README-in-zip.txt"), ("LICENSE-OGEnemySkill.txt", R / "LICENSE")]
for what, text in (("README-in-zip.txt", (R / "tools/README-in-zip.txt").read_text(encoding="utf-8")), ("dllmain.cpp", (R / "native/src/dllmain.cpp").read_text(encoding="utf-8")),
                   ("OGEnemySkill_P.reFramework.json", (R / "package/End/Content/Paks/~mods/OGEnemySkill_P.reFramework.json").read_text(encoding="utf-8"))):
    if version not in text: sys.exit(f"{what} names another version than {version}")
if version.encode() not in pathlib.Path(a.dll).read_bytes(): sys.exit(f"{a.dll} is another version than {version}: build it again")
out.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for name, path in sorted(files):
        info = zipfile.ZipInfo(name, (2026, 12, 25, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, path.read_bytes()); print(hashlib.sha256(path.read_bytes()).hexdigest()[:16], path.stat().st_size, name)
print(out, out.stat().st_size, hashlib.sha256(out.read_bytes()).hexdigest())
