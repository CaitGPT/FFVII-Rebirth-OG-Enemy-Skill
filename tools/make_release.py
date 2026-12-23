"""Build the release zip from the built files: python tools/make_release.py <folder with OGEnemySkill_P.pak/.ucas/.utoc and rows.bin> [--dll build/native/Release/main.dll]

It lays the files out so that a player extracts the zip into the game folder, prints every file's hash, and refuses to overwrite a zip of
the same version (move that one aside first)."""
import argparse, hashlib, json, pathlib, sys, zipfile
R = pathlib.Path(__file__).resolve().parents[1]
a = argparse.ArgumentParser(); a.add_argument("pak"); a.add_argument("--dll", default=str(R / "build/native/Release/main.dll")); a = a.parse_args()
version = json.loads((R / "package/End/Mods/OGEnemySkill/reFramework.json").read_text(encoding="utf-8"))["version"]
out = R / "build/release" / f"OGEnemySkill-v{version}.zip"
if out.exists(): sys.exit(f"{out} exists already")
files = [(p.relative_to(R / "package").as_posix(), p) for p in sorted((R / "package/End").rglob("*")) if p.is_file()]
files += [("End/Binaries/Win64/ue4ss/Mods/OGEnemySkill/dlls/main.dll", pathlib.Path(a.dll)), ("End/Binaries/Win64/ue4ss/Mods/OGEnemySkill/rows.bin", pathlib.Path(a.pak) / "rows.bin")]
files += [(f"End/Content/Paks/~mods/OGEnemySkill_P.{x}", pathlib.Path(a.pak) / f"OGEnemySkill_P.{x}") for x in ("pak", "ucas", "utoc")]
files += [("README-OGEnemySkill.txt", R / "tools/README-in-zip.txt"), ("LICENSE-OGEnemySkill.txt", R / "LICENSE")]
if version not in (R / "tools/README-in-zip.txt").read_text(encoding="utf-8"): sys.exit("README-in-zip.txt names another version")
out.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for name, path in sorted(files):
        info = zipfile.ZipInfo(name, (2026, 12, 22, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, path.read_bytes()); print(hashlib.sha256(path.read_bytes()).hexdigest()[:16], path.stat().st_size, name)
print(out, out.stat().st_size, hashlib.sha256(out.read_bytes()).hexdigest())
