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

#include "Roles.h"
#include "Writer.h"

namespace MLWQ::Roles
{
	namespace
	{
		const std::filesystem::path kFile{ L"Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/quest_roles.json" };
		constexpr std::size_t kMaxPerNpc = 2;
		constexpr double      kMaxDays = 30.0;
		constexpr float       kCheckDelay = 2.0f;  // seconds after a stage, for the quest's completion to be set

		struct Member
		{
			std::string baseID;  // 6 hex digits, as the Hub names npc files
			std::string alias;   // the alias name: Questgiver, Victim, ...
		};

		std::mutex                                           g_lock;
		std::unordered_map<RE::FormID, std::vector<Member>> g_snapshots;  // quest -> unique NPCs in its aliases
		std::unordered_set<std::string>                      g_withRoles;  // base ids in quest_roles.json

		void Remember(const nlohmann::json& a_npcs)
		{
			std::scoped_lock guard(g_lock);
			g_withRoles.clear();
			for (const auto& [base, roles] : a_npcs.items()) {
				if (roles.is_array() && !roles.empty()) {
					g_withRoles.insert(base);
				}
			}
		}

		// Story quests only: radiant jobs (Miscellaneous), dialogue and system quests (no journal type) hold aliases
		// too, and would put every guard and innkeeper "in a quest".
		bool StoryQuest(const RE::TESQuest* a_quest)
		{
			using T = RE::QUEST_DATA::Type;
			const auto type = a_quest ? a_quest->GetType() : T::kNone;
			return type != T::kNone && type != T::kMiscellaneous;
		}

		std::vector<Member> Snapshot(RE::TESQuest* a_quest)
		{
			std::vector<Member> out;
			for (auto* alias : a_quest->aliases) {
				if (!alias) {
					continue;
				}
				const auto ref = a_quest->GetAliasedRef(alias->aliasID).get();
				auto*      actor = ref ? ref->As<RE::Actor>() : nullptr;
				auto*      base = actor ? actor->GetActorBase() : nullptr;
				if (!actor || actor->IsPlayerRef() || !base || !base->IsUnique()) {
					continue;
				}
				out.push_back({ std::format("{:06X}", base->GetFormID() & 0xFFFFFF), alias->aliasName.c_str() ? alias->aliasName.c_str() : "" });
			}
			return out;
		}

		nlohmann::json Load()
		{
			std::ifstream in(kFile, std::ios::binary);
			if (!in) {
				return nlohmann::json::object();
			}
			auto doc = nlohmann::json::parse(in, nullptr, false);
			return doc.is_object() ? doc : nlohmann::json::object();
		}

		void Save(const nlohmann::json& a_doc)
		{
			std::error_code ec;
			std::filesystem::create_directories(kFile.parent_path(), ec);
			auto tmp = kFile;
			tmp += L".tmp";
			{
				std::ofstream out(tmp, std::ios::binary | std::ios::trunc);
				if (!out) {
					logger::warn("cannot write {}", tmp.string());
					return;
				}
				out << a_doc.dump(1, ' ', false, nlohmann::json::error_handler_t::replace);
			}
			std::filesystem::rename(tmp, kFile, ec);
			if (ec) {
				logger::warn("cannot replace {}: {}", kFile.string(), ec.message());
			}
		}

		// Worker thread: adds the quest to each member's roles (once per quest), newest first, at most kMaxPerNpc,
		// dropping roles older than kMaxDays.
		void Record(std::vector<Member> a_members, std::string a_quest, double a_day, std::string a_player)
		{
			auto doc = Load();
			auto& npcs = doc["npcs"];
			if (!npcs.is_object()) {
				npcs = nlohmann::json::object();
			}
			for (const auto& member : a_members) {
				auto& roles = npcs[member.baseID];
				auto  kept = nlohmann::json::array();
				kept.push_back({ { "quest_name", a_quest }, { "role", member.alias }, { "day", a_day }, { "player", a_player } });
				for (const auto& role : roles.is_array() ? roles : nlohmann::json::array()) {
					const bool same = role.value("quest_name", "") == a_quest && role.value("player", "") == a_player;
					const bool fresh = a_day - role.value("day", -1.0e9) <= kMaxDays;
					if (!same && fresh && kept.size() < kMaxPerNpc) {
						kept.push_back(role);
					}
				}
				roles = std::move(kept);
			}
			Save(doc);
			Remember(npcs);
		}

		// Main thread, a little after a stage: a completed quest's members get the role.
		void CheckCompleted(RE::FormID a_quest)
		{
			auto* quest = RE::TESForm::LookupByID<RE::TESQuest>(a_quest);
			if (!quest || !quest->IsCompleted()) {
				return;
			}
			std::vector<Member> members;
			{
				std::scoped_lock guard(g_lock);
				auto it = g_snapshots.find(a_quest);
				if (it == g_snapshots.end()) {
					return;
				}
				members = std::move(it->second);
				g_snapshots.erase(it);
			}
			const char* name = quest->GetFullName();
			if (members.empty() || !name || !*name) {
				return;
			}
			logger::info("quest {:08X} completed: {} role(s) kept", a_quest, members.size());
			Writer::After(0.0f, [members = std::move(members), questName = std::string(name), day = GameDay(), player = PlayerName()]() mutable {
				Record(std::move(members), std::move(questName), day, std::move(player));
			});
		}

		class Sink : public RE::BSTEventSink<RE::TESQuestStageEvent>
		{
		public:
			RE::BSEventNotifyControl ProcessEvent(const RE::TESQuestStageEvent* a_event, RE::BSTEventSource<RE::TESQuestStageEvent>*) override
			{
				auto* quest = a_event ? RE::TESForm::LookupByID<RE::TESQuest>(a_event->formID) : nullptr;
				if (!StoryQuest(quest)) {
					return RE::BSEventNotifyControl::kContinue;
				}
				auto members = Snapshot(quest);
				if (!members.empty()) {
					std::scoped_lock guard(g_lock);
					g_snapshots[a_event->formID] = std::move(members);  // the last filled set before the quest stops
				}
				const auto id = a_event->formID;
				Writer::After(kCheckDelay, [id]() { SKSE::GetTaskInterface()->AddTask([id]() { CheckCompleted(id); }); });
				return RE::BSEventNotifyControl::kContinue;
			}
		};
	}

	void Install()
	{
		static Sink sink;
		auto* holder = RE::ScriptEventSourceHolder::GetSingleton();
		if (holder) {
			holder->AddEventSink<RE::TESQuestStageEvent>(&sink);
		}
		Writer::After(0.0f, []() {
			const auto doc = Load();
			Remember(doc.contains("npcs") && doc["npcs"].is_object() ? doc["npcs"] : nlohmann::json::object());
		});
	}

	bool Has(const std::string& a_baseID)
	{
		std::scoped_lock guard(g_lock);
		return g_withRoles.contains(a_baseID);
	}

	double GameDay()
	{
		auto* calendar = RE::Calendar::GetSingleton();
		return calendar ? static_cast<double>(calendar->GetDaysPassed()) : -1.0;
	}

	std::string PlayerName()
	{
		auto* player = RE::PlayerCharacter::GetSingleton();
		const char* name = player ? player->GetDisplayFullName() : nullptr;
		return name ? name : "";
	}
}
