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

// Quest roles kept at completion: when a story quest (any mod's) is completed, the unique NPCs who filled its aliases
// are written to quest_roles.json with the quest name, the alias name and the game day, so they remember having been
// part of it. Aliases empty when a quest stops, so they are snapshot at every stage of a story quest.
namespace MLWQ::Roles
{
	// Registers the quest stage sink (once, at data loaded).
	void Install();

	// The game day (days passed) and the player's name, written beside each NPC's lines so Mantella's side can age the
	// roles and keep another character's roles out. Main thread only.
	double GameDay();
	std::string PlayerName();

	// The NPC (6-digit base id) has a kept quest role in quest_roles.json (so a new list is worth telling).
	bool Has(const std::string& a_baseID);
}
