# Changelog

Every change to Mantella - Direct AI Connect. The Nexus page lists only the main changes for each version.

## 1.6.2 (2026-12-06)

### Fixed
- Setup Backend.cmd: choosing a Mantella.exe that an earlier version of the setup had built gave "Unsupported Mantella executable". It now says that the file is already patched and where to find the original.
- Clear Mantella voices were up to three times louder than the game's own dialogue at the same distance. They now fade with distance exactly as vanilla dialogue does, so only the direction differs. Mantella - Direct AI Connect.esp changed.

## 1.6.1 (2026-12-04)

### Fixed
- NPCs no longer lose ordinary lines, or whole replies, to the filter that keeps the model's planning text out of speech. Khajiit and others who speak of themselves by name ("J'zargo has many wares") were often silent, and lines such as "I'll answer as best I can" were left out.
- A talk that ends while the summary model is rate limited, overloaded or out of credit is no longer forgotten: it is kept and saved at the next launch (three tries, then unfinished_talk.archive.json). The log no longer says such a talk was saved.
- In a long talk with actions, trimming could leave an action's result behind without its action, and every later reply failed until the talk ended. Such a result is no longer sent.
- When the model answers only with an action it was not offered, it is asked again instead of the NPC staying silent.
- Group talks: a second NPC doing the same action as the one before is no longer taken for a repeat and dropped.
- "Group Talks: Followers Join": the start key's followers were forgotten when the talk started, so they never joined. Needs this version's MantellaConversation and MantellaRepository scripts.
- A talk saved only at the next launch (after a crash or a failed summary) keeps who heard each of your lines, so a whisper stays out of the others' memories, and a short talk between NPCs is no longer left out for its length.
- Group talks: when planning text was left out, the next line could be spoken by the wrong NPC. Each line now keeps its speaker.
- Someone who joins a running talk now remembers it from the first line said after they joined. Before, that line was missing from their memory, and more after a long talk was shortened. This also holds for a talk saved only at the next launch.
- A talk that could not be written because an NPC's memory file was locked is kept and saved at the next launch too. Needs Mantella Living World's Integration Hub of the same date for its memories.
- Group talks: words you whisper that nobody is close enough to hear are no longer given to the model, so others cannot repeat them. After a whisper someone did hear, the model is reminded that the others do not know it.
- The planning filter also catches a model thinking aloud about who heard a whisper, and no longer leaves out lines such as "The image is burned into my mind" or "I'll answer as Jarl".
- Vision on request: with one model per character or random models, the image now goes to the model that answers, and an image nobody used is not sent in a later talk.

## 1.6.0

