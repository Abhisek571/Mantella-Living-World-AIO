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

#include "Lines.h"
#include "Outcome.h"
#include "QuestFacts.h"
#include "Roles.h"
#include "Writer.h"

namespace MLWQ::Lines
{
	namespace
	{
		constexpr std::size_t kMaxLines = 10;

		// ENAM flags as the record format names them (CommonLibSSE-NG's enum names some bits differently).
		constexpr std::uint16_t kFlagGoodbye = 1 << 0;
		constexpr std::uint16_t kFlagSayOnce = 1 << 2;
		constexpr std::uint16_t kFlagInvisibleContinue = 1 << 6;
		constexpr std::uint16_t kFlagWalkAway = 1 << 7;

		constexpr std::uint32_t kDeletedFlag = 1 << 5;

		// The last list given out per NPC (reference form id), so a line can be named by its number.
		std::mutex                                                g_listedLock;
		std::unordered_map<RE::FormID, std::vector<RE::FormID>> g_listed;
		std::unordered_map<RE::FormID, std::int32_t>             g_factCounts;  // journal facts written with the last list

		std::string Lower(std::string_view a_text)
		{
			std::string out(a_text);
			std::ranges::transform(out, out.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
			return out;
		}

		std::string Trim(std::string a_text)
		{
			const auto first = a_text.find_first_not_of(" \t\r\n");
			if (first == std::string::npos) {
				return {};
			}
			const auto last = a_text.find_last_not_of(" \t\r\n");
			return a_text.substr(first, last - first + 1);
		}

		// Lines from Mantella itself or from Living World are never offered: they start or steer the talk.
		bool OwnFile(const RE::TESForm* a_form)
		{
			const auto* file = a_form ? a_form->GetFile(0) : nullptr;
			if (!file) {
				return false;
			}
			return Lower(file->GetFilename()).starts_with("mantella");
		}

		bool GlobalOn(const char* a_editorID, bool a_default)
		{
			auto* global = RE::TESForm::LookupByEditorID<RE::TESGlobal>(a_editorID);
			return global ? global->value >= 0.5f : a_default;
		}

		std::string QuestTypeName(RE::QUEST_DATA::Type a_type)
		{
			using T = RE::QUEST_DATA::Type;
			switch (a_type) {
			case T::kMainQuest:
				return "Main Quest";
			case T::kMagesGuild:
				return "College of Winterhold";
			case T::kThievesGuild:
				return "Thieves Guild";
			case T::kDarkBrotherhood:
				return "Dark Brotherhood";
			case T::kCompanionsQuest:
				return "Companions";
			case T::kMiscellaneous:
				return "Miscellaneous";
			case T::kDaedric:
				return "Daedric";
			case T::kSideQuest:
				return "Side Quest";
			case T::kCivilWar:
				return "Civil War";
			case T::kDLC01_Vampire:
				return "Dawnguard";
			case T::kDLC02_Dragonborn:
				return "Dragonborn";
			default:
				return "None";
			}
		}

		// Trade, rooms, training, carriages and the like, by the player's words. Vanilla runs these from fragments
		// (ShowBarterMenu, ShowTrainingMenu, a carriage script), so the topic text is the only sign in memory.
		bool LooksLikeService(const std::string& a_prompt)
		{
			static constexpr std::array kPhrases{
				"for sale", "buy", "sell", "trade", "barter", "wares", "goods", "merchandise", "room for the night",
				"rent", "a room", "train", "teach me", "lessons", "repair", "carriage", "take me to", "travel to",
				"fence", "spare a drink", "something to drink", "something to eat", "bed for the night", "your rates"
			};
			const auto text = Lower(a_prompt);
			return std::ranges::any_of(kPhrases, [&](const char* p) { return text.find(p) != std::string::npos; });
		}

		// Speech check lines by the tag the game shows in front of the player's words. The game's own conditions already
		// pick the success or the refusal info by the player's real Speech skill (or gold), so only the tag is read here.
		std::string SpeechKind(const std::string& a_prompt)
		{
			static constexpr std::array<std::pair<std::string_view, std::string_view>, 3> kTags{ {
				{ "(persuade)", "persuade" }, { "(intimidate)", "intimidate" }, { "(bribe)", "bribe" } } };
			const auto text = Lower(a_prompt);
			for (const auto& [tag, kind] : kTags) {
				if (text.starts_with(tag)) {
					return std::string(kind);
				}
			}
			return {};
		}

		// Guild business that must not be talked about in front of outsiders: the guild's faction by quest type.
		// Thieves' Guild and Dark Brotherhood factions (Skyrim.esm), checked against the load order 2026-11-30.
		const std::unordered_map<std::string, RE::FormID>& SecretGuilds()
		{
			static const std::unordered_map<std::string, RE::FormID> kGuilds{
				{ "Thieves Guild", 0x00029DA9 }, { "Dark Brotherhood", 0x0001BDB3 } };
			return kGuilds;
		}

		constexpr float kEarshot = 1024.0f;  // game units (about 15 m) around the NPC

		// Someone who could overhear and is not trusted: a person (not a creature) near the NPC, awake, not the player,
		// not in the player's party and not in the guild. Guards count. Empty when there is nobody.
		std::string Outsider(RE::Actor* a_npc, const RE::TESFaction* a_guild)
		{
			auto* lists = RE::ProcessLists::GetSingleton();
			if (!lists || !a_guild) {
				return {};
			}
			std::string found;
			lists->ForEachHighActor([&](RE::Actor* a_other) {
				if (!a_other || a_other == a_npc || a_other->IsPlayerRef() || a_other->IsDead() || a_other->IsPlayerTeammate() ||
					a_other->IsInFaction(a_guild) || !a_other->HasKeywordString("ActorTypeNPC") ||
					a_other->AsActorState()->GetSitSleepState() == RE::SIT_SLEEP_STATE::kIsSleeping ||
					a_other->GetDistance(a_npc) > kEarshot) {
					return RE::BSContainer::ForEachResult::kContinue;
				}
				const char* name = a_other->GetDisplayFullName();
				found = name && *name ? name : "someone";
				return RE::BSContainer::ForEachResult::kStop;
			});
			return found;
		}

		// Marks the guild secret lines with the outsider who could overhear them (MLWQ_PrivateGuild on).
		void MarkOverheard(std::vector<Line>& a_lines, RE::Actor* a_npc)
		{
			if (!GlobalOn("MLWQ_PrivateGuild", true)) {
				return;
			}
			std::unordered_map<std::string, std::string> outsiderByGuild;  // one scan per guild
			for (auto& line : a_lines) {
				const auto guild = SecretGuilds().find(line.questType);
				if (guild == SecretGuilds().end()) {
					continue;
				}
				auto [it, fresh] = outsiderByGuild.try_emplace(line.questType);
				if (fresh) {
					it->second = Outsider(a_npc, RE::TESForm::LookupByID<RE::TESFaction>(guild->second));
				}
				line.overheardBy = it->second;
			}
		}

		// TESCondition::IsTrue builds its own parameters without a quest, so alias conditions (GetIsAliasRef and
		// conditions run on a quest alias) could not resolve. The engine evaluates dialogue conditions with the
		// topic's quest set; the same AND/OR rule is applied here item by item: an item flagged OR joins the next.
		bool ConditionsPass(const RE::TESCondition& a_conditions, RE::Actor* a_npc, RE::TESQuest* a_quest)
		{
			auto* player = RE::PlayerCharacter::GetSingleton();
			RE::ConditionCheckParams params(a_npc, player);
			params.quest = a_quest;
			bool inOr = false;
			bool orResult = false;
			for (auto* item = a_conditions.head; item; item = item->next) {
				bool value = item->IsTrue(params);
				if (item->data.flags.isOR) {
					inOr = true;
					orResult = orResult || value;
					continue;
				}
				if (inOr) {
					value = value || orResult;
					inOr = false;
					orResult = false;
				}
				if (!value) {
					return false;
				}
			}
			return !inOr || orResult;
		}

		// Builds the same DialogueItem the engine builds to speak the info and joins its response texts. Response
		// text is not kept in memory after load; the engine reads it here. The response list lives on the engine's
		// heap and the library's list destructor would free it on the CRT heap, so the item is built in raw storage
		// and never destroyed (as World's listener does): a few hundred bytes per line read.
		std::string ResponseText(RE::TESTopicInfo* a_info, RE::Actor* a_speaker)
		{
			auto* topic = a_info->parentTopic;
			if (!topic) {
				return {};
			}
			alignas(RE::DialogueItem) std::byte storage[sizeof(RE::DialogueItem)];
			auto* item = std::construct_at(reinterpret_cast<RE::DialogueItem*>(storage), topic->ownerQuest, topic, a_info, a_speaker);
			std::string text;
			for (const auto* response : item->responses) {
				if (!response || response->text.empty()) {
					continue;
				}
				if (!text.empty()) {
					text += ' ';
				}
				text += response->text.c_str();
			}
			return Trim(text);
		}

		// The info the dialogue menu would show for this topic now: the first one whose conditions pass, skipping
		// deleted ones and Say Once infos already said.
		RE::TESTopicInfo* PickInfo(RE::TESTopic* a_topic, RE::Actor* a_npc)
		{
			if (!a_topic || !a_topic->topicInfos) {
				return nullptr;
			}
			// The quest's Dialogue Conditions gate every line of its topics (a follower's quest is usually limited to
			// that follower by GetIsID there, not on each line); without them every NPC would get those lines.
			if (auto* quest = a_topic->ownerQuest; quest && !ConditionsPass(quest->objConditions, a_npc, quest)) {
				return nullptr;
			}
			for (std::uint32_t i = 0; i < a_topic->numTopicInfos; ++i) {
				auto* info = a_topic->topicInfos[i];
				if (!info || (info->formFlags & kDeletedFlag) != 0) {
					continue;
				}
				const auto flags = static_cast<std::uint16_t>(info->data.flags.underlying());
				if ((flags & kFlagSayOnce) != 0 && info->saidOnce) {
					continue;
				}
				if (ConditionsPass(info->objConditions, a_npc, a_topic->ownerQuest)) {
					return info;
				}
			}
			return nullptr;
		}

		std::optional<Line> MakeLine(RE::TESTopic* a_topic, RE::TESTopicInfo* a_info, RE::Actor* a_npc, bool a_includeService)
		{
			if (OwnFile(a_topic) || OwnFile(a_info)) {
				return std::nullopt;
			}
			Line line;
			line.info = a_info->GetFormID();
			line.topic = a_topic->GetFormID();
			line.prompt = Trim(a_topic->GetFullName() ? a_topic->GetFullName() : "");
			if (line.prompt.empty()) {
				return std::nullopt;  // nothing the player could pick
			}
			const auto flags = static_cast<std::uint16_t>(a_info->data.flags.underlying());
			line.sayOnce = (flags & kFlagSayOnce) != 0;
			line.hasChoices = (flags & kFlagInvisibleContinue) != 0;
			auto* quest = a_topic->ownerQuest;
			if (quest) {
				line.quest = quest->GetFormEditorID() ? quest->GetFormEditorID() : "";
				line.questName = quest->GetFullName() ? quest->GetFullName() : "";
				line.questType = QuestTypeName(quest->GetType());
			} else {
				line.questType = "None";
			}
			const bool service = (flags & (kFlagGoodbye | kFlagWalkAway)) != 0 || LooksLikeService(line.prompt);
			if (service) {
				line.kind = Kind::kService;
			} else if (quest && quest->GetType() != RE::QUEST_DATA::Type::kNone) {
				line.kind = Kind::kQuest;
			} else {
				line.kind = Kind::kOther;
			}
			if (line.kind == Kind::kService && !a_includeService) {
				return std::nullopt;
			}
			line.speech = SpeechKind(line.prompt);
			if (line.speech == "bribe") {
				auto* player = RE::PlayerCharacter::GetSingleton();
				line.playerGold = player ? player->GetGoldAmount() : -1;
			}
			line.response = ResponseText(a_info, a_npc);
			return line;
		}

		bool Usable(RE::Actor* a_npc)
		{
			return a_npc && !a_npc->IsPlayerRef() && !a_npc->IsDead() && !a_npc->IsChild();
		}

		std::string Hex(RE::FormID a_id, int a_digits)
		{
			return std::format("{:0{}X}", a_id & (a_digits >= 8 ? 0xFFFFFFFFu : 0xFFFFFFu), a_digits);
		}


		// The greeting the game's writers gave this NPC at the current stage of a running journal quest: the first
		// passing info of that quest's Hello topic ("Any luck finding my sword?"). Empty when there is none or
		// MLWQ_GreetingFollowUp is off. Generic greetings belong to quests without a journal type and never count.
		nlohmann::json Greeting(RE::Actor* a_npc)
		{
			auto* data = RE::TESDataHandler::GetSingleton();
			if (!data || !Usable(a_npc) || !GlobalOn("MLWQ_GreetingFollowUp", true)) {
				return nlohmann::json::object();
			}
			for (auto* topic : data->GetFormArray<RE::TESTopic>()) {
				if (!topic || topic->data.subtype.get() != RE::DIALOGUE_DATA::Subtype::kHello) {
					continue;
				}
				auto* quest = topic->ownerQuest;
				if (!quest || quest->GetType() == RE::QUEST_DATA::Type::kNone || !quest->IsRunning() || OwnFile(topic)) {
					continue;
				}
				auto* info = PickInfo(topic, a_npc);
				if (!info) {
					continue;
				}
				auto text = ResponseText(info, a_npc);
				const char* questName = quest->GetFullName();
				if (text.empty() || !questName || !*questName) {
					continue;
				}
				return { { "id", Hex(info->GetFormID(), 8) }, { "quest_name", questName }, { "text", std::move(text) } };
			}
			return nlohmann::json::object();
		}

		void Remember(RE::Actor* a_npc, const std::vector<Line>& a_lines)
		{
			std::vector<RE::FormID> ids;
			for (const auto& line : a_lines) {
				ids.push_back(line.info);
			}
			std::scoped_lock guard(g_listedLock);
			g_listed[a_npc->GetFormID()] = std::move(ids);
		}

		std::string KindName(Kind a_kind)
		{
			switch (a_kind) {
			case Kind::kQuest:
				return "quest";
			case Kind::kService:
				return "service";
			default:
				return "other";
			}
		}

		// The engine event behind topic info fragments (see README.txt): SkyrimVM is a sink of this source and runs
		// the info's begin or end fragment with the speaker as akSpeakerRef. Every other sink sees a line said too.
		void SendTopicEvent(RE::Actor* a_speaker, RE::FormID a_info, RE::TESTopicInfoEvent::TopicInfoEventType a_type)
		{
			auto* holder = RE::ScriptEventSourceHolder::GetSingleton();
			if (!holder || !a_speaker) {
				return;
			}
			RE::TESTopicInfoEvent event{};
			event.speakerRef = RE::NiPointer<RE::TESObjectREFR>(a_speaker);
			event.topicInfoFormID = a_info;
			event.type = a_type;
			event.stage = 0;
			holder->GetEventSource<RE::TESTopicInfoEvent>()->SendEvent(std::addressof(event));
		}
	}

