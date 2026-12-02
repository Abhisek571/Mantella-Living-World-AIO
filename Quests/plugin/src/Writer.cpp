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

#include "Writer.h"

namespace MLWQ::Writer
{
	namespace
	{
		using clock = std::chrono::steady_clock;

		const std::filesystem::path kFile{ L"Data/SKSE/Plugins/StorageUtilData/MantellaLivingWorld/quest_lines.json" };
		constexpr double            kMaxAgeSeconds = 2 * 60 * 60;

		struct TimedJob
		{
			clock::time_point     due;
			std::function<void()> fn;
		};

		std::mutex              g_lock;
		std::condition_variable g_cv;
		std::vector<Npc>        g_pending;
		std::vector<TimedJob>   g_jobs;
		bool                    g_clear = false;
		bool                    g_started = false;

		// Worker-thread only.
		nlohmann::json g_npcs = nlohmann::json::object();

		double Now()
		{
			return std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
		}

		void WriteFile()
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
				nlohmann::json doc{ { "npcs", g_npcs } };
				out << doc.dump(1, ' ', false, nlohmann::json::error_handler_t::replace);
			}
			std::filesystem::rename(tmp, kFile, ec);  // replaces the old file in one step
			if (ec) {
				logger::warn("cannot replace {}: {}", kFile.string(), ec.message());
			}
		}

		void Apply(std::vector<Npc>& a_batch, bool a_clear)
		{
			if (a_clear) {
				g_npcs = nlohmann::json::object();
			}
			const double now = Now();
			for (auto& npc : a_batch) {
				g_npcs[npc.baseID] = { { "name", npc.name }, { "ref_id", npc.refID }, { "time", now }, { "lines", std::move(npc.lines) },
				                     { "objectives", std::move(npc.objectives) },
				                     { "greeting", std::move(npc.greeting) },
				                     { "game_day", npc.gameDay }, { "player", std::move(npc.player) } };
			}
			for (auto it = g_npcs.begin(); it != g_npcs.end();) {
				const auto& time = (*it)["time"];
				if (!time.is_number() || now - time.get<double>() > kMaxAgeSeconds) {
					it = g_npcs.erase(it);
				} else {
					++it;
				}
			}
			WriteFile();
		}

		void Loop()
		{
			std::unique_lock lock(g_lock);
			for (;;) {
				auto next = clock::time_point::max();
				for (auto& job : g_jobs) {
					next = std::min(next, job.due);
				}
				if (g_pending.empty() && !g_clear) {
					if (next == clock::time_point::max()) {
						g_cv.wait(lock);
					} else {
						g_cv.wait_until(lock, next);
					}
				}
				std::vector<std::function<void()>> due;
				const auto now = clock::now();
				for (auto it = g_jobs.begin(); it != g_jobs.end();) {
					if (it->due <= now) {
						due.push_back(std::move(it->fn));
						it = g_jobs.erase(it);
					} else {
						++it;
					}
				}
				auto batch = std::move(g_pending);
				g_pending.clear();
				const bool clear = std::exchange(g_clear, false);
				lock.unlock();
				try {
					if (!batch.empty() || clear) {
						Apply(batch, clear);
					}
					for (auto& fn : due) {
						fn();
					}
				} catch (const std::exception& e) {
					logger::error("writer: {}", e.what());
				}
				lock.lock();
			}
		}
	}

	void Start()
	{
		std::scoped_lock guard(g_lock);
		if (g_started) {
			return;
		}
		g_started = true;
		std::thread(Loop).detach();
	}

	void Put(Npc a_npc)
	{
		{
			std::scoped_lock guard(g_lock);
			g_pending.push_back(std::move(a_npc));
		}
		g_cv.notify_one();
	}

	void Clear()
	{
		{
			std::scoped_lock guard(g_lock);
			g_pending.clear();
			g_clear = true;
		}
		g_cv.notify_one();
	}

	void After(float a_seconds, std::function<void()> a_fn)
	{
		{
			std::scoped_lock guard(g_lock);
			g_jobs.push_back({ clock::now() + std::chrono::milliseconds(static_cast<int>(a_seconds * 1000.0f)), std::move(a_fn) });
		}
		g_cv.notify_one();
	}
}
