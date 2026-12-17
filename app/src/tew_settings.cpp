#include "tew_settings.h"

#include <algorithm>
#include <atomic>
#include <bit>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include <rex/cvar.h>
#include <rex/logging.h>
#include <rex/system/xmemory.h>

#include "game_menu.h"

// Real-time TEW graphics CVars persisted to evil_within-nx.toml and synced to guest RAM.
REXCVAR_DEFINE_STRING(tew_char_shadows, "512", "EvilWithin/Graphics",
                      "Character/NPC/Enemy shadow map size (Off, 256, 384, 512, 768). Real-time");
REXCVAR_DEFINE_STRING(tew_env_shadows, "1344", "EvilWithin/Graphics",
                      "World/Environment shadow atlas size (Off, 256, 512, 768, 1024, 1344). Real-time");
REXCVAR_DEFINE_BOOL(tew_lantern_shadow, true, "EvilWithin/Graphics",
                    "Lantern shadow casting (true = on, false = skip lantern shadows). Real-time");
REXCVAR_DEFINE_STRING(tew_film_grain, "100", "EvilWithin/Graphics",
                      "Film grain / screen noise amount (Off, 50, 100). Real-time");
REXCVAR_DEFINE_INT32(tew_lod_down, 0, "EvilWithin/Graphics",
                     "Model LOD reduction level (0 = default, 1..3 = lower detail for higher CPU/GPU FPS). Real-time")
    .range(0, 3);
REXCVAR_DEFINE_BOOL(tew_foliage, true, "EvilWithin/Graphics",
                    "Render foliage meshes (false = skip foliage to save CPU/GPU). Real-time");
REXCVAR_DEFINE_BOOL(tew_instances, true, "EvilWithin/Graphics",
                    "Render secondary instanced props (false = skip instances to save CPU/GPU). Real-time");
REXCVAR_DEFINE_BOOL(tew_vfx, true, "EvilWithin/Graphics",
                    "Render particle VFX effects (false = skip VFX to save CPU/GPU). Real-time");
REXCVAR_DEFINE_BOOL(tew_decals, true, "EvilWithin/Graphics",
                    "Render surface decals (false = skip decals to save CPU/GPU). Real-time");
REXCVAR_DEFINE_BOOL(tew_glare, true, "EvilWithin/Graphics",
                    "Render bloom/glare post-process (false = skip glare to save GPU). Real-time");
REXCVAR_DEFINE_BOOL(tew_lpp_blur, true, "EvilWithin/Graphics",
                    "Light Pre-Pass blur filter pass (false = skip blur pass to save GPU). Real-time");
REXCVAR_DEFINE_BOOL(tew_letterbox, true, "EvilWithin/Graphics",
                    "2.35:1 cinematic black bars (false = full 16:9 image). Real-time");
REXCVAR_DEFINE_INT32(tew_vt_ppf, 16, "EvilWithin/Graphics",
                     "MegaTexture virtual texture pages transcoded per frame (16 = default, 8 = balanced, 4 = low CPU). Real-time")
    .range(1, 32);