	std::vector<Line> Available(RE::Actor* a_npc, bool a_includeService)
	{
		std::vector<Line> top;
		std::vector<Line> blocking;
		if (!Usable(a_npc)) {
			return top;
		}
		auto* data = RE::TESDataHandler::GetSingleton();
		if (!data) {
			return top;
		}
		using Flag = RE::BGSDialogueBranch::Flag;
		for (auto* branch : data->GetFormArray<RE::BGSDialogueBranch>()) {
			if (!branch || branch->type != RE::DIALOGUE_TYPE::kPlayerDialogue) {
				continue;
			}
			const bool isBlocking = branch->flags.any(Flag::kBlocking);
			if (!branch->flags.any(Flag::kTopLevel) && !isBlocking) {
				continue;  // reached only through an earlier line's choices
			}
			auto* topic = branch->startingTopic;
			auto* quest = topic ? topic->ownerQuest : branch->quest;
			if (!topic || !quest || !quest->IsRunning()) {
				continue;
			}
			auto* info = PickInfo(topic, a_npc);
			if (!info) {
				continue;
			}
			auto line = MakeLine(topic, info, a_npc, a_includeService);
			if (!line) {
				continue;
			}
			(isBlocking ? blocking : top).push_back(std::move(*line));
		}
		// A blocking branch with a line hides every other topic in the menu.
		auto& lines = blocking.empty() ? top : blocking;
		// Quest lines first (what the module is for), then the rest; stable, so the order is the same reply to reply.
		std::ranges::stable_sort(lines, [](const Line& a, const Line& b) { return static_cast<int>(a.kind) < static_cast<int>(b.kind); });
		if (lines.size() > kMaxLines) {
			lines.resize(kMaxLines);
		}
		return lines;
	}

