// Exports animations, skeletal meshes and skeletons from the game's containers as UEFormat, at Idle priority.
// anim-export <outdir> <package path without extension>...    e.g. End/Content/Motion/Enemy/EN0201_Goblin/Battle00/B_AtkGoblinPunch01
// The AES key comes from FModel's settings and is never printed. Output is game data: keep it out of git.
using System.Text.Json;
using CUE4Parse.Compression; using CUE4Parse.Encryption.Aes; using CUE4Parse.FileProvider; using CUE4Parse.MappingsProvider;
using CUE4Parse.UE4.Assets.Exports.Animation; using CUE4Parse.UE4.Assets.Exports.SkeletalMesh;
using CUE4Parse.UE4.Objects.Core.Misc; using CUE4Parse.UE4.Versions;
using CUE4Parse_Conversion; using CUE4Parse_Conversion.Animations; using CUE4Parse_Conversion.Meshes;
System.Diagnostics.Process.GetCurrentProcess().PriorityClass = System.Diagnostics.ProcessPriorityClass.Idle;
var game = Environment.GetEnvironmentVariable("FF7R_PAKS") ?? throw new Exception("set FF7R_PAKS to the game's Paks folder");
var usmap = Environment.GetEnvironmentVariable("FF7R_USMAP") ?? throw new Exception("set FF7R_USMAP to the game's .usmap");
OodleHelper.Initialize(Environment.GetEnvironmentVariable("FF7R_OODLE") ?? "oo2core_9_win64.dll");
var cfg = JsonDocument.Parse(File.ReadAllText(Environment.ExpandEnvironmentVariables(@"%APPDATA%\FModel\AppSettings.json")));
var key = cfg.RootElement.GetProperty("PerDirectory").EnumerateObject().First().Value.GetProperty("AesKeys").GetProperty("mainKey").GetString()!;
var p = new DefaultFileProvider(game, SearchOption.TopDirectoryOnly, new VersionContainer(EGame.GAME_FinalFantasy7Rebirth), StringComparer.OrdinalIgnoreCase);
p.MappingsContainer = new FileUsmapTypeMappingsProvider(usmap);
p.Initialize(); Console.WriteLine($"mounted {p.SubmitKey(new FGuid(), new FAesKey(key))}, files {p.Files.Count}");
p.PostMount();
var o = new ExporterOptions { AnimFormat = EAnimFormat.UEFormat, MeshFormat = EMeshFormat.UEFormat, LodFormat = ELodFormat.FirstLod, ExportMaterials = Environment.GetEnvironmentVariable("FF7R_MATERIALS") == "1", ExportMorphTargets = false };
var dir = new DirectoryInfo(args[0]); dir.Create();
void Bones(CUE4Parse.UE4.Assets.Exports.UObject e, CUE4Parse.UE4.Assets.Exports.Animation.FReferenceSkeleton r) {
  var bones = r.FinalRefBoneInfo.Select((b, i) => { var t = r.FinalRefBonePose[i]; return new { name = b.Name.Text, parent = b.ParentIndex,
    q = new[] { t.Rotation.X, t.Rotation.Y, t.Rotation.Z, t.Rotation.W }, t = new[] { t.Translation.X, t.Translation.Y, t.Translation.Z }, s = new[] { t.Scale3D.X, t.Scale3D.Y, t.Scale3D.Z } }; });
  var file = Path.Combine(dir.FullName, e.Name + ".bones.json"); File.WriteAllText(file, JsonSerializer.Serialize(bones, new JsonSerializerOptions { WriteIndented = false }));
  Console.WriteLine($"{e.Name}: bones {r.FinalRefBoneInfo.Length} -> {file}");
}
foreach (var path in args.Skip(1)) {
  try {
    foreach (var e in p.LoadPackage(path + ".uasset").GetExports()) {
      string label = "", saved = ""; bool ok;
      switch (e) {
        case UAnimSequence a:
          if (Environment.GetEnvironmentVariable("FF7R_ANIM") != "1") continue; // Rebirth's clips need aclclip instead
          Console.WriteLine($"{a.Name}: frames {a.NumFrames}, {a.SequenceLength:F3} s, codec {a.CompressedDataStructure?.GetType().Name}, tracks {a.GetNumTracks()}, additive {a.AdditiveAnimType}");
          ok = new AnimExporter(a, o).TryWriteToDir(dir, out label, out saved); break;
        case USkeletalMesh m: Bones(m, m.ReferenceSkeleton); ok = new MeshExporter(m, o).TryWriteToDir(dir, out label, out saved); break;
        case USkeleton s: Bones(s, s.ReferenceSkeleton); continue;
        default: continue;
      }
      Console.WriteLine($"{(ok ? "ok  " : "FAIL")} {e.ExportType} {e.Name} -> {saved}");
    }
  } catch (Exception x) { Console.WriteLine($"FAIL {path}: {x}"); }
}
