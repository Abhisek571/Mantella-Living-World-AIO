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

#include "Outcome.h"

namespace MLWQ::Outcome
{
	namespace
	{
		using Clock = std::chrono::steady_clock;
		constexpr auto kMaxWatch = 10s;  // a watch nobody took ends by itself
		constexpr std::size_t kMaxItems = 6;  // per direction, so a looting spree cannot grow the text

		std::mutex                                    g_lock;
		std::optional<Clock::time_point>              g_watchSince;
		std::vector<std::pair<RE::FormID, std::int32_t>> g_received;  // base object, count, in arrival order
		std::vector<std::pair<RE::FormID, std::int32_t>> g_gave;

		void Add(std::vector<std::pair<RE::FormID, std::int32_t>>& a_list, RE::FormID a_item, std::int32_t a_count)
		{
			for (auto& [item, count] : a_list) {
				if (item == a_item) {
					count += a_count;
					return;
				}
			}
			if (a_list.size() < kMaxItems) {
				a_list.emplace_back(a_item, a_count);
			}
		}

		bool Watching()
		{
			return g_watchSince && Clock::now() - *g_watchSince < kMaxWatch;
		}

		class Sink : public RE::BSTEventSink<RE::TESContainerChangedEvent>
		{
		public:
			RE::BSEventNotifyControl ProcessEvent(const RE::TESContainerChangedEvent* a_event, RE::BSTEventSource<RE::TESContainerChangedEvent>*) override
			{
				if (!a_event || a_event->itemCount <= 0) {
					return RE::BSEventNotifyControl::kContinue;
				}
				constexpr RE::FormID kPlayer = 0x14;
				std::scoped_lock guard(g_lock);
				if (!Watching()) {
					return RE::BSEventNotifyControl::kContinue;
				}
				if (a_event->newContainer == kPlayer) {
					Add(g_received, a_event->baseObj, a_event->itemCount);
				} else if (a_event->oldContainer == kPlayer) {
					Add(g_gave, a_event->baseObj, a_event->itemCount);
				}
				return RE::BSEventNotifyControl::kContinue;
			}
		};

		// "Golden Claw", "500 Gold", "3 Iron Arrow"; items without a name are left out.
		std::string Join(const std::vector<std::pair<RE::FormID, std::int32_t>>& a_list)
		{
			std::string out;
			for (const auto& [item, count] : a_list) {
				const auto* form = RE::TESForm::LookupByID(item);
				const char* name = form ? form->GetName() : nullptr;
				if (!name || !*name || count <= 0) {
					continue;
				}
				if (!out.empty()) {
					out += ", ";
				}
				out += count > 1 ? std::format("{} {}", count, name) : std::string(name);
			}
			return out;
		}
	}

	void Install()
	{
		static Sink sink;
		auto* holder = RE::ScriptEventSourceHolder::GetSingleton();
		if (holder) {
			holder->AddEventSink<RE::TESContainerChangedEvent>(&sink);
		}
	}

	void Watch()
	{
		std::scoped_lock guard(g_lock);
		if (!Watching()) {  // a second line inside the watch adds to the same outcome
			g_received.clear();
			g_gave.clear();
		}
		g_watchSince = Clock::now();
	}

	std::pair<std::string, std::string> Take()
	{
		std::scoped_lock guard(g_lock);
		g_watchSince.reset();
		auto result = std::make_pair(Join(g_received), Join(g_gave));
		g_received.clear();
		g_gave.clear();
		return result;
	}
}
