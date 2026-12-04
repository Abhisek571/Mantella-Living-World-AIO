"""Offline checks that run the touch scripts themselves on a made-up game (the OStim Expansion tests' script_sim.py).

1. A session whose touches Awwww's summary has no count for (hug, sitting, feet up, thigh, caress, ears) is told with the
   consent note; counted touches read as before; a session with no touch stays silent.
2. Aiming at someone sets refusals only with Awwww 2.2.1 or later; a version that cannot be told counts as new enough.
3. A shy NPC refuses a kiss while a person (a child too) can see them; an animal, or someone asleep or out of sight, is
   no onlooker. Found by powerofthree's area search (over an outdoor cell border too) or, when it misses them or is not
   installed, by the cell's own list; nobody twice, nobody dead, disabled or too far away.
4. The preference fact in the NPC's file (shared by every save) is made this save's at each join, with its own day; a file
   the Integration Hub gave to another plugin's NPC is neither read nor written.

usage: py -3 check_scripts.py
Exit code 1 on any failure.
"""
import os, sys

TOUCH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(TOUCH), 'OStim Expansion', 'test'))
import script_sim  # noqa: E402
from script_sim import Array, Namespace  # noqa: E402

SCRIPTS = os.path.join(TOUCH, 'Source', 'Scripts')
NOTHING_COUNTED = 'v=1;end=;mood=smiling;rel=friend;gentle=0;rough=0;kisses=0;french=0;pecks=0;pokes=0;pinches=0;boops=0;flicks=0;chin=0;lap=0;asleep=0'
fails = []


def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok:
        fails.append(msg)


class Actor:
    def __init__(self, name, sex=1, person=True, sleep_state=0, sees=True, distance=100.0, dead=False, disabled=False):
        self.name, self.sex, self.person, self.sleep_state, self.sees = name, sex, person, sleep_state, sees
        self.distance, self.dead, self.disabled, self.cell = distance, dead, disabled, None

    def GetDisplayName(self): return self.name
    def GetLeveledActorBase(self): return self
    def GetActorBase(self): return self
    def GetSex(self): return self.sex
    def GetFormID(self): return 0x1001
    def GetRelationshipRank(self, other): return 1
    def GetActorValue(self, name): return 2.0
    def GetActorValuePercentage(self, name): return 1.0
    def GetSleepState(self): return self.sleep_state
    def GetSitState(self): return 0
    def GetDistance(self, other): return self.distance
    def GetParentCell(self): return self.cell
    def IsDisabled(self): return self.disabled
    def GetCurrentScene(self): return None
    def GetCurrentPackage(self): return None
    def GetFurnitureReference(self): return None
    def IsInFaction(self, faction): return False
    def HasKeyword(self, keyword): return self.person
    def HasLOS(self, target): return self.sees
    def IsDead(self): return self.dead
    def IsInCombat(self): return False
    def IsBleedingOut(self): return False
    def IsGuard(self): return False
    def IsPlayerTeammate(self): return False


class Cell:
    """A cell's own list: GetNumRefs and GetNthRef go by the base form's type (43, an NPC record), not by 62."""
    def __init__(self, people): self.people = people
    def GetNumRefs(self, form_type=0): return len(self.people) if form_type == 43 else 0
    def GetNthRef(self, at, form_type=0): return self.people[at] if form_type == 43 else None


def new_game(awwww='Awww.esp', version=0x02020010, nearby=(), in_cell=(), po3=True):
    calls = []
    game = script_sim.load(
        SCRIPTS, ('MLWT_Touch', 'MLWT_Consent'), SKSE=Namespace(GetPluginVersion=lambda name: version if name == 'Awww' else 1 if po3 else -1),
        **({'PO3_SKSEFunctions': Namespace(FindAllReferencesOfFormType=lambda center, kind, radius: Array(nearby if kind == 62 else ()))} if po3 else {}),
        Awww=Namespace(**{name: lambda *a, name=name: calls.append(name) or True for name in ('Refuse', 'Allow', 'Interrupt')}))
    game.calls, game.told, game.scores = calls, [], []
    game.player, game.lydia = Actor('Hadvar', 0), Actor('Lydia')
    game.player.cell = Cell(in_cell)
    touch, consent = game.MLWT_Touch, game.MLWT_Consent
    for script in (touch, consent):
        script.PlayerRef = game.player
        script.Game.IsPluginInstalled = lambda plugin: plugin == awwww
    touch.Consent, consent.Touch = (lambda: consent), (lambda: touch)
    touch.IsMinor, touch.Log = (lambda npc: False), (lambda text: None)
    touch.Tell = lambda npc, line: game.told.append(line)
    touch.Score = lambda npc, weight: game.scores.append(weight)
    consent.OwnNpcPath, consent.NpcPath = consent.NpcPath, lambda npc: ''
    return game


