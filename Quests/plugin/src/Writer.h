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

// A small worker thread: writes quest_lines.json (so the main thread never touches the disk) and runs delayed jobs.
namespace MLWQ::Writer
{
	struct Npc
	{
		std::string    baseID;  // 6 hex digits, as the Hub names npc files
		std::string    refID;   // 8 hex digits
		std::string    name;
		nlohmann::json lines;   // array, see Lines::ToJson
		nlohmann::json objectives = nlohmann::json::array();  // see QuestFacts::ToJson
		nlohmann::json greeting = nlohmann::json::object();   // {id, quest_name, text} or empty, see Lines::Greeting
		double         gameDay{ -1.0 };  // days passed when listed (ages the quest roles)
		std::string    player;           // the player's name (keeps another character's roles out)
	};

	void Start();

	// Replaces the NPC's entry in quest_lines.json (entries older than two hours are dropped on each write).
	void Put(Npc a_npc);

	// Empties the file (a new game or another save: the lines listed belong to the game left behind).
	void Clear();

	// Worker thread only: replaces a_file in one step, or as soon as no reader holds it open. Newest: the file that has
	// the last text given to Save (the temp file while the replacing still waits).
	void                  Save(const std::filesystem::path& a_file, const std::string& a_text);
	std::filesystem::path Newest(const std::filesystem::path& a_file);

	// Runs a_fn on the worker thread after a_seconds.
	void After(float a_seconds, std::function<void()> a_fn);
}
