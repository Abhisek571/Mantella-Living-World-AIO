"""How many tokens knowledge levels save: builds the knowledge part of the prompt for a few NPCs without levels and
with the levels the Integration Hub works out for them (awareness.py, nothing saved by the user), and prints the token
counts (4 characters a token, as the Hub counts).

  system prompt   common knowledge, identity line, home digest, what they know (their own dialogue), world knowledge
                  packs
  per reply       lore lines for a set of player questions, each asked on its own, at the default lore budget and at
                  the largest one; then questions about the place the talk is in (asked at the NPC's home, with
                  levels, at the default budget)

Reads only the shipped data and the Hub's code; no game, no model, nothing written.
usage: python tools/measure_levels.py        (the Integration Hub's server folder must sit next to Knowledge)"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUB_SERVER = os.path.join(os.path.dirname(ROOT), 'Integration Hub', 'server')
sys.path.insert(0, os.path.join(ROOT, 'server'))
sys.path.insert(0, HUB_SERVER)

from living_world import awareness as A  # noqa: E402  (registers living_world.awareness for Knowledge)
from lw_knowledge import home_digest as HD, hookup as H, knowledge as K, knows as N, levels as LV, lore as L  # noqa: E402
from lw_knowledge import world_knowledge as WK  # noqa: E402

PACKS = os.path.join(ROOT, 'SKSE', 'Plugins', 'MantellaSoftware', 'data', 'living_world', 'knowledge_packs')
STATES = {'MQ101': 2, 'MQ102': 2, 'MQ104': 1}  # after Helgen, civil war on
SAMPLE = (('Whiterun farmer', 'Severio Pelagia', '02C925', None),
          ('Whiterun guard', 'Whiterun Guard', '', None),
          ('Farengar', 'Farengar Secret-Fire', '013BBB', None),
          ('Brynjolf', 'Brynjolf', '01B07D', None),
          ('Lydia', 'Lydia', '0A2C8E', None),
          ('Serana', 'Serana', '002B6C', None),
          ('Lord Harkon', 'Lord Harkon', '003BA7', None),
          ('Child (Lars)', 'Lars Battle-Born', '013BAF', None),
          ('Custom, rated ancient being', 'Nyri', '', 'ancient being'))
QUESTIONS = ("Tell me about the dragons. Who is Alduin?", "What do you know about the Thalmor?",
             "Have you heard of the Dark Brotherhood or the Thieves Guild?", "What's at Bleak Falls Barrow?",
             "What can you tell me about Markarth and Solitude?", "Tell me about the Daedra and Molag Bal.",
             "What are the Elder Scrolls?", "Have you been to Cyrodiil?")
PLACE_QUESTIONS = ("Who rules this town?", "Where's the inn?", "Tell me about the temple.")
LORE_BUDGETS = (H.DEFAULT_LORE_BUDGET, H.MAX_LORE_BUDGET)


def tokens(text: str) -> int:
    return len(text) // 4 if text else 0


def profile_of(name, base, rated):
    """The shipped profile, or a bare one for a custom NPC (the Hub writes their home and race)."""
    found = K.profile_for(name, '', base)
    return found or {'name': name, 'race': 'Succubus', 'home': 'Whiterun', 'hold': 'Whiterun Hold',
                     'profession': 'commoner', 'source': K.GAME_SOURCE}


def levels_of(profile, rated):
    if rated:
        A.save(A.key(profile['name'], profile.get('race')), {'template': rated})
    return LV.for_npc(profile['name'], profile.get('race'), profile, None, {})


def system_tokens(profile, levels, packs, state) -> dict:
    view = WK.npc_view(profile.get('base_id', ''), {'name': profile['name'], 'location': profile.get('home') or ''},
                       profile, levels)
    chosen = WK.select(packs, state, [view], H.WK.game_state({}, {'quest_state': {}}), 'always', state['budget'])
    knows = '' if K.is_game_built(profile) else N.knows_block(profile['name'], profile.get('base_id', ''), STATES)
    digest = HD.digest_block([(profile['name'], profile, HD.digest_lines(profile, levels))])
    return {'common': tokens(H.common_knowledge(STATES, [levels] if levels else None)),
            'identity': tokens(H.identity_lines([profile])), 'digest': tokens(digest), 'knows': tokens(knows),
            'world': tokens(WK.system_block(chosen, [view]))}


def lore_tokens(profile, levels, budget, questions=QUESTIONS, place=None) -> int:
    return sum(tokens(' '.join(L.lookup(q, profile, budget, world={'quests': {}}, npc_levels=levels, place=place)))
               for q in questions)


def main() -> int:
    if not os.path.isdir(HUB_SERVER):
        print('The Integration Hub is not next to Knowledge; nothing to measure.')
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        A.PATH = os.path.join(tmp, 'awareness.json')  # never the user's own levels
        packs = WK.load_packs(PACKS)
        state = WK.load_state(os.path.join(tmp, 'state.json'))
        head = f"{'NPC':30} {'template':14} {'system before':>13} {'after':>6}"
        head += ''.join(f" {'lore@' + str(b) + ' before':>16} {'after':>6}" for b in LORE_BUDGETS)
        print(head)
        totals = [0] * (2 + 2 * len(LORE_BUDGETS))
        for label, name, base, rated in SAMPLE:
            profile = profile_of(name, base, rated)
            levels = levels_of(profile, rated)
            before, after = system_tokens(profile, None, packs, state), system_tokens(profile, levels, packs, state)
            row = [sum(before.values()), sum(after.values())]
            for budget in LORE_BUDGETS:
                row += [lore_tokens(profile, None, budget), lore_tokens(profile, levels, budget)]
            totals = [t + r for t, r in zip(totals, row)]
            cells = ''.join(f" {row[i]:>16} {row[i + 1]:>6}" for i in range(2, len(row), 2))
            print(f"{label:30} {levels['template']:14} {row[0]:>13} {row[1]:>6}{cells}")
            place_lore = lore_tokens(profile, levels, H.DEFAULT_LORE_BUDGET, PLACE_QUESTIONS, profile.get('home'))
            print(f"{'':30} {'':14} common {before['common']}->{after['common']}, identity {after['identity']}, "
                  f"digest {before['digest']}->{after['digest']}, knows {after['knows']}, "
                  f"world {before['world']}->{after['world']}, place questions {place_lore}")
        cells = ''.join(f" {totals[i]:>16} {totals[i + 1]:>6}" for i in range(2, len(totals), 2))
        print(f"{'total':30} {'':14} {totals[0]:>13} {totals[1]:>6}{cells}")
        print(f"\nlore: {len(QUESTIONS)} questions per NPC, each on its own; tokens summed over them")
        print(f"place questions: {len(PLACE_QUESTIONS)} per NPC, asked at their home with levels, default budget")
    return 0


if __name__ == '__main__':
    sys.exit(main())