	nlohmann::json ToJson(const Line& a_line, int a_number)
	{
		return {
			{ "n", a_number },
			{ "id", Hex(a_line.info, 8) },
			{ "prompt", a_line.prompt },
			{ "response", a_line.response },
			{ "quest", a_line.quest },
			{ "quest_name", a_line.questName },
			{ "quest_type", a_line.questType },
			{ "kind", KindName(a_line.kind) },
			{ "say_once", a_line.sayOnce },
			{ "continues", a_line.hasChoices },
			{ "speech", a_line.speech },
			{ "player_gold", a_line.playerGold },
			{ "overheard_by", a_line.overheardBy },
		};
	}

	bool Fire(RE::Actor* a_npc, RE::FormID a_info, bool a_includeService, float a_endDelay)
	{
		if (!Usable(a_npc) || a_info == 0) {
			return false;
		}
		const auto lines = Available(a_npc, a_includeService);
		if (std::ranges::none_of(lines, [&](const Line& l) { return l.info == a_info; })) {
			logger::info("refused {:08X} for {:08X}: not an available line now", a_info, a_npc->GetFormID());
			return false;
		}
		auto* info = RE::TESForm::LookupByID<RE::TESTopicInfo>(a_info);
		if (!info) {
			return false;
		}
		const auto flags = static_cast<std::uint16_t>(info->data.flags.underlying());
		if ((flags & kFlagSayOnce) != 0) {
			// What the engine records when a Say Once info is spoken; the change flag keeps it in the save.
			info->saidOnce = true;
			info->AddChange(RE::TESTopicInfo::ChangeFlags::kSaidOnce);
		}
		logger::info("firing {:08X} ({}) for {:08X}", a_info, info->parentTopic && info->parentTopic->GetFullName() ? info->parentTopic->GetFullName() : "?", a_npc->GetFormID());
		Outcome::Watch();  // what the fragments hand over or take, read back by TakeOutcome
		SendTopicEvent(a_npc, a_info, RE::TESTopicInfoEvent::TopicInfoEventType::kTopicBegin);
		// The end fragment runs when the line has been said. The NPC's own reply is spoken by Mantella, so the end
		// comes after a short pause, on the main thread, with the speaker looked up again.
		const auto handle = a_npc->GetHandle();
		Writer::After(std::max(0.1f, a_endDelay), [handle, a_info]() {
			SKSE::GetTaskInterface()->AddTask([handle, a_info]() {
				auto speaker = handle.get();
				if (speaker) {
					SendTopicEvent(speaker.get(), a_info, RE::TESTopicInfoEvent::TopicInfoEventType::kTopicEnd);
				}
			});
		});
		return true;
	}

