"""Runs the follower scripts on a made-up game (the Integration Hub's script_sim.py), no game needed:
  - how long a follower waited: ended by an order to one follower, to the whole party or by gathering it, or found ended
    at a talk start (NFF's own menu); told to wait again, the wait goes on;
  - the facts are never written into a file the Integration Hub gave to another NPC with the same last 6 digits;
  - the file is shared by every save: at a talk join someone who is not in this save's party loses what another save wrote
    of them, and a former follower has this save's own facts back.
usage: py -3 test/check_waits.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent / 'Integration Hub' / 'server' / 'tests'))
import script_sim  # noqa: E402

SCRIPTS = ROOT / 'Source' / 'Scripts'
REACH = 2048  # NFF's task 14
fails = 0


def check(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f': {detail}'))
    fails += not ok


class Follower(script_sim.papyrus_sim.Person):
    """A party member standing at a place; waiting is the WaitingForPlayer value NFF sets."""

    def __init__(self, game, name, base, place='Riverwood'):
        super().__init__(game, name, base)
        self.place, self.waiting = place, 0.0

    def GetActorValue(self, name): return self.waiting if name == 'WaitingForPlayer' else 1.0
    def GetBaseActorValue(self, name): return 20.0
    def GetLevel(self): return 10
    def GetCurrentLocation(self): return script_sim.papyrus_sim.Namespace(GetName=lambda: self.place)
    def GetParentCell(self): return None
    def GetActorBase(self): return script_sim.papyrus_sim.Namespace(GetFormID=lambda: self.form_id, IsUnique=lambda: True)
    def IsInFaction(self, faction): return False
    def MoveTo(self, *where): self.distance = 64.0


class Nff:
    """Nether's Follower Framework as far as these scripts call it. DoTaskAll 14 has set every member it reaches when it
    returns, as in NFF's own script."""
    varScript = None

    def __init__(self, members): self.members = members
    def QueryLooting(self): return False
    def SearchAlias(self, actor, kind): return None
    def FollowerWaitHere(self, actor, notify, forever): actor.waiting = 1.0
    def FollowerFollowMe(self, actor, notify): actor.waiting = 0.0

    def DoTaskAll(self, task, wait):
        assert task == 14
        for member in self.members:
            if member.distance <= REACH:
                member.waiting = float(wait)


def party(*people, talking=()):
    """A made-up game with these ("name", base id) as followers; talking: the names in the talk. NFF's menu is
    follower.waiting; game.events are the lines the talk was told."""
    main = script_sim.functions(SCRIPTS / 'MLWF_Main.psc', [
        'LookAtParty', 'FactsFor', 'TellNote', 'AfterOrder', 'PartyOrder', 'AfterPartyOrder', 'Gather', 'NpcPath', 'BaseId'])
    joined = re.search(r'(?ms)^Event OnNpcAdded\(.*?^EndEvent', (SCRIPTS / 'MLWF_Main.psc').read_text(encoding='utf-8'))[0]
    main += '\n' + joined
    facts = (SCRIPTS / 'MLWF_Facts.psc').read_text(encoding='utf-8')
    orders = dict(ORDER_JOIN=0, ORDER_LEAVE=1, ORDER_WAIT=2, ORDER_FOLLOW=3, ORDER_WEAR=6, ORDER_ATTACK=7, ORDER_BEHIND=8)
    members, told = script_sim.Array(), []
    nff = Nff(members)
    game = script_sim.start({'MLWF_Facts': facts, 'MLWF_Main': main}, {}, **orders, WARP_DISTANCE=2000.0, GATHER_RADIUS=8192.0,
                            Controller=lambda: nff, Hub=lambda: None, Talk=lambda: None, SameSpace=lambda a, b: True,
                            InTalk=lambda talk, actor: actor.name in talking, InParty=lambda nff, actor: actor in members,
                            PartyMembers=lambda nff: script_sim.Array([*members, None]), Tell=lambda notice, line: told.append(line),
                            TimingRow=lambda stage: None, WriteNffField=lambda nff, npc: None, CheckClothes=lambda npc: None)
    game.MLWF_Facts.CountHabits = lambda actor, stats: None  # not looked at here
    game.player.GetAngleZ = lambda: 0.0
    game.player.HasLOS = lambda other: True
    members.extend(Follower(game, name, base) for name, base in people)
    game.nff, game.members, game.told = nff, members, told
    game.MLWF_Main.LookAtParty()
    return game


def order(game, follower, wait):
    """"Wait here" or "follow me" to one follower in the talk."""
    (game.nff.FollowerWaitHere(follower, 0, 0) if wait else game.nff.FollowerFollowMe(follower, 0))
    game.MLWF_Main.AfterOrder(game.nff, 2 if wait else 3, follower)


def waited(game, follower):
    """The fact in the follower's file without its days, or ''."""
    return game.files.disk[game.MLWF_Main.NpcPath(follower)].get('fact_mlwf_waited', '').split('|')[-1]


def talk(game, day):
    game.day = day
    game.MLWF_Main.LookAtParty()


LYDIA = ('Lydia', 0x000A2C8E)

# --- one follower ----------------------------------------------------------------------------------------------------
game = party(LYDIA, talking=['Lydia'])
lydia = game.members[0]
order(game, lydia, wait=True)
talk(game, 110.5)
order(game, lydia, wait=True)
check('told to wait again: the first day stays', game.storage.GetIntValue(lydia, 'MLWF_WaitDay') == 100)
game.day = 111.0
order(game, lydia, wait=False)
check('...and the pickup counts the whole wait', waited(game, lydia) == 'You waited at Riverwood for 11 days until Kai came back for you.',
      waited(game, lydia))