namespace tew {
namespace {

// Verified TEW Xbox 360 guest addresses (out/renut_image.bin + app/generated).
constexpr uint32_t kCvarShadowImageSize = 0x83A4B8B0u;    // r_sb_imageSize (def 1344, <=1344)
constexpr uint32_t kAddrCharShadowSize = 0x83A4B90Cu;     // plain be_s32 static int (def 512, read in sub_825A5238)
constexpr uint32_t kCvarShadows = 0x839FC5F8u;            // r_shadows (def 1)
constexpr uint32_t kCvarShadowSkipGen = 0x83A4B708u;      // r_sb_skipGeneration (def 0)
constexpr uint32_t kCvarModelsCastShadow = 0x83AAFDA8u;   // pm_modelsCastShadow (def 1)
constexpr uint32_t kCvarSkipLanternShadow = 0x839E9758u;  // r_skipLanternShadow (def 0)
constexpr uint32_t kCvarScreenGrainAmount = 0x839EAA60u;  // r_screenGrainAmount (def 1.0f)
constexpr uint32_t kCvarLodLevelDown = 0x839E97A8u;       // r_lodLevelDown (def 0)
constexpr uint32_t kCvarSkipFoliage = 0x839E9C10u;        // r_skipFoliage (def 0)
constexpr uint32_t kCvarSkipInstance = 0x839E9C60u;       // r_skipInstance (def 0)
constexpr uint32_t kCvarVfxSkip = 0x839DE418u;            // tng_vfx_skip (def 0)
constexpr uint32_t kCvarVfxSkipDecals = 0x839DEAA8u;      // tng_vfx_skipDecals (def 0)
constexpr uint32_t kCvarSkipGlare = 0x839FC648u;          // r_skipGlare (def 0)
constexpr uint32_t kCvarLppBlurRepeat = 0x839E9B38u;      // r_lpp_BlurRepeat (def 1)
constexpr uint32_t kCvarLetterBoxMode = 0x839DD388u;      // r_letterBoxMode (def 1)
constexpr uint32_t kCvarVtMaxPPF = 0x83A4A580u;           // vt_maxPPF (def 16)

// idCVar layout offsets: +32 integerValue, +36 floatValue, +52 flags (bit 17 = 0x20000 CVAR_MODIFIED).
constexpr uint32_t kOffInt = 32;
constexpr uint32_t kOffFloat = 36;
constexpr uint32_t kOffFlags = 52;
constexpr uint32_t kCvarModifiedBit = 0x20000u;

inline uint32_t ReadBe32(const uint8_t* base, uint32_t va) {
  uint32_t raw;
  std::memcpy(&raw, base + va, 4);
  return std::byteswap(raw);
}

inline void WriteBe32(uint8_t* base, uint32_t va, uint32_t val) {
  const uint32_t raw = std::byteswap(val);
  std::memcpy(base + va, &raw, 4);
}

bool WriteIdCVar(uint8_t* base, uint32_t va, int32_t iv, float fv) {
  const uint32_t want_i = static_cast<uint32_t>(iv);
  const uint32_t want_f = std::bit_cast<uint32_t>(fv);
  const uint32_t cur_i = ReadBe32(base, va + kOffInt);
  const uint32_t cur_f = ReadBe32(base, va + kOffFloat);
  if (cur_i == want_i && cur_f == want_f)
    return false;
  WriteBe32(base, va + kOffInt, want_i);
  WriteBe32(base, va + kOffFloat, want_f);
  const uint32_t flags = ReadBe32(base, va + kOffFlags);
  if ((flags & kCvarModifiedBit) == 0)
    WriteBe32(base, va + kOffFlags, flags | kCvarModifiedBit);
  rex::memory::MarkStoreCardsAt(base, va, 64);
  return true;
}

bool WriteIdCVarInt(uint8_t* base, uint32_t va, int32_t iv) {
  return WriteIdCVar(base, va, iv, static_cast<float>(iv));
}

bool WriteGuestS32(uint8_t* base, uint32_t va, int32_t iv) {
  const uint32_t want = static_cast<uint32_t>(iv);
  if (ReadBe32(base, va) == want)
    return false;
  WriteBe32(base, va, want);
  rex::memory::MarkStoreCardsAt(base, va, 4);
  return true;
}

bool ParseShadowSize(const std::string& v, int32_t def_val, int32_t& out_size) {
  if (v == "Off" || v == "off" || v == "0") {
    out_size = 0;
    return false;
  }
  const int32_t parsed = std::atoi(v.c_str());
  if (parsed < 256) {
    out_size = def_val;
    return true;
  }
  out_size = std::clamp(parsed, 256, 1344);
  return true;
}

float ParseGrainAmount(const std::string& v) {
  if (v == "Off" || v == "off" || v == "0")
    return 0.0f;
  if (v == "50" || v == "0.5")
    return 0.5f;
  return 1.0f;
}

blur::GameMenuDialog::Choice MakeChoice(std::string label, std::string val) {
  blur::GameMenuDialog::Choice c;
  c.label = std::move(label);
  c.raw = val;
  c.toml = std::move(val);
  return c;
}

blur::GameMenuDialog::Choice MakeQuotedChoice(std::string label, std::string val) {
  blur::GameMenuDialog::Choice c;
  c.label = std::move(label);
  c.raw = val;
  c.toml = "\"" + val + "\"";
  return c;
}

blur::GameMenuDialog::Setting MakeRow(std::string label, std::string key, std::string help,
                                      std::vector<blur::GameMenuDialog::Choice> choices, int def) {
  blur::GameMenuDialog::Setting x;
  x.label = std::move(label);
  x.key = std::move(key);
  x.help = std::move(help);
  x.restart = false;
  x.always_in_file = true;
  x.apply_on_close = false;
  x.choices = std::move(choices);
  x.default_choice = def;
  return x;
}

}  // namespace

void ApplyLiveSettings(uint8_t* guest_base) {
  if (!guest_base)
    return;

  // Guard against early boot before TEW's static idCVar constructors finish initializing r_sb_imageSize.
  const int32_t boot_sb_size = static_cast<int32_t>(ReadBe32(guest_base, kCvarShadowImageSize + kOffInt));
  if (boot_sb_size < 256 || boot_sb_size > 4096)
    return;

  static std::atomic<bool> s_attached{false};
  const bool first_attach = !s_attached.exchange(true, std::memory_order_relaxed);
  if (first_attach)
    REXLOG_INFO("[tew] live settings attached (r_sb_imageSize={})", boot_sb_size);

  int32_t env_size = 1344;
  const bool env_on = ParseShadowSize(REXCVAR_GET(tew_env_shadows), 1344, env_size);
  int32_t char_size = 512;
  const bool char_on = ParseShadowSize(REXCVAR_GET(tew_char_shadows), 512, char_size);
  if (env_on)
    char_size = std::min(char_size, env_size);

  bool changed = false;
  changed |= WriteIdCVarInt(guest_base, kCvarShadows, env_on ? 1 : 0);
  changed |= WriteIdCVarInt(guest_base, kCvarShadowSkipGen, env_on ? 0 : 1);
  if (env_on)
    changed |= WriteIdCVarInt(guest_base, kCvarShadowImageSize, env_size);

  changed |= WriteIdCVarInt(guest_base, kCvarModelsCastShadow, char_on ? 1 : 0);
  if (char_on)
    changed |= WriteGuestS32(guest_base, kAddrCharShadowSize, char_size);

  changed |= WriteIdCVarInt(guest_base, kCvarSkipLanternShadow, REXCVAR_GET(tew_lantern_shadow) ? 0 : 1);

  const float grain = ParseGrainAmount(REXCVAR_GET(tew_film_grain));
  changed |= WriteIdCVar(guest_base, kCvarScreenGrainAmount, grain >= 0.99f ? 1 : 0, grain);

  changed |= WriteIdCVarInt(guest_base, kCvarLodLevelDown, std::clamp(REXCVAR_GET(tew_lod_down), 0, 3));
  changed |= WriteIdCVarInt(guest_base, kCvarSkipFoliage, REXCVAR_GET(tew_foliage) ? 0 : 1);
  changed |= WriteIdCVarInt(guest_base, kCvarSkipInstance, REXCVAR_GET(tew_instances) ? 0 : 1);
  changed |= WriteIdCVarInt(guest_base, kCvarVfxSkip, REXCVAR_GET(tew_vfx) ? 0 : 1);
  changed |= WriteIdCVarInt(guest_base, kCvarVfxSkipDecals, REXCVAR_GET(tew_decals) ? 0 : 1);
  changed |= WriteIdCVarInt(guest_base, kCvarSkipGlare, REXCVAR_GET(tew_glare) ? 0 : 1);
  changed |= WriteIdCVarInt(guest_base, kCvarLppBlurRepeat, REXCVAR_GET(tew_lpp_blur) ? 1 : 0);
  changed |= WriteIdCVarInt(guest_base, kCvarLetterBoxMode, REXCVAR_GET(tew_letterbox) ? 1 : 0);
  changed |= WriteIdCVarInt(guest_base, kCvarVtMaxPPF, std::clamp(REXCVAR_GET(tew_vt_ppf), 1, 32));

  if (changed && !first_attach) {
    REXLOG_INFO(
        "[tew] live settings updated: world_shadows={} char_shadows={} lantern={} grain={} lod={} "
        "foliage={} props={} vfx={} decals={} glare={} lpp_blur={} letterbox={} vt_ppf={}",
        env_on ? env_size : 0, char_on ? char_size : 0, REXCVAR_GET(tew_lantern_shadow), grain,
        REXCVAR_GET(tew_lod_down), REXCVAR_GET(tew_foliage), REXCVAR_GET(tew_instances),
        REXCVAR_GET(tew_vfx), REXCVAR_GET(tew_decals), REXCVAR_GET(tew_glare),
        REXCVAR_GET(tew_lpp_blur), REXCVAR_GET(tew_letterbox), REXCVAR_GET(tew_vt_ppf));
  }
}

void RegisterGameMenuRows() {
  blur::SetGameMenuRows([](std::vector<blur::GameMenuDialog::Setting>& s, int /*lang*/, const std::string& /*file*/) {
    // Replace resolution choices with exact TEW real-time options: 540p, 600p (1072x603), 720p.
    for (auto& x : s) {
      if (x.key == "banjo_renut_render_height_handheld" || x.key == "banjo_renut_render_height_docked") {
        x.choices = {MakeChoice("540p (960x540)", "540"), MakeChoice("600p (1072x603)", "603"),
                     MakeChoice("720p (1280x720)", "720")};
        x.default_choice = 2;
        x.apply_on_close = true;
      } else if (x.key == "input_menu_combo") {
        x.default_choice = 0;  // (+)+(-) is choice 0 in game_menu.cpp
      }
    }

    // Remove dynamic resolution / SMAA / LSFG / 4-core rows that aren't used or could confuse TEW users.
    std::erase_if(s, [](const blur::GameMenuDialog::Setting& x) {
      return x.key == "banjo_renut_dynamic_resolution_handheld" ||
             x.key == "banjo_renut_dynamic_resolution_docked" ||
             x.key == "renut_lsfg_mode" || x.key == "renut_lsfg_performance" ||
             x.key == "four_core_mode" ||
             x.key == "msaa_level" || x.key == "msaa_level_handheld" || x.key == "msaa_level_docked" ||
             x.key == "banjo_renut_smaa" || x.key == "banjo_renut_smaa_handheld" ||
             x.key == "banjo_renut_smaa_docked" || x.key == "renut_aa_handheld" ||
             x.key == "renut_aa_docked";
    });

    auto on_off = [] {
      return std::vector<blur::GameMenuDialog::Choice>{MakeChoice("On", "true"), MakeChoice("Off", "false")};
    };

    std::vector<blur::GameMenuDialog::Setting> tew_rows;
    tew_rows.push_back(MakeRow(
        "Char / NPC Shadows", "tew_char_shadows",
        "Character, NPC & enemy dynamic shadow size (pm_modelsCastShadow + dynamic shadow size). Real-time.",
        {MakeQuotedChoice("Off", "Off"), MakeQuotedChoice("256", "256"), MakeQuotedChoice("384", "384"),
         MakeQuotedChoice("512 (Default)", "512"), MakeQuotedChoice("768", "768")},
        3));
    tew_rows.push_back(MakeRow(
        "World Shadows", "tew_env_shadows",
        "Environment & world shadow atlas resolution (r_shadows + r_sb_imageSize). Real-time.",
        {MakeQuotedChoice("Off", "Off"), MakeQuotedChoice("256", "256"), MakeQuotedChoice("512", "512"),
         MakeQuotedChoice("768", "768"), MakeQuotedChoice("1024", "1024"), MakeQuotedChoice("1344 (Default)", "1344")},
        5));
    tew_rows.push_back(MakeRow(
        "Lantern Shadow", "tew_lantern_shadow",
        "Cast shadows from player lantern light (r_skipLanternShadow). Real-time.",
        on_off(), 0));
    tew_rows.push_back(MakeRow(
        "Film Grain", "tew_film_grain",
        "Screen noise / film grain intensity (r_screenGrainAmount). Real-time.",
        {MakeQuotedChoice("Off", "Off"), MakeQuotedChoice("50%", "50"), MakeQuotedChoice("100% (Default)", "100")},
        2));
    tew_rows.push_back(MakeRow(
        "Model LOD (CPU)", "tew_lod_down",
        "Lower mesh & skinning detail to reduce CPU/GPU load (r_lodLevelDown). Real-time.",
        {MakeChoice("Default (0)", "0"), MakeChoice("Medium (1)", "1"),
         MakeChoice("Low (2)", "2"), MakeChoice("Lowest (3)", "3")},
        0));
    tew_rows.push_back(MakeRow(
        "Foliage (CPU/GPU)", "tew_foliage",
        "Render trees, grass and bushes (r_skipFoliage). Real-time.",
        on_off(), 0));
    tew_rows.push_back(MakeRow(
        "World Props (CPU/GPU)", "tew_instances",
        "Render secondary instanced static objects (r_skipInstance). Real-time.",
        on_off(), 0));
    tew_rows.push_back(MakeRow(
        "VFX Particles (CPU/GPU)", "tew_vfx",
        "Render dust, blood, sparks and volumetric particles (tng_vfx_skip). Real-time.",
        on_off(), 0));
    tew_rows.push_back(MakeRow(
        "Decals (CPU/GPU)", "tew_decals",
        "Render blood & bullet decals (tng_vfx_skipDecals). Real-time.",
        on_off(), 0));
    tew_rows.push_back(MakeRow(
        "Glare / Bloom (GPU)", "tew_glare",
        "Render lens glare and bloom post-processing (r_skipGlare). Real-time.",
        on_off(), 0));
    tew_rows.push_back(MakeRow(
        "Lighting Blur (GPU)", "tew_lpp_blur",
        "Light pre-pass blur filter (r_lpp_BlurRepeat). Real-time.",
        on_off(), 0));
    tew_rows.push_back(MakeRow(
        "Letterbox Bars", "tew_letterbox",
        "2.35:1 cinematic black bars (Off = full 16:9 viewport, r_letterBoxMode). Real-time.",
        on_off(), 0));
    tew_rows.push_back(MakeRow(
        "MegaTex Speed (CPU)", "tew_vt_ppf",
        "Virtual texture pages decoded per frame (vt_maxPPF). Lower reduces CPU spikes.",
        {MakeChoice("16 (Default)", "16"), MakeChoice("8 (Balanced)", "8"), MakeChoice("4 (Low CPU)", "4")},
        0));

    // Insert TEW graphics rows right after upscale / resolution rows.
    auto it = s.end();
    for (auto p = s.begin(); p != s.end(); ++p) {
      if (p->key == "banjo_renut_upscale_filter" || p->key == "banjo_renut_render_height_docked" ||
          p->key == "banjo_renut_render_height_handheld") {
        it = std::next(p);
      }
    }
    s.insert(it, std::make_move_iterator(tew_rows.begin()), std::make_move_iterator(tew_rows.end()));
  });
}

}  // namespace tew
