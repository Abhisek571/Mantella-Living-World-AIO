"""The player's line read for lore and world knowledge: Mantella's bracketed event lines, nested ones too, are no part
of what the player said (the nearby list's names were looked up as if the player had asked about them)."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

from lw_knowledge import hookup as H  # noqa: E402

NEARBY = "(Characters nearby (from nearest to furthest): Diego, Pedro)\n"


def ctx(*user_lines):
    return {"messages": [{"role": "user", "content": line} for line in user_lines]}


class PlayerLine(unittest.TestCase):
    def test_nested_nearby_event_dropped(self):
        line = H._player_line(ctx(NEARBY + "Hi Juan, how is your day going?"))
        self.assertEqual(line, "Hi Juan, how is your day going?")
        self.assertNotIn("Diego", line)
        self.assertNotIn("Pedro", line)

    def test_name_the_player_says_is_kept(self):
        self.assertEqual(H._player_line(ctx(NEARBY + "What about Pedro?")), "What about Pedro?")

    def test_doubly_nested_event_dropped(self):
        self.assertEqual(H._player_line(ctx("((Player handed Faendal 600 gold (a bribe).)) Thanks.")), "Thanks.")

    def test_only_events_is_empty(self):
        self.assertEqual(H._player_line(ctx(NEARBY)), "")

    def test_list_content_and_no_user_message(self):
        message = {"role": "user", "content": [{"type": "text", "text": NEARBY + "Hello."}]}
        self.assertEqual(H._player_line({"messages": [message]}), "Hello.")
        self.assertEqual(H._player_line({"messages": [{"role": "assistant", "content": "Hi."}]}), "")


if __name__ == "__main__":
    unittest.main()