def session(touches, summary=NOTHING_COUNTED, note=''):
    """One Awwww session from start to end; what was told."""
    game = new_game()
    game.MLWT_Consent.OnAwwwSceneStarted('Awww_SceneStarted', 'v=1;rel=friend;lover=0;seated=0;asleep=0', 0.0, game.lydia)
    for key in touches:
        game.MLWT_Consent.OnAwwwTouchStarted('Awww_TouchStarted', f'v=1;touch={key};rel=friend;lover=0;held=0;sit=0', 1.0, game.lydia)
    if note:
        game.storage.SetStringValue(game.lydia, 'MLWT_EndNote', note)
    game.MLWT_Touch.OnAwwwEnded('Awww_SceneEnded', summary, 0.0, game.lydia)
    return game


def uncounted_touches():
    print('1. touches the summary does not count')
    for key, want in (('hug', 'Hadvar hugged Lydia.'), ('sit', 'Hadvar sat down with Lydia.'), ('feetup', 'Hadvar had Lydia put the feet up.'),
                      ('thigh', "Hadvar touched Lydia's thigh."), ('caress', "Hadvar caressed Lydia's cheek."), ('ears', "Hadvar scratched Lydia's ears.")):
        told = session([key]).told
        check(told == [want + ' Lydia was smiling.'], f'only {key}: {told}')
    game = session(['hug'], note=' Lydia told Hadvar to stop.')
    check(len(game.told) == 1 and game.told[0].endswith(' Lydia told Hadvar to stop.') and game.scores == [1.0], 'with the note on how it ended, and the care')
    told = session(['boop', 'hug', 'sit'], NOTHING_COUNTED.replace('boops=0', 'boops=2')).told
    check(told == ["Hadvar booped Lydia's nose twice, hugged her and sat down with her. Lydia was smiling."], f'with a counted one: {told}')
    every = NOTHING_COUNTED.replace('=0', '=1').replace('asleep=1', 'asleep=0')
    told = session(list(game.MLWT_Consent.touchKeys), every).told
    check(len(told) == 1 and "touched her thigh" in told[0], 'every touch in one session fits')
    told = session(['boop'], NOTHING_COUNTED.replace('boops=0', 'boops=1')).told
    check(told == ["Hadvar booped Lydia's nose. Lydia was smiling."], f'a counted touch is told once: {told}')
    check(session([]).told == [], 'a session with no touch says nothing')


def without_awwww():
    print('2. aiming without Awwww 2.2.1')
    for name, awwww, version, wanted in (('not installed', '', -1, False), ('2.2.0', 'Awww.esp', 0x02020000, False),
                                         ('2.2.1', 'Awww.esp', 0x02020010, True), ('version not known', 'Awww.esp', -1, True)):
        game = new_game(awwww, version)
        game.MLWT_Consent.OnCrosshairRefChange(game.lydia)
        check(bool(game.calls) == wanted, f'{name}: {"refusals set" if wanted else "nothing called"}')


def onlookers():
    print('3. who counts as watching')
    for name, nearby, private in (('nobody', [], True), ('a person', [Actor('Nazeem')], False),
                                  ('a dog and a chicken', [Actor('Meeko', person=False), Actor('Chicken', person=False)], True),
                                  ('a dog and a person', [Actor('Nazeem'), Actor('Meeko', person=False)], False),
                                  ('a person asleep', [Actor('Nazeem', sleep_state=3)], True),
                                  ('a person who cannot see them', [Actor('Nazeem', sees=False)], True)):
        game = new_game(nearby=nearby)
        game.forms[0x013794, 'Skyrim.esm'] = 'ActorTypeNPC'
        consent = game.MLWT_Consent
        consent.EnsureTables()
        consent.Trait = lambda npc: consent.TRAIT_SHY
        reasons = Array([''] * len(consent.touchKeys))
        consent.PrivacyReasons(game.lydia, reasons, consent.TIER_PARTNER)
        refused = reasons[consent.KeyIndex('kiss')] != ''
        check(refused != private, f'{name}: the kiss is {"refused" if refused else "fine"}')


