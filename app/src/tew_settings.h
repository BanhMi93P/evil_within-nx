#pragma once

#include <cstdint>

namespace tew {

// Register The Evil Within's real-time resolution and graphics rows in the (+)+(-) game menu.
void RegisterGameMenuRows();

// Apply live graphics CVars directly to TEW's guest CVar structs once per swapped frame.
void ApplyLiveSettings(uint8_t* guest_base);

}  // namespace tew
