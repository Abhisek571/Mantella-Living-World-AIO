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

#include <map>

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
		std::map<std::filesystem::path, std::uint64_t> g_writeGen;  // the newest write of each file
		std::map<std::filesystem::path, bool>          g_waiting;   // its temp file has not replaced it yet

		constexpr int   kRenameTries = 100;
		constexpr float kRenameRetrySeconds = 0.1f;

		double Now()
		{
			return std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
		}

		std::filesystem::path TempOf(const std::filesystem::path& a_file)
		{
			auto tmp = a_file;
			tmp += L".tmp";
			return tmp;
		}

		// The temp file of write a_gen replaces a_file once no reader holds it open. A newer write of the same file
		// (which reuses the temp file) ends these retries; after kRenameTries the temp file stays and is logged.
		void RetryRename(std::filesystem::path a_file, std::uint64_t a_gen, int a_tries)
		{
			After(kRenameRetrySeconds, [file = std::move(a_file), a_gen, a_tries]() {
				if (g_writeGen[file] != a_gen) {
					return;
				}
				std::error_code ec;
				std::filesystem::rename(TempOf(file), file, ec);
				if (!ec) {
					g_waiting[file] = false;
				} else if (a_tries + 1 < kRenameTries) {
					RetryRename(file, a_gen, a_tries + 1);
				} else {
					logger::warn("cannot replace {}: {}; the new data stays in the .tmp file", file.string(), ec.message());
				}
			});
		}

		void WriteFile()
		{
			nlohmann::json doc{ { "npcs", g_npcs } };
			Save(kFile, doc.dump(1, ' ', false, nlohmann::json::error_handler_t::replace));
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

	void Save(const std::filesystem::path& a_file, const std::string& a_text)
	{
		std::error_code ec;
		std::filesystem::create_directories(a_file.parent_path(), ec);
		const auto tmp = TempOf(a_file);
		std::uint64_t gen = 0;
		{
			std::ofstream out(tmp, std::ios::binary | std::ios::trunc);
			if (!out) {
				logger::warn("cannot write {}", tmp.string());
				return;  // an earlier text still waiting to replace the file goes on waiting
			}
			gen = ++g_writeGen[a_file];
			out << a_text;
			if (!out.flush()) {
				logger::warn("cannot write {}", tmp.string());
				g_waiting[a_file] = false;  // half a text is never the newest one
				return;
			}
		}
		// Replaces the old file in one step, but not while Mantella's side is reading it: then tried again from the job
		// queue, so the other timed jobs never wait behind it.
		std::filesystem::rename(tmp, a_file, ec);
		g_waiting[a_file] = static_cast<bool>(ec);
		if (ec) {
			RetryRename(a_file, gen, 0);
		}
	}

	std::filesystem::path Newest(const std::filesystem::path& a_file)
	{
		const auto waiting = g_waiting.find(a_file);
		return waiting != g_waiting.end() && waiting->second ? TempOf(a_file) : a_file;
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
