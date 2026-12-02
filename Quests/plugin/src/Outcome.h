// MLWQ_Lines - quest dialogue lines for Mantella Living World - Quests
// Copyright (C) 2026 itsPigeon2000
//
// This program is free software: you can redistribute it and/or modify it under the terms
// of the GNU General Public License as published by the Free Software Foundation, either
// version 3 of the License, or (at your option) any later version.
//
// This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY;
// without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
// See the GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License along with this program.
// If not, see <https://www.gnu.org/licenses/>.

#pragma once

// What really changed hands after a fired line: items and gold that went into or out of the player's inventory while
// the line's fragments ran, so the NPC can name what the player truly received instead of guessing.
namespace MLWQ::Outcome
{
	// Registers the container event sink (once, at data loaded).
	void Install();

	// Starts (or restarts) watching the player's inventory; called when a line is fired.
	void Watch();

	// Stops watching and returns what moved, as "received: Golden Claw, 500 Gold; gave: 100 Gold" parts:
	// a_received / a_gave each joined with ", " (empty when nothing moved that way).
	std::pair<std::string, std::string> Take();
}