### New
- Extensions now check the actions of one-on-one talks too (the check_actions hook used to run only in group talks), so Mantella Living World can stop an action you turned off, such as a follower walking out of the party on their own.
- A talk cut off by a crash or a closed game is remembered at the next talk: it is saved to the NPCs' memory once that talk's first reply is over. A talk whose save fails three times is kept in unfinished_talk.archive.json instead of being tried at every launch.
- Extensions can add to the speech recognizer's hint before you speak (new mic_prompt hook), for example the place and character names you are likely to say, so they are spelled right. Without an extension using it the hint is Mantella's own, as before.
- Clear Mantella voices: Mantella's voices now play equally in both ears and only get quieter with distance, so followers beside or behind you in a group talk are as easy to hear as the one in front. Before, every voice used Skyrim's headphone direction model, which drops a speaker at your side to almost one ear. Only Mantella's lines change; vanilla dialogue is untouched. Needs the new plugin Mantella - Direct AI Connect.esp (light, load it after Mantella.esp) and this version's MantellaConversation script. On by default; Mantella Living World's Settings page can turn it off (kept in SKSE/Plugins/StorageUtilData/MantellaLivingWorld/voices.json). Narrator lines and talks without the plugin play as before.
- Mantella's radiant talks and NPC approaches now ask Mantella Living World's pacing first when its Integration Hub is installed, so they follow its Chattiness setting (Quiet / Normal / Chatty) instead of starting on every 10-second check. Without the Hub they work as before.
- Group talks, earshot: only the NPCs who can hear you react to your line. An NPC in another room or cell, asleep, more than 12 metres away, or out of sight and more than 3 metres away did not hear it, and the model is told so in a short note before your words ("Heard by: Hulda. Skulvar did not hear this."). Nothing is added when everyone heard. The NPC you name is noted as the one you speak to and answers first.
- Group talks, whispers: start a line with "I whisper to Hulda, ..." (or "whisper Hulda: ..."). Only Hulda hears the words, if she is within 2 metres; the others are told only that you whispered to her. Mantella Living World keeps the whispered words out of the others' memories.
- New setting "Group Talks: Earshot and Whispers" (Actions tab, on by default) switches both off. Needs this version's MantellaConversation script; with an older script everyone hears every line, as before.
- The start key with no one under the crosshair (group talk) also adds up to 3 of your followers in the same cell within the radiant distance, who were left out when they were sneaking, talking or in a scene. New setting "Group Talks: Followers Join" (Actions tab, on by default) turns this off.
- In a fight, an NPC says at most 2 sentences per reply; their further lines are left out (a line that carries an action never is). New setting "Fights: Short Replies" (Actions tab, on by default) turns this off.
- Mantella Living World's MCM can switch "Group Talks: Earshot and Whispers", "Group Talks: Followers Join" and "Fights: Short Replies" in game: its choice (kept in SKSE/Plugins/StorageUtilData/MantellaLivingWorld/annoyances.json) wins over the setting in Mantella's menu. Without that file, Mantella's own settings apply.
- Vision on request: with the Look action enabled (Mantella's on-demand vision), an image is still sent with the first reply in a place and when you ask the NPC to look ("look at this", "what do you think of my armor"), instead of with every reply. With the Look action disabled, vision works as before (an image every reply).

### Fixed
- With the microphone (not Dual Input): when you took a while to answer, your words went back to the game to refresh its events first, and the microphone was never closed. It stayed open while the NPC spoke (so their voice or noise could be taken as your next reply) and the next turn never started listening afresh, which could leave the talk waiting for speech for good. It is now closed as soon as your words are in.
- Group talks: an action now goes to the NPC who should do it, not to whoever spoke last. Every action offered in a group or NPC-to-NPC talk has an optional "speaker" argument naming the NPC who does it (with no names in it, so the cached action list stays the same from talk to talk). When the model leaves it out, the action goes to the NPC the player named in their last line, else to the first NPC who spoke in that reply. Talks with one NPC work exactly as before. Needs this version's MantellaConversation script; with an older script the game picks the NPC as before.
- The log line "Sending action-only response" names who does each action in group talks.
- Player2 always failed with "401 Unauthorized": it sent a pasted key to Player2's web API, which only accepts a short-lived login token. Player2 now goes through the Player2 App on your PC (the port it writes to api.port, or 4315), with no key. PLAYER2_SECRET_KEY.txt is no longer used and can be deleted. Mantella's log now says plainly when the app is not running, you are not logged in, or your joules ran out. Not tested against the real Player2 App yet.
- Player2: after an NPC did an action, every later reply in that talk failed with "Failed to deserialize the JSON body ... untagged enum MessageContent". Mantella keeps the action turn in the history with no text, and Player2 refuses a message without text. That turn is now sent with empty text and the action kept. Not tested against the real Player2 App yet.

### Changed
- New extension hook `check_actions`: in group talks, an extension sees the actions about to go to the game, each with the NPC who does it, and can drop one (Mantella Living World uses it so an NPC never gets an action only another NPC in the talk may use).
- Code cleanup: long functions split into smaller steps, shared helpers, more offline tests. No change in what is sent to the model or shown in game.
- The model list request now tries again with a growing wait on a rate limit (429) or a server error (5xx).
- The patched Mantella exe built from this source has not been tested in game yet.

## 1.5.0 (2026-11-18)

### New
- Anthropic (Native, cached): up to 4 cache points placed by value: the newest message, the system prompt's own points (with Mantella Living World: the part every NPC shares, the NPC's fixed text, the end), the end of the action list, the last NPC reply. The action list and shared rules are read from the cache when you start talking to another NPC with the same actions within 5 minutes; before, the first reply of every talk wrote the whole prompt to the cache again.
- Without extensions, Mantella's "Current Scene" section (place, time, weather) moves from the system prompt to the newest message, so the cached prompt no longer has to be written again when the in-game hour turns.
- A cache point on a part too short for the model to cache only takes a slot nothing else needs.
- New setting "Anthropic: 1-Hour Cache" (LLM tab, advanced, off by default): keeps the cache for an hour instead of 5 minutes. Cache writes then cost twice the prompt price instead of 1.25 times, so it only saves money if you often pause 5 to 60 minutes.
- The cache log line also shows roughly where each cache point sits (in tokens), so a read can be matched to the point it reached. The cost log prices 1-hour cache writes correctly.
- Anthropic (Native, cached): the reply after an action's result keeps the action list (with actions switched off for that one reply) instead of dropping it, so the action list and system prompt are still read from the cache on that reply and the next one, instead of the whole prompt being written again. Other LLM services work as before.
- Extensions get the base ids of the NPCs being answered (`speaking_ids`) before each reply, so they know who speaks even before the game has written its speaker file.
- New extension hook `server_actions`: an extension can hand the game an action for a reply itself (Mantella Living World's experimental Console uses it). The `memory_text` hook is now told the game time of the update it is built for.
- Setup Backend.cmd also builds the OStim flows when Mantella Living World - OStim Expansion is installed (as its own mod or in the All in One), so Build Flows.cmd is only needed after changing animation packs. If the flows cannot be built, setup says so and the backend stays ready.
- Run Setup Backend.cmd again after updating.

### Fixed
- The NPC no longer says the model's own planning aloud ("I'll have her react and decide.", "I'll rate her appetite silently and reply in character.", remarks on the attached image). With thinking off before its first action call, a model sometimes writes its deliberation as text; every reply now goes to speech sentence by sentence and such sentences are left out (logged). On a reply that may call actions one sentence is held back, which costs the time one sentence takes to stream.
- Group and radiant talks raise every reply limit you set (max_tokens, max_completion_tokens, or max_tokens in extra_body) to at least 250, so a low limit under another name no longer wins; a whole-number decimal limit such as 500.0 counts. Dual Input: text typed while an NPC took the turn is no longer dropped silently; a notification says it was not sent.
- Group and radiant talks keep your own reply limit when it is set as max_completion_tokens (raised to 250 at least); before, a second limit of 250 replaced it and thinking models could reply with nothing.
- XTTS: a voice request that hangs now gives up after a time limit instead of freezing the talk and its end; an XTTS error is logged, and an NPC with no voice model no longer stops the line with an error.
- Setup tells Vortex users to Deploy, and INSTALL.txt has Vortex steps. Setup run with no keyboard input stops with its own message.
- The source notice lists every changed Mantella module.
- With Mantella's "Conversation summaries" switched off, extensions still save their own memories at the end of a talk (Mantella Living World saves its memories and starts the next talk fresh). Only Mantella's own summary is skipped.
- An NPC action that waits for its result (for example Inventory) no longer loses its follow-up reply when a game event asks the NPCs to react in between.
- Setup Backend.cmd builds the OStim flows only from a copy of OStim Expansion that is enabled in the Mod Organizer 2 profile it reads, and the setup output names that profile (the one last selected in Mod Organizer 2).
- Mantella no longer freezes (game and web UI stop responding) when a conversation starts before the NPC has joined it, for example right after the conversation restarts. The game now asks for your reply instead, and a reply that fails with an error no longer leaves Mantella stuck either.
- A helper model call made by an extension while a reply is running (Mantella Living World's Console) no longer waits for that reply to finish, which froze Mantella and its web UI.
- Lip files are generated even when the game is started from a launcher that sets NoDefaultCurrentDirectoryInExePath.
- A conversation started after loading a save in which the same NPCs were still listed in an earlier talk now sends those NPCs to Mantella. Before, the start request could carry no NPCs at all.
- Setup Backend.cmd: pointing it at an already patched Mantella.exe, or running it while Mantella.exe is in use, now says what to do and changes nothing. It also finds stock Mantella's Mantella.exe in Vortex's staging folder, and skips a copy it cannot read.

## 1.4.0 (2026-11-09)

### New
- An empty reply is retried up to 2 times on every service, unless the service says the request would fail again.

### Fixed
- Models that think silently before their first word were cancelled by the stall rescue; the first word may now take four times as long.
- A reply cut off by max_tokens ran half-written actions, and later dropped all of them; now only the last action, the only one that can be cut off, is dropped.
- First-turn and departed-NPC handling fixes.
- XTTS Accent now warns that it can cause static: the setting is renamed "XTTS Accent (can cause static)", its description starts with a warning, and the log warns once when it is on. It stays off by default and works as before when a player turns it on. With it on, XTTS reads English text with another language's rules (e.g. Portuguese for Imperials); in testing about 1 in 5 accented lines broke, with short lines running 7-14 seconds of static.

## 1.3.2 (2026-11-05)
- Removed the Portable Python option: run Setup Backend.cmd with Python 3.11.9 installed.
- If Python 3.11 is missing, the setup says where to get it.
- The install guide GIF also shows the Python install.

## 1.3.1 (2026-11-05)
- Portable Python option, so Python did not have to be installed (removed again in 1.3.2).
- If Python 3.11 is missing, the setup tells you how to get it.
- Step by step install guide GIF on the mod page.

## 1.3.0 (2026-11-03)
- Adds Player2 as an LLM service, with its own key file PLAYER2_SECRET_KEY.txt next to GPT_SECRET_KEY.txt. Not tested against Player2's service; Player2 does not say which AI model it runs.
- Setup asks for Python 3.11.9 or a newer 3.11. Run Setup Backend.cmd again after updating.

## 1.2.1 (2026-10-30)
- No change to the patched Mantella.exe; no need to run Setup Backend again.

## 1.2 (2026-10-29)
- Thinking off now works on every Claude model. This fixes empty replies and NPCs answering the same line twice on Sonnet 5.5.
- Opus 5.5 and Fable, which cannot turn thinking off, get the lowest effort instead (or the reasoning_effort you set).
- A thinking-off line written for another model no longer makes every reply fail with error 400.
- The empty-reply log shows which stop sequence ended the reply.
- Run Setup Backend.cmd again after updating.

## 1.1 (2026-10-29)
- Renamed to Mantella - Direct AI Connect.
- Anthropic (Native, cached): Claude through Anthropic's own API with prompt caching and model fallbacks; Anthropic (Official) kept.
- Dual Input built in (based on Mantella Dual Input 1.1, modified); disable the separate mod.
- Runs the Mantella Living World extensions with any LLM service.
- Thinking is sent back only on the latest tool turn, so newer Anthropic accounts no longer get errors after an action.
- Key files are read with any encoding.
- Setup verifies the exe it wrote and names antivirus when it is missing or cut short.
- The zip includes the four Papyrus script overrides and the full backend source.

## 1.0 (2026-10-21)
- First release. For Mantella 0.14. Install the ZIP as an MO2 mod and run Setup Backend.cmd once (Python 3.11).