	namespace
	{
		bool AllowService()
		{
			return GlobalOn("MLWQ_AllowService", false);
		}

		std::string GetAvailableLines(RE::StaticFunctionTag*, RE::Actor* a_npc)
		{
			auto lines = Available(a_npc, AllowService());
			auto out = nlohmann::json::array();
			int n = 1;
			for (const auto& line : lines) {
				out.push_back(ToJson(line, n++));
			}
			if (a_npc) {
				Remember(a_npc, lines);
			}
			return out.dump(-1, ' ', false, nlohmann::json::error_handler_t::replace);
		}

		// Lists the NPC's lines into quest_lines.json for Mantella's side and returns how many there are.
		std::int32_t RefreshLines(RE::StaticFunctionTag*, RE::Actor* a_npc)
		{
			if (!a_npc || a_npc->IsPlayerRef()) {
				return 0;
			}
			auto* base = a_npc->GetActorBase();
			if (!base) {
				return 0;
			}
			auto lines = Available(a_npc, AllowService());
			Remember(a_npc, lines);
			MarkOverheard(lines, a_npc);
			auto out = nlohmann::json::array();
			int n = 1;
			for (const auto& line : lines) {
				out.push_back(ToJson(line, n++));
			}
			Writer::Npc entry;
			entry.baseID = Hex(base->GetFormID(), 6);
			entry.refID = Hex(a_npc->GetFormID(), 8);
			entry.name = a_npc->GetDisplayFullName() ? a_npc->GetDisplayFullName() : "";
			entry.lines = std::move(out);
			entry.greeting = Greeting(a_npc);
			entry.gameDay = GlobalOn("MLWQ_JournalFacts", true) ? Roles::GameDay() : -1.0;  // -1: no quest roles told
			entry.player = Roles::PlayerName();
			const auto facts = GlobalOn("MLWQ_JournalFacts", true) ? QuestFacts::For(a_npc, GlobalOn("MLWQ_FollowerObjective", true)) :
			                                                         std::vector<QuestFacts::Fact>{};
			for (const auto& fact : facts) {
				entry.objectives.push_back(QuestFacts::ToJson(fact));
			}
			{
				std::scoped_lock guard(g_listedLock);
				g_factCounts[a_npc->GetFormID()] = static_cast<std::int32_t>(facts.size()) + (entry.greeting.empty() ? 0 : 1) +
				                                    (Roles::Has(entry.baseID) ? 1 : 0);
			}
			Writer::Put(std::move(entry));
			return static_cast<std::int32_t>(lines.size());
		}

