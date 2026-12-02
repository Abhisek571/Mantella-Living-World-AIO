"""Lore retrieval evaluation: player lines with the NPC, the place and what should come back (retrieval_cases.json),
run through lore.lookup and the NPC's home digest as the Mantella hooks run them.

  recall      expected facts that reached the NPC (lore lines or home digest), within the default lore budget
  precision   lore lines on the subject (they hold an 'expect' or 'about' text), of all lore lines sent; a line sent
              where none was wanted counts against it
  no-lore     lines where nothing should be looked up and nothing was
  leaks       forbidden text that reached an NPC (dungeon layouts and loot, hidden places, secrets, inside facts)

usage: py -3 -I tests/test_retrieval_eval.py [-v]     (-v prints every case); the unit test checks the floors"""
import inspect
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))

from lw_knowledge import knowledge as K  # noqa: E402
from lw_knowledge import lore as L  # noqa: E402

try:
    from lw_knowledge import home_digest as D  # noqa: E402
except ImportError:  # an older build without the home digest
    D = None

CASES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "retrieval_cases.json")
BUDGET = 150  # the default lore budget, one speaker
HAS_DB = os.path.exists(L.default_db_path())
NO_DB = "data/lore.sqlite not built (tools/build_lore.py)"
# the lowest numbers the evaluation must keep
MIN_RECALL, MIN_PRECISION, MIN_NO_LORE = 0.85, 0.75, 0.9


def load_cases():
    with open(CASES, encoding="utf-8") as f:
        return json.load(f)["cases"]


def _supported(fn, wanted: dict) -> dict:
    """Only the keyword arguments this build of the function takes (the same cases run before and after a change)."""
    accepted = inspect.signature(fn).parameters
    return {k: v for k, v in wanted.items() if k in accepted}


def _rulers(case) -> dict:
    return {K.norm_hold(hold): {"ruler": pair[0], "was": pair[1]} for hold, pair in (case.get("rulers") or {}).items()}


class Talk:
    """One NPC's side of a talk: the facts already told and the articles talked about, kept across lines."""

    def __init__(self, case, profile):
        self.case, self.profile = case, profile
        self.sent, self.recent = set(), []

    def ask(self, line, reply=""):
        wanted = {"world": {"quests": {}}, "sent": self.sent, "place": self.case.get("place"), "recent": self.recent,
                  "reply": reply, "rulers": _rulers(self.case)}
        return L.lookup(line, self.profile, BUDGET, **_supported(L.lookup, wanted))


def digest(case, profile) -> list[str]:
    if D is None:
        return []
    return D.digest_lines(profile, **_supported(D.digest_lines, {"levels": None, "rulers": _rulers(case), "dead": set()}))


def run_case(case) -> dict:
    profile = K.profile_for(case["npc"])
    talk = Talk(case, profile)
    for earlier in case.get("turns") or []:
        talk.ask(earlier)
    lines = talk.ask(case["line"], case.get("reply", ""))
    home = digest(case, profile)
    everything = " ".join(lines + home)
    expected = case.get("expect") or []
    return {"case": case, "lines": lines, "digest": home,
            "found": [e for e in expected if e.lower() in everything.lower()],
            "found_in_lore": [e for e in expected if e.lower() in " ".join(lines).lower()],
            "relevant": [l for l in lines if any(e.lower() in l.lower() for e in expected + (case.get("about") or []))],
            "leaks": [x for x in case.get("leak") or [] if x.lower() in everything.lower()]}


def evaluate(cases=None) -> dict:
    results = [run_case(c) for c in (cases or load_cases())]
    want = [r for r in results if r["case"].get("expect")]
    none = [r for r in results if r["case"].get("none")]
    expected = sum(len(r["case"]["expect"]) for r in want)
    sent = sum(len(r["lines"]) for r in results)
    return {"results": results, "cases": len(results),
            "recall": sum(len(r["found"]) for r in want) / max(1, expected),
            "recall_lore": sum(len(r["found_in_lore"]) for r in want) / max(1, expected),
            "precision": sum(len(r["relevant"]) for r in results) / max(1, sent),
            "no_lore": sum(1 for r in none if not r["lines"]) / max(1, len(none)),
            "leaks": sum(len(r["leaks"]) for r in results), "lines": sent,
            "tokens": sum(len(" ".join(r["lines"])) // 4 for r in results)}


def by_tag(report) -> dict:
    tags = {}
    for r in report["results"]:
        case = r["case"]
        # expected facts found; else (a no-lore line) nothing sent; else (a leak check) nothing leaked
        score = len(r["found"]) if case.get("expect") else int(not r["lines"]) if case.get("none") else int(not r["leaks"])
        for tag in case.get("tags") or ["-"]:
            got = tags.setdefault(tag, [0, 0])
            got[0] += score
            got[1] += len(case.get("expect") or []) or 1
    return tags


def table(report) -> str:
    rows = [f"{'cases':>6} {'recall':>7} {'(lore only)':>11} {'precision':>9} {'no-lore':>8} {'leaks':>6} {'lines':>6} {'tokens':>7}",
            f"{report['cases']:>6} {report['recall']:>7.2f} {report['recall_lore']:>11.2f} {report['precision']:>9.2f} "
            f"{report['no_lore']:>8.2f} {report['leaks']:>6} {report['lines']:>6} {report['tokens']:>7}"]
    rows.append("by tag: " + ", ".join(f"{t} {a}/{b}" for t, (a, b) in sorted(by_tag(report).items())))
    return "\n".join(rows)


def misses(report) -> list[str]:
    out = []
    for r in report["results"]:
        c = r["case"]
        missing = [e for e in c.get("expect") or [] if e not in r["found"]]
        extra = c.get("none") and r["lines"]
        if missing or extra or r["leaks"]:
            out.append(f"{c['id']}: {c['npc']} @ {c.get('place')}: {c['line']!r} missing={missing} leaks={r['leaks']} "
                       f"lines={r['lines']}")
    return out


@unittest.skipUnless(HAS_DB, NO_DB)
class RetrievalEvaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        L.reset()
        cls.report = evaluate()

    def test_the_case_file_is_well_formed(self):
        cases = load_cases()
        self.assertGreaterEqual(len(cases), 60)
        self.assertEqual(len({c["id"] for c in cases}), len(cases))
        self.assertGreaterEqual(sum(1 for c in cases if c.get("none")), 15)
        for c in cases:
            self.assertTrue(K.profile_for(c["npc"]), c["npc"])
            self.assertTrue(c.get("expect") or c.get("none") or c.get("leak"), c["id"])

    def test_nothing_leaks(self):
        self.assertEqual(self.report["leaks"], 0, "\n".join(misses(self.report)))

    def test_recall_and_precision_floors(self):
        report = self.report
        detail = table(report) + "\n" + "\n".join(misses(report))
        self.assertGreaterEqual(report["recall"], MIN_RECALL, detail)
        self.assertGreaterEqual(report["precision"], MIN_PRECISION, detail)
        self.assertGreaterEqual(report["no_lore"], MIN_NO_LORE, detail)


if __name__ == "__main__":
    report = evaluate()
    print(table(report))
    if "-v" in sys.argv:
        print("\n".join(misses(report)))
