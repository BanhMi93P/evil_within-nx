#pragma once
// prototype-nx (2026-12-05, the user: "add LSFG and Renut's menu with an option to turn it off", with colosia-nx's
// settings: the performance network, flow 1/4): frame generation at the present (lsfg_present.cpp).
#include <cstdint>
#include <string>
#include <deko3d.h>

namespace plume {
struct Deko3DSwapChain;
}

namespace renut::gpu::lsfg_present {
// Render thread, before a present: 1 when this present goes through frame generation (renut_lsfg_mode on and Renut's
// menu closed), else 0.
uint32_t Planned(bool unused, uint32_t swap_images);
// The present thread has presented since the last Drain (Renut must not acquire a swap image until Drain).
bool Active();
// Render thread, before Renut acquires a swap image itself or rebuilds the swap chain: every job presented, the present
// queue idle, the swap interval 1 again.
void Drain();
// The thread that owns Renut's queue, after the frame's submit: Renut's picture in 'real' (the swap chain's size and
// format) through the generator to the present thread (colosia-nx's presentation).
void SubmitFrame(plume::Deko3DSwapChain *swap, const DkImage &real);
// On-Switch Lossless.dll preparer: checks cache / starts background compile when mode > 0 and cache is missing.
void KickPrepareIfNeeded();
// Short status line for the + / - Settings menu footer.
std::string StatusText();
// Rolling output and real frame rates while LSFG is presenting generated frames (0 when inactive).
float ShownFps();
float RealFps();
}  // namespace renut::gpu::lsfg_present
