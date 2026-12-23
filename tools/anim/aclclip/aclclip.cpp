// aclclip decode <clip.acl> <out.bin>    |    aclclip encode <in.bin> <out.acl>
// Reads and writes ACL 1.3 "uniformly sampled" clips, the codec FFVII Rebirth uses for bone animation.
// decode out: u32 tracks, u32 samples, f32 rate, then samples*tracks*10 f32 (quat xyzw, translation, scale).
// encode in:  u32 bones, u32 tracks, u32 samples, f32 rate, then per bone i32 parent, i32 track (-1 none), f32 shell distance,
//             f32[7] bind (quat, translation); then samples*tracks*10 f32 as above. Settings are the ACL plugin's defaults.
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <windows.h>
#include "acl/core/ansi_allocator.h"
#include "acl/core/compressed_clip.h"
#include "acl/algorithm/uniformly_sampled/encoder.h"
#include "acl/algorithm/uniformly_sampled/decoder.h"
#include "acl/compression/skeleton_error_metric.h"
#include "acl/compression/utils.h"
using namespace acl;
static std::vector<uint8_t> load(const char* p) { FILE* f = fopen(p, "rb"); if (!f) { perror(p); exit(2); } fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f); std::vector<uint8_t> b(n); if (fread(b.data(), 1, n, f) != (size_t)n) exit(2); fclose(f); return b; }
static void save(const char* p, const void* d, size_t n) { FILE* f = fopen(p, "wb"); if (!f || fwrite(d, 1, n, f) != n) { perror(p); exit(2); } fclose(f); }
struct Writer : OutputWriter {
  float* o;
  void write_bone_rotation(uint16_t b, const Quat_32& q) { float* p = o + b * 10; p[0] = quat_get_x(q); p[1] = quat_get_y(q); p[2] = quat_get_z(q); p[3] = quat_get_w(q); }
  void write_bone_translation(uint16_t b, const Vector4_32& v) { vector_unaligned_write3(v, o + b * 10 + 4); }
  void write_bone_scale(uint16_t b, const Vector4_32& v) { vector_unaligned_write3(v, o + b * 10 + 7); }
};
typedef uniformly_sampled::DecompressionContext<uniformly_sampled::DebugDecompressionSettings> Ctx;
static int decode(const char* in, const char* out) {
  auto raw = load(in); void* m = _aligned_malloc(raw.size() + 64, 64); memcpy(m, raw.data(), raw.size());
  const CompressedClip* c = (const CompressedClip*)m; ErrorResult e = c->is_valid(true); if (!e.empty()) { printf("invalid clip: %s\n", e.c_str()); return 1; }
  const ClipHeader& h = get_clip_header(*c); uint32_t tracks = h.num_bones, n = h.num_samples; float rate = h.sample_rate;
  printf("tracks %u samples %u rate %.3f segments %u rot %d trans %d scale %d has_scale %d bytes %u\n", tracks, n, rate, h.num_segments, (int)h.rotation_format, (int)h.translation_format, (int)h.scale_format, (int)h.has_scale, c->get_size());
  std::vector<float> o(3 + size_t(n) * tracks * 10); ((uint32_t*)o.data())[0] = tracks; ((uint32_t*)o.data())[1] = n; o[2] = rate;
  Ctx* ctx = new (_aligned_malloc(sizeof(Ctx), 64)) Ctx(); ctx->initialize(*c); Writer w; float dur = calculate_duration(n, rate);
  for (uint32_t i = 0; i < n; ++i) { w.o = o.data() + 3 + size_t(i) * tracks * 10; for (uint32_t t = 0; t < tracks; ++t) w.o[t*10+7] = w.o[t*10+8] = w.o[t*10+9] = 1.f;
    float t = float(i) / rate; if (t > dur) t = dur; ctx->seek(t, SampleRoundingPolicy::Nearest); ctx->decompress_pose(w); }
  save(out, o.data(), o.size() * 4); return 0;
}
static int encode(const char* in, const char* out) {
  auto raw = load(in); const uint32_t* u = (const uint32_t*)raw.data(); uint32_t nb = u[0], nt = u[1], n = u[2]; float rate = *(const float*)(u + 3);
  struct B { int32_t parent, track; float shell; float q[4], t[3]; }; const B* bs = (const B*)(u + 4); const float* s = (const float*)(bs + nb);
  if (raw.size() != 16 + nb * sizeof(B) + size_t(n) * nt * 40) { printf("bad input size\n"); return 1; }
  ANSIAllocator a; std::vector<RigidBone> bones(nb);
  for (uint32_t i = 0; i < nb; ++i) { bones[i].parent_index = bs[i].parent < 0 ? k_invalid_bone_index : (uint16_t)bs[i].parent; bones[i].vertex_distance = bs[i].shell;
    bones[i].bind_transform = transform_set(quat_normalize(quat_set((double)bs[i].q[0], (double)bs[i].q[1], (double)bs[i].q[2], (double)bs[i].q[3])), vector_set((double)bs[i].t[0], (double)bs[i].t[1], (double)bs[i].t[2]), vector_set(1.0)); }
  RigidSkeleton sk(a, bones.data(), (uint16_t)nb); AnimationClip clip(a, sk, n, rate, String(a, "clip")); AnimatedBone* ab = clip.get_bones();
  for (uint32_t i = 0; i < nb; ++i) { ab[i].output_index = bs[i].track < 0 ? k_invalid_bone_index : (uint16_t)bs[i].track;
    for (uint32_t k = 0; k < n; ++k) { const RigidBone& rb = sk.get_bone((uint16_t)i);
      if (bs[i].track < 0) { ab[i].rotation_track.set_sample(k, rb.bind_transform.rotation); ab[i].translation_track.set_sample(k, rb.bind_transform.translation); ab[i].scale_track.set_sample(k, vector_set(1.0)); continue; }
      const float* p = s + (size_t(k) * nt + bs[i].track) * 10;
      ab[i].rotation_track.set_sample(k, quat_normalize(quat_set((double)p[0], (double)p[1], (double)p[2], (double)p[3]))); ab[i].translation_track.set_sample(k, vector_set((double)p[4], (double)p[5], (double)p[6])); ab[i].scale_track.set_sample(k, vector_set((double)p[7], (double)p[8], (double)p[9])); } }
  CompressionSettings st = get_default_compression_settings(); TransformErrorMetric em; st.error_metric = &em; st.error_threshold = 0.01f;
  OutputStats stats; CompressedClip* cc = nullptr; ErrorResult e = uniformly_sampled::compress_clip(a, clip, st, cc, stats); if (!e.empty()) { printf("compress failed: %s\n", e.c_str()); return 1; }
  Ctx* ctx = new (_aligned_malloc(sizeof(Ctx), 64)) Ctx(); ctx->initialize(*cc); BoneError be = calculate_compressed_clip_error(a, clip, em, *ctx);
  printf("bytes %u, worst error %.4f cm (bone %u at %.3f s)\n", cc->get_size(), be.error, be.index, be.sample_time); save(out, cc, cc->get_size()); a.deallocate(cc, cc->get_size()); return 0;
}
int main(int c, char** v) { SetPriorityClass(GetCurrentProcess(), IDLE_PRIORITY_CLASS); if (c == 4 && !strcmp(v[1], "decode")) return decode(v[2], v[3]); if (c == 4 && !strcmp(v[1], "encode")) return encode(v[2], v[3]); puts("aclclip decode|encode <in> <out>"); return 2; }