order(game, lydia, wait=True)
check('a new wait after that starts on its own day', game.storage.GetIntValue(lydia, 'MLWF_WaitDay') == 111)

# --- the whole party ---------------------------------------------------------------------------------------------------
for name, follow in (('everyone, follow me', lambda game: game.MLWF_Main.PartyOrder(False)), ('gather', lambda game: game.MLWF_Main.Gather())):
    game = party(LYDIA, ('Mjoll', 0x00019DF9), ('Erik', 0x00065657), talking=['Lydia'])
    lydia, mjoll, erik = game.members
    game.MLWF_Main.PartyOrder(True)
    check(f'{name}: "everyone, wait" stamped the day for all', all(game.storage.GetIntValue(m, 'MLWF_WaitDay', -1) == 100 for m in game.members))
    erik.distance = 50000.0
    game.day = 102.0
    follow(game)
    line = 'Lydia waited at Riverwood for 2 days until Kai came back for them.'
    check(f'{name}: the wait ends that day and the talk is told', line in game.told, game.told)
    check(f'{name}: the fact is in the file at once', waited(game, lydia) == 'You waited at Riverwood for 2 days until Kai came back for you.',
          waited(game, lydia))
    check(f'{name}: a member outside the talk hears it in their own talk', not any('Mjoll' in told for told in game.told), game.told)
    check(f'{name}: a member too far away still waits', game.storage.GetIntValue(erik, 'MLWF_WaitDay', -1) == 100)
    talk(game, 103.5)
    check(f'{name}: the next talk start counts no extra days', waited(game, mjoll).startswith('You waited at Riverwood for 2 days until'), waited(game, mjoll))
    talk(game, 106.0)
    check(f'{name}: the fact goes after two days and does not come back', waited(game, mjoll) == '', waited(game, mjoll))

# --- NFF's own menu ------------------------------------------------------------------------------------------------------
game = party(LYDIA)
lydia = game.members[0]
game.MLWF_Main.PartyOrder(True)
lydia.waiting = 0.0
talk(game, 106.0)
check('picked up in NFF\'s menu on an unknown day: "up to"', waited(game, lydia) == 'You waited at Riverwood for up to 6 days until Kai came back for you.',
      waited(game, lydia))
game = party(LYDIA)
lydia = game.members[0]
lydia.waiting = 1.0
talk(game, 101.0)
lydia.waiting = 0.0
talk(game, 106.0)
check('neither day known: no number', waited(game, lydia) == 'You waited at Riverwood until Kai came back for you.', waited(game, lydia))

# --- two followers whose base ids end in the same 6 digits ---------------------------------------------------------------
SHARED = 'MantellaLivingWorld/npc/002F99.json'
game = party(LYDIA)
first, second = Follower(game, 'Suyeon', 0x2A002F99), Follower(game, 'Patra', 0x2B002F99)
check('the Hub\'s file name: the last 6 digits', game.MLWF_Main.NpcPath(first) == game.MLWF_Main.NpcPath(second) == SHARED)
game.members[:] = [first, second]
game.files.disk[SHARED] = {'base_full': '2A002F99', 'name': 'Suyeon'}  # the Hub: Suyeon is in the talk
talk(game, 101.0)
facts = game.files.disk[SHARED]
check('the talker\'s own facts are in the file', 'Patra' in facts.get('fact_mlwf_party', '') and 'Suyeon' not in facts['fact_mlwf_party'], facts)
game.files.disk.clear()
game.files.copies.clear()
talk(game, 102.0)
check('a file with no owner yet (an older version, no Hub) is written as before', 'fact_mlwf_party' in game.files.disk[SHARED])

# --- a file another save wrote -----------------------------------------------------------------------------------------
PATH = 'MantellaLivingWorld/npc/0A2C8E.json'


def followers_facts(game): return {k: v for k, v in game.files.disk.get(PATH, {}).items() if k.startswith('fact_mlwf_') or k == 'nff_days'}


def join(game, npc, day=None):
    game.day = day or game.day
    game.files.copies.clear()  # the Hub unloads the files at each talk
    game.MLWF_Main.OnNpcAdded(npc)


first = party(LYDIA)
lydia = first.members[0]
first.MLWF_Main.PartyOrder(True)
lydia.waiting = 0.0
talk(first, 106.0)
written = dict(first.files.disk[PATH], name='Lydia', fact_saved='90|-1|3|Saved once.')
check('the first save: in the party, with facts', len(followers_facts(first)) > 1 and 'nff_days' in written, written)
second = party()
second.files.disk[PATH] = dict(written)
stranger = Follower(second, *LYDIA)
join(second, stranger, 3.0)
check('another character who never had her along: the Followers facts and days are gone', followers_facts(second) == {}, followers_facts(second))
check("...and nobody else's fields", second.files.disk[PATH] == {'name': 'Lydia', 'fact_saved': '90|-1|3|Saved once.'}, second.files.disk[PATH])
saves = []
second.files.Save = lambda file, minify=False: saves.append(file)
join(second, stranger)
check('the next join finds nothing to change and saves nothing', saves == [], saves)

join(first, lydia)
own = followers_facts(first)
first.members.clear()  # dismissed
join(first, lydia)
apart = followers_facts(first)
first.files.disk[PATH] = {'name': 'Lydia', 'fact_mlwf_orders': '900|-1|2|From another save.'}
join(first, lydia)
check("a former follower: this save's own facts are back, the other save's are gone", followers_facts(first) == apart and 'nff_days' in apart, followers_facts(first))
first.members.append(lydia)
join(first, lydia)
check('in the party again: as before', followers_facts(first) == own, followers_facts(first))

print(f'{fails} failed')
raise SystemExit(1 if fails else 0)
