"""Offline tests for player claims checked against the game (server/living_world/claims.py).
Run with a Python 3.11: test_claims.py <repo server dir>"""
import sys
from pathlib import Path

SERVER = Path(sys.argv[1])
sys.path.insert(0, str(SERVER))
from living_world import claims, settings

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


WORLD = {'hold': 'Whiterun', 'thane': ['Whiterun'], 'guilds': {'Companions': 'Circle'}, 'mq_stage': 1}

# test_thane
check('true thane claim adds nothing', claims.note("I am the Thane of Whiterun, step aside.", WORLD) == '')
check('false thane claim by city name', claims.false_claims("I'm Thane of Riften.", WORLD) == ['the player is not Thane of the Rift'])
check('false thane claim by hold name', claims.false_claims("i am thane of the Pale", WORLD) == ['the player is not Thane of the Pale'])
check('unknown hold word adds nothing', claims.false_claims("I'm thane of nothing", WORLD) == [])

# test_dragonborn
check('Dragonborn before the game knows', claims.false_claims('I am the Dragonborn!', WORLD) == ['nobody knows the player as the Dragonborn'])
check('Dragonborn once known adds nothing', claims.false_claims('I am Dovahkiin.', dict(WORLD, mq_stage=2)) == [])
check('a denial is no claim', claims.false_claims("I am not the Dragonborn.", WORLD) == [])

# test_guilds
check('member of a guild the player is in', claims.false_claims("I'm a member of the Companions.", WORLD) == [])
check('member of a guild the player is not in', claims.false_claims("I'm in the Thieves Guild, friend.", WORLD) == ['the player is not one of the Thieves Guild'])
check('head title the player lacks', claims.false_claims("I am the Harbinger.", WORLD) == ['the player is not the Harbinger of the Companions'])
check('head title the player has', claims.false_claims("I'm the Harbinger.", dict(WORLD, guilds={'Companions': 'Harbinger'})) == [])
check('Arch-Mage spelled both ways', claims.false_claims("I'm the archmage", WORLD) == claims.false_claims("I'm the Arch-Mage", WORLD) != [])

# test_without_facts
check('no World file: nothing', claims.note('I am the Dragonborn and Thane of Riften.', None) == '')
check('older World without guilds or stage: only what it has', claims.false_claims("I am the Dragonborn. I'm thane of Riften.", {'thane': []})
      == ['the player is not Thane of the Rift'])
check('plain talk: nothing', claims.note('Where is the blacksmith?', WORLD) == '')

# test_note_shape
text = claims.note("I'm the Thane of Solitude. I am the Dragonborn.", WORLD)
check('one line, both facts, doubt allowed', text.startswith('(Not so in the game: ') and 'Haafingar' in text and 'Dragonborn' in text
      and text.endswith('may doubt the claim.)'), text)
check('setting on by default', settings.DEFAULTS['claim_check'] is True)

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
