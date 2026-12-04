"""Misheard names fixed before the lore lookup: the speech recognizer's near misses become the lore name, while known
names and ordinary words are never changed; the model is told what the player most likely said."""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

from lw_knowledge import hookup as H  # noqa: E402
from lw_knowledge import lore as L  # noqa: E402
from lw_knowledge import mic_names as MN  # noqa: E402
from lw_knowledge import name_fix as NF  # noqa: E402

HAS_DB = os.path.exists(L.default_db_path())
SMALL = NF.NameIndex(["dwemer", "markarth", "ondolemar", "thalmor", "bannered mare", "riverwood", "brynjolf",
                      "seren", "serana", "tilma", "mount anthor"] + list(MN.CORE_NAMES), MN.CORE_NAMES)

# heard by the recognizer -> fixed (from live tests and likely misses)
MISSES = [
    ("What do you know about Twema Ruins?", "What do you know about Dwemer Ruins?"),
    ("And who rules Marketh?", "And who rules Markarth?"),
    ("Have you heard of a man called on Dolma?", "Have you heard of a man called Ondolemar?"),
    ("What do you know about the Thalmo in Skirim?", "What do you know about the Thalmor in Skyrim?"),
    ("I spoke with Brinjolf in Riften.", "I spoke with Brynjolf in Riften."),
    ("Have you met Serena?", "Have you met Serana?"),
]
LEFT_ALONE = [
    "Who runs the in here, then?", "Tell me about Markarth and Solitude.", "I met Lydia at the Bannered Mare.",
    "Thanks, I will see you in Riverwood.", "My name is Kevin.", "We fought a Dragon near the Mountain.",
    "I need Some Help with a Big Problem.", "Twema is what I said.", "", "Can you help me, Sir?",
    "What is Ulfric's plan?",
    "Have you ever been to Marcus?",
    # names of followers and other modded NPCs, which an obscure or only roughly similar lore name must never replace
    "I love you, Talia.", "How is Talia today?", "Have you seen Auri?", "I travel with Kaidan.", "Ask Vilja about it.",
    "This is Taliesin.", "Do you like Briana?", "Where is Blair?", "So tell me, is Olivia here?", "I miss Soren.",
]


# right as heard: the plural or singular of a known name, an ordinary word, and real NPCs the lore file does not hold
KNOWN_FORMS = ["Are you Argonians?", "I hate the Greybeard.", "We are all Mortals here."]
PROFILE_NAMES = ["Where is Elsif?", "Have you met Rongeir?", "Ask Fringar about it."]


class SkeletonTests(unittest.TestCase):
    def test_sounds(self):
        self.assertEqual(NF.skeleton("Dwemer"), NF.skeleton("Twema"))
        self.assertEqual(NF.skeleton("Ondolemar"), NF.skeleton("ondolma"))
        self.assertEqual(NF.skeleton("Skyrim"), NF.skeleton("Skirim"))
        self.assertEqual(NF.skeleton(""), "")


class FixTests(unittest.TestCase):
    def test_misses_are_fixed(self):
        for heard, meant in MISSES:
            with self.subTest(heard=heard):
                self.assertEqual(NF.fix(heard, SMALL)[0], meant)

    def test_known_names_and_ordinary_words_stay(self):
        for line in LEFT_ALONE:
            with self.subTest(line=line):
                self.assertEqual(NF.fix(line, SMALL), (line, []))

    def test_plural_and_singular_of_a_known_name_stay(self):
        for line in KNOWN_FORMS:
            with self.subTest(line=line):
                self.assertEqual(NF.fix(line, SMALL), (line, []))

    def test_only_well_known_names_are_guessed(self):
        index = NF.NameIndex(["markus", "serana"], ["serana"])  # Markus: an obscure lore name; Serana: well known
        self.assertEqual(NF.fix("Have you met Markos?", index), ("Have you met Markos?", []))
        self.assertEqual(NF.fix("Have you met Serena?", index)[0], "Have you met Serana?")

    def test_a_name_of_the_talk_is_never_changed(self):
        self.assertEqual(NF.fix("Have you met Serena?", SMALL, {"serena"}), ("Have you met Serena?", []))
        self.assertEqual(NF.fix("Is this Serena's bow?", SMALL, {"serena"}), ("Is this Serena's bow?", []))
        self.assertEqual(NF.fix("Did Serena see Marketh?", SMALL, {"serena"})[0], "Did Serena see Markarth?")

    def test_no_index(self):
        self.assertEqual(NF.fix("And who rules Marketh?", None), ("And who rules Marketh?", []))

    def test_a_tie_between_two_unknown_names_fixes_nothing(self):
        tied = NF.NameIndex(["brankarl", "brankerl"], ["brankarl", "brankerl"])
        self.assertIsNone(tied.best("Brankirl"))

    def test_note(self):
        self.assertEqual(NF.note([]), "")
        self.assertEqual(NF.note([("Marketh", "Markarth")]), '(The player said Markarth (written "Marketh"); the transcript misspelled it. Answer as if you heard it clearly.)')