		// The info form id of line number a_number (1 = first) from the NPC's last list; 0 when there is none.
		std::int32_t ListedLine(RE::StaticFunctionTag*, RE::Actor* a_npc, std::int32_t a_number)
		{
			if (!a_npc || a_number < 1) {
				return 0;
			}
			std::scoped_lock guard(g_listedLock);
			auto it = g_listed.find(a_npc->GetFormID());
			if (it == g_listed.end() || static_cast<std::size_t>(a_number) > it->second.size()) {
				return 0;
			}
			return static_cast<std::int32_t>(it->second[a_number - 1]);
		}

		std::string LinePrompt(RE::StaticFunctionTag*, std::int32_t a_info)
		{
			auto* info = RE::TESForm::LookupByID<RE::TESTopicInfo>(static_cast<RE::FormID>(a_info));
			auto* topic = info ? info->parentTopic : nullptr;
			return topic && topic->GetFullName() ? Trim(topic->GetFullName()) : "";
		}

		bool IsQuestLine(RE::StaticFunctionTag*, std::int32_t a_info)
		{
			auto* info = RE::TESForm::LookupByID<RE::TESTopicInfo>(static_cast<RE::FormID>(a_info));
			auto* quest = info && info->parentTopic ? info->parentTopic->ownerQuest : nullptr;
			return quest && quest->GetType() != RE::QUEST_DATA::Type::kNone;
		}

