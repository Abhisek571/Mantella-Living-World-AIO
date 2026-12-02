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

namespace MLWQ::Lines
{
	// What kind of line it is. Service lines (trade, rooms, training, goodbye) are left out unless asked for.
	enum class Kind
	{
		kQuest,    // the owning quest has a journal type: firing it may change a quest stage
		kOther,    // a quest without a journal type (rumours, small talk with a script)
		kService,  // trade, rooms, training, carriages, goodbye
	};

	struct Line
	{
		RE::FormID  info{ 0 };
		RE::FormID  topic{ 0 };
		std::string prompt;     // what the player would pick (the topic text)
		std::string response;   // what the NPC says back (all responses joined)
		std::string quest;      // owning quest editor id
		std::string questName;  // owning quest name
		std::string questType;  // "Main Quest", "Side Quest", ... or "None"
		Kind        kind{ Kind::kOther };
		bool        sayOnce{ false };
		bool        hasChoices{ false };  // invisible continue: the line leads straight on to follow-up choices
		std::string speech;     // "persuade", "intimidate" or "bribe" for a Speech check line, else empty
		std::int32_t playerGold{ -1 };  // bribe lines: the gold the player holds now
		std::string overheardBy;  // guild secret line: an outsider within earshot (Mantella's side holds the line back)
	};

	// The lines the player would see at the top of the dialogue menu with this NPC right now: top-level player
	// dialogue branches of running quests, the first info of each starting topic whose conditions pass with the NPC
	// as subject and the player as target. Main thread only.
	std::vector<Line> Available(RE::Actor* a_npc, bool a_includeService);

	// The line as JSON, the way the file and GetAvailableLines write it.
	nlohmann::json ToJson(const Line& a_line, int a_number);

	// Fires an info the way the dialogue menu would after the NPC said it: marks a Say Once info as said, then sends
	// the engine's TESTopicInfoEvent begin and (after a_endDelay seconds) end for it, which run its begin and end
	// Papyrus fragments. Refused (false) unless the info is one of the NPC's available lines now. Main thread only.
	bool Fire(RE::Actor* a_npc, RE::FormID a_info, bool a_includeService, float a_endDelay);

	// Papyrus natives (script MLWQ_Native).
	bool RegisterFunctions(RE::BSScript::IVirtualMachine* a_vm);
}