def _talk(*messages):
    return {"messages": [{"role": role, "content": content} for role, content in messages]}


class TalkNamesTests(unittest.TestCase):
    """Names the conversation already holds: the prompt, the NPCs' replies and the game's event lines."""

    def setUp(self):
        for target, value in (("_conversation", {"player": "Marketha Vane"}), ("exe_speaker_names", ({}, ["Serena Dusk"]))):
            patcher = mock.patch.object(H, target, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_prompt_replies_and_event_lines_count(self):
        names = H.talk_names(_talk(("system", "You are Talia, a friend of Kaidan's."), ("assistant", "Ask Vilja."),
                                   ("user", "(Characters nearby (from nearest to furthest): Auri, Pedro) Hello.")))
        self.assertLessEqual({"talia", "kaidan", "vilja", "auri", "pedro"}, names)

    def test_speakers_and_player_count_without_messages(self):
        self.assertLessEqual({"serena", "dusk", "marketha", "vane"}, H.talk_names({}))

    def test_the_players_own_words_do_not_count(self):
        # said twice, a misheard name is still misheard
        self.assertNotIn("marketh", H.talk_names(_talk(("user", "Who rules Marketh?"), ("user", "I said Marketh!"))))

    def test_content_parts_and_odd_messages(self):
        ctx = {"messages": [{"role": "system", "content": [{"type": "text", "text": "You are Talia."}]}, {"role": "assistant"}]}
        self.assertIn("talia", H.talk_names(ctx))

    def test_the_lookup_gets_the_players_own_spelling(self):
        ctx = _talk(("system", "You are Serena Dusk."), ("user", "How are you, Serena?"))
        with mock.patch.object(H, "name_index", return_value=SMALL):
            self.assertEqual(H.heard_right("How are you, Serena?", ctx), ("How are you, Serena?", ""))
            self.assertEqual(H.heard_right("Have you seen Marketh?", ctx)[0], "Have you seen Markarth?")

    def test_every_turn_of_a_talk_stays_clean(self):
        ctx = _talk(("system", "You are Serena Dusk."), ("user", "How are you, Serena?"))
        with mock.patch.object(H, "name_index", return_value=SMALL), mock.patch.object(H, "speaker_pairs", return_value=[]),                 mock.patch.object(H, "world_speakers", return_value=[]), mock.patch.object(H, "mode", return_value="full"),                 mock.patch.object(H, "world_reply_lines", return_value=([], 0)):
            for _ in range(3):
                self.assertEqual(H.extra_user_text(ctx), "")
                ctx["messages"] += _talk(("assistant", "Well enough."), ("user", "Good to hear, Serena."))["messages"]


class HookupTests(unittest.TestCase):
    def test_heard_right_never_raises(self):
        with mock.patch.object(H, "name_index", side_effect=RuntimeError("broken")):
            self.assertEqual(H.heard_right("And who rules Marketh?"), ("And who rules Marketh?", ""))

    @unittest.skipUnless(HAS_DB, "data/lore.sqlite not built (tools/build_lore.py)")
    def test_real_lore_names(self):
        for heard, meant in MISSES:
            with self.subTest(heard=heard):
                self.assertEqual(H.heard_right(heard)[0], meant)
        for line in LEFT_ALONE + KNOWN_FORMS + PROFILE_NAMES:
            with self.subTest(line=line):
                self.assertEqual(H.heard_right(line), (line, ""))


if __name__ == "__main__":
    unittest.main()
