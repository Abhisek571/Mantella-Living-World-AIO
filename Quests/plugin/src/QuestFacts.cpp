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

#include "QuestFacts.h"

namespace MLWQ::QuestFacts
{
	namespace
	{
		constexpr std::size_t kMaxFacts = 3;
		constexpr std::size_t kMaxObjectivesPerQuest = 2;
		constexpr std::size_t kMaxFollowerFacts = 2;

		bool SameRef(const RE::ObjectRefHandle& a_handle, const RE::Actor* a_npc)
		{
			const auto ref = a_handle.get();
			return ref && ref.get() == a_npc;
		}

		RE::BGSBaseAlias* AliasByName(RE::TESQuest* a_quest, const std::string& a_name)
		{
			for (auto* alias : a_quest->aliases) {
				if (alias && alias->aliasName.c_str() && _stricmp(alias->aliasName.c_str(), a_name.c_str()) == 0) {
					return alias;
				}
			}
			return nullptr;
		}

		// "<Alias=Questgiver>" and "<Alias.ShortName=Questgiver>" become the name of whoever fills that alias, as the
		// journal shows it. Empty when a tag cannot be filled in (an empty alias, a global): such text is left out.
		std::string FillTags(RE::TESQuest* a_quest, const std::string& a_text)
		{
			std::string out;
			std::size_t pos = 0;
			while (pos < a_text.size()) {
				const auto open = a_text.find('<', pos);
				if (open == std::string::npos) {
					out += a_text.substr(pos);
					break;
				}
				const auto close = a_text.find('>', open);
				const auto equals = a_text.find('=', open);
				if (close == std::string::npos || equals == std::string::npos || equals > close ||
					!a_text.substr(open + 1, equals - open - 1).starts_with("Alias")) {
					return {};
				}
				auto* alias = AliasByName(a_quest, a_text.substr(equals + 1, close - equals - 1));
				const auto ref = alias ? a_quest->GetAliasedRef(alias->aliasID).get() : RE::NiPointer<RE::TESObjectREFR>();
				const char* name = ref ? ref->GetDisplayFullName() : nullptr;
				if (!name || !*name) {
					return {};
				}
				out += a_text.substr(pos, open - pos);
				out += name;
				pos = close + 1;
			}
			return out;
		}

		bool Shown(const RE::BGSQuestObjective* a_objective)
		{
			return a_objective && a_objective->state.get() == RE::QUEST_OBJECTIVE_STATE::kDisplayed;
		}

		bool PointsAt(const RE::BGSQuestObjective* a_objective, const RE::TESQuest* a_quest, const RE::Actor* a_npc)
		{
			for (std::uint32_t i = 0; a_objective->targets && i < a_objective->numTargets; ++i) {
				const auto* target = a_objective->targets[i];
				if (target && SameRef(a_quest->GetAliasedRef(target->alias), a_npc)) {
					return true;
				}
			}
			return false;
		}

		bool FillsAlias(RE::TESQuest* a_quest, const RE::Actor* a_npc)
		{
			RE::BSReadLockGuard locker(a_quest->aliasAccessLock);
			for (const auto& entry : a_quest->refAliasMap) {
				if (SameRef(entry.second, a_npc)) {
					return true;
				}
			}
			return false;
		}

		bool TravelsWithPlayer(RE::Actor* a_npc)
		{
			if (a_npc->IsPlayerTeammate()) {
				return true;
			}
			using T = RE::PACKAGE_TYPE;
			const auto* package = a_npc->GetCurrentPackage();
			const auto type = package ? package->packData.packType.get() : T::kNone;
			return type == T::kFollow || type == T::kEscort || type == T::kAccompany;
		}

		bool JournalQuest(const RE::TESQuest* a_quest)
		{
			return a_quest && a_quest->GetType() != RE::QUEST_DATA::Type::kNone && a_quest->IsRunning() &&
			       !a_quest->IsCompleted();
		}

		void AddFact(std::vector<Fact>& a_out, RE::TESQuest* a_quest, const RE::BGSQuestObjective* a_objective, Role a_role)
		{
			const char* raw = a_objective->displayText.c_str();
			auto        text = FillTags(a_quest, raw ? raw : "");
			const char* questName = a_quest->GetFullName();
			if (text.empty() || !questName || !*questName) {
				return;
			}
			a_out.push_back({ questName, std::move(text), a_role });
		}
	}

	namespace
	{
		// A follower walks with the player, so they know where the player is headed: the first shown objective of each
		// quest the player tracks in the journal, as a quiet fact.
		void AddTracked(std::vector<Fact>& a_out, RE::Actor* a_npc)
		{
			auto*       data = RE::TESDataHandler::GetSingleton();
			std::size_t added = 0;
			for (auto* quest : data->GetFormArray<RE::TESQuest>()) {
				if (added >= kMaxFollowerFacts || a_out.size() >= kMaxFacts) {
					break;
				}
				if (!JournalQuest(quest) || !quest->IsActive()) {
					continue;
				}
				for (const auto* objective : quest->objectives) {
					if (!Shown(objective) || PointsAt(objective, quest, a_npc)) {
						continue;  // one that points at the follower is already a target fact
					}
					const auto before = a_out.size();
					AddFact(a_out, quest, objective, Role::kFollower);
					added += a_out.size() - before;
					break;
				}
			}
		}
	}

	std::vector<Fact> For(RE::Actor* a_npc, bool a_followerObjective)
	{
		std::vector<Fact> out;
		auto* data = RE::TESDataHandler::GetSingleton();
		if (!a_npc || a_npc->IsPlayerRef() || a_npc->IsDead() || !data) {
			return out;
		}
		const bool travels = TravelsWithPlayer(a_npc);
		for (auto* quest : data->GetFormArray<RE::TESQuest>()) {
			if (out.size() >= kMaxFacts) {
				break;
			}
			if (!JournalQuest(quest)) {
				continue;
			}
			const bool  companion = travels && FillsAlias(quest, a_npc);
			std::size_t added = 0;
			for (const auto* objective : quest->objectives) {
				if (added >= kMaxObjectivesPerQuest || out.size() >= kMaxFacts) {
					break;
				}
				if (!Shown(objective)) {
					continue;
				}
				const auto before = out.size();
				if (PointsAt(objective, quest, a_npc)) {
					AddFact(out, quest, objective, Role::kTarget);
				} else if (companion) {
					AddFact(out, quest, objective, Role::kCompanion);
				}
				added += out.size() - before;
			}
		}
		if (a_followerObjective && a_npc->IsPlayerTeammate() && std::ranges::none_of(out, [](const Fact& f) { return f.role == Role::kCompanion; })) {
			AddTracked(out, a_npc);
		}
		return out;
	}

	namespace
	{
		const char* RoleName(Role a_role)
		{
			static constexpr std::array kNames{ "target", "companion", "follower" };
			return kNames[static_cast<std::size_t>(a_role)];
		}
	}

	nlohmann::json ToJson(const Fact& a_fact)
	{
		return {
			{ "quest_name", a_fact.questName },
			{ "objective", a_fact.objective },
			{ "role", RoleName(a_fact.role) },
		};
	}
}