def who_is_around():
    nazeem, far, dead, gone = Actor('Nazeem'), Actor('Ysolda', distance=5000.0), Actor('Mikael', dead=True), Actor('Jon', disabled=True)
    for name, options, wanted in (
            ('the area search alone (across a cell border)', dict(nearby=[nazeem]), ['Nazeem']),
            ('only the cell has them (moved here by MoveTo)', dict(in_cell=[nazeem, far]), ['Nazeem']),
            ('in both', dict(nearby=[nazeem], in_cell=[nazeem]), ['Nazeem']),
            ("without powerofthree's extender", dict(nearby=[far], in_cell=[nazeem], po3=False), ['Nazeem']),
            ('dead or disabled', dict(nearby=[dead, gone], in_cell=[dead, gone]), []), ('nobody', {}, [])):
        found = [actor.name for actor in new_game(**options).MLWT_Touch.LivingAround(1400.0)]
        check(found == wanted, f'{name}: {found}')


PATH, PREFS = 'MantellaLivingWorld/npc/001001.json', 'fact_mlwt_prefs'


def preference_fact():
    print('4. the preference fact of this save')

    def save(liked, file):
        game = new_game()
        game.json.files[PATH] = file
        game.forms[0x000823, 'Mantella Living World - Integration Hub.esp'] = Namespace(BaseId=lambda npc: '001001', Hex=lambda form_id: f'{form_id:08X}')
        consent = game.MLWT_Consent
        consent.NpcPath = consent.OwnNpcPath
        consent.StringUtil.Split = lambda text, mark: Array(text.split(mark))
        game.MLWT_Touch.AwwwTarget = lambda sender: None
        game.MLWT_Touch.JoinParts = lambda parts, count: ' and '.join(parts[:count])
        for key in liked:
            game.storage.SetIntValue(game.lydia, consent.KEY_PREF + key, 5)
            game.storage.SetFloatValue(game.lydia, consent.KEY_PREF_AT + key, 1000.0)
        return game

    def join(game, day):
        game.day = day
        game.MLWT_Consent.OnNpcAdded(game.lydia)
        return game.json.files[PATH].get(PREFS, '')

    file = {'name': 'Lydia'}
    old, new = save(['pat'], file), save([], file)
    check(join(old, 100.5) == '100|-1|2|Likes head pats.', f'this save: {file}')
    check(join(new, 3.0) == '', 'another character: removed')
    check(join(old, 105.0) == '100|-1|2|Likes head pats.', 'back in the first save, with its own day')
    file[PREFS] = '300|-1|2|Likes head pats.'
    check(join(old, 106.0).startswith('100|'), "a later save's day goes")
    file[PREFS] = '90|-1|2|Likes head pats.'
    check(join(save(['pat'], file), 106.0).startswith('90|'), 'a save from before the day was kept keeps the day of the file')
    other = {'base_full': '2A001001', 'maras': 3, 'awww': 1}
    game = save(['pat'], other)
    join(game, 100.5)
    game.MLWT_Consent.MarkInScene(game.lydia, True, True)
    check(other == {'base_full': '2A001001', 'maras': 3, 'awww': 1}, f"another plugin's NPC holds the file: not written {other}")
    check(game.MLWT_Consent.NpcFileInt(game.lydia, 'maras') == -1, '...and their marriage is not read as hers')
    other['base_full'] = '00001001'
    check(join(game, 101.0) == '101|-1|2|Likes head pats.', 'her own talk: the Hub gave her the file')


uncounted_touches()
without_awwww()
onlookers()
who_is_around()
preference_fact()
print(f'\n{len(fails)} failure(s)')
sys.exit(1 if fails else 0)