		// How many journal facts (QuestFacts, the quest greeting, kept quest roles) went out with the NPC's last list.
		std::int32_t FactCount(RE::StaticFunctionTag*, RE::Actor* a_npc)
		{
			if (!a_npc) {
				return 0;
			}
			std::scoped_lock guard(g_listedLock);
			const auto it = g_factCounts.find(a_npc->GetFormID());
			return it == g_factCounts.end() ? 0 : it->second;
		}

		// What went into and out of the player's inventory since the last fired line: [received, gave].
		std::vector<std::string> TakeOutcome(RE::StaticFunctionTag*)
		{
			auto [received, gave] = Outcome::Take();
			return { std::move(received), std::move(gave) };
		}

		bool FireLine(RE::StaticFunctionTag*, RE::Actor* a_npc, std::int32_t a_info)
		{
			return Fire(a_npc, static_cast<RE::FormID>(a_info), AllowService(), 1.0f);
		}
	}

	bool RegisterFunctions(RE::BSScript::IVirtualMachine* a_vm)
	{
		// Not callable from tasklets: each call waits for the main thread, where forms and conditions are safe to read.
		a_vm->RegisterFunction("GetAvailableLines", "MLWQ_Native", GetAvailableLines);
		a_vm->RegisterFunction("RefreshLines", "MLWQ_Native", RefreshLines);
		a_vm->RegisterFunction("ListedLine", "MLWQ_Native", ListedLine);
		a_vm->RegisterFunction("LinePrompt", "MLWQ_Native", LinePrompt);
		a_vm->RegisterFunction("IsQuestLine", "MLWQ_Native", IsQuestLine);
		a_vm->RegisterFunction("FireLine", "MLWQ_Native", FireLine);
		a_vm->RegisterFunction("FactCount", "MLWQ_Native", FactCount);
		a_vm->RegisterFunction("TakeOutcome", "MLWQ_Native", TakeOutcome);
		return true;
	}
}
