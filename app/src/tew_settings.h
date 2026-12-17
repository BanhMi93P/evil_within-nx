#pragma once

#include <cstdint>

namespace tew {

// Register The Evil Within's real-time resolution and graphics rows in the (+)+(-) game menu.
void RegisterGameMenuRows();

// Set TEW's boot-time world shadow atlas size (r_sb_imageSize) once before sub_826298C8 runs.
void ApplyBootShadowSize(uint8_t* guest_base);

// Apply live graphics CVars directly to TEW's guest CVar structs once per swapped frame.
void ApplyLiveSettings(uint8_t* guest_base);

}  // namespace tew
