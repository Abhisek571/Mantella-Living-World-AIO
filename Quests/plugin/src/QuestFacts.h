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

// What the journal says about an NPC: shown objectives that point at them, and the plan of a quest they travel with.
// Only text the player already sees in the journal is used, so nothing ahead of the player's progress is told.
namespace MLWQ::QuestFacts
{
	enum class Role
	{
		kTarget,     // a shown objective's marker points at this NPC ("Return to Farengar")
		kCompanion,  // the NPC fills an alias of the quest and travels with the player (teammate or follow package)
		kFollower,   // a follower with no quest of their own here: the shown objective of a quest the player tracks
	};

	struct Fact
	{
		std::string questName;
		std::string objective;  // the shown objective text, alias names filled in
		Role        role{ Role::kTarget };
	};

	// Running journal quests only, at most a few facts. Main thread only. a_followerObjective false leaves out the
	// follower's tracked objective (the MLWQ_FollowerObjective switch); target and companion facts stay.
	std::vector<Fact> For(RE::Actor* a_npc, bool a_followerObjective);

	nlohmann::json ToJson(const Fact& a_fact);
}
