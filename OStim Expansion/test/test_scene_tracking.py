"""Offline checks for the scene tracking: the scripts themselves run on a made-up game (script_sim.py). No game needed.

1. A child who comes near ends the player's scene whatever the MCM toggles say; "Live scene lines" off only silences the
   lines (the scene is still counted and its aftercare opens).
2. Once a child ended a scene nothing more is told about it and it is not tracked again while the stop waits out a
   climax; a stop left over in a save does not keep the next scene untracked.
3. ScenePace works on a save from before it existed, with no built flows.
4. A second Undress takes off what the game put back on.
5. An NPC's file the Integration Hub gave to another plugin's NPC (same last 6 digits) is not written by a refresh or a
   scene's start or end; the scene is still tracked on the actor.
6. Favourite positions with a day that is still to come (a later save wrote them) get this save's day.

usage: py -3 test/test_scene_tracking.py
"""
import os, sys

TEST = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TEST)
import script_sim  # noqa: E402
from script_sim import Array, Global, Namespace  # noqa: E402

SCRIPTS = os.path.join(os.path.dirname(TEST), 'Source', 'Scripts')
NAMES = ('MAE_Live', 'MAE_Text', 'MAE_Affection', 'MAE_Aftercare', 'MAE_Together', 'MAE_Positions', 'MAE_Npc')
PLUGIN = 'Mantella Living World - OStim Expansion.esp'
CLIMAX = 'ostim_actor_orgasm'
fails = []


def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok:
        fails.append(msg)


class Actor:
    def __init__(self, name, child=False, child_race=False, dead=False):
        self.name, self.child, self.dead, self.excitement = name, child, dead, 0.0
        self.race = 'NordRaceChild' if child_race else 'NordRace'
        self.worn, self.unequipped, self.cell, self.distance = {}, [], None, 300.0

    def GetDisplayName(self): return self.name
    def IsChild(self): return self.child
    def GetRace(self): return self.race
    def IsDead(self): return self.dead
    def IsDisabled(self): return False
    def IsInCombat(self): return False
    def IsUnconscious(self): return False
    def IsSneaking(self): return False
    def IsInInterior(self): return True
    def HasLOS(self, other): return True
    def HasMagicEffectWithKeyword(self, keyword): return False
    def GetSleepState(self): return 0
    def GetCurrentLocation(self): return None
    def GetParentCell(self): return self.cell
    def GetDistance(self, other): return self.distance
    def GetWornForm(self, mask): return self.worn.get(mask)

    def UnequipItem(self, item, prevent=False, silent=False):
        self.unequipped.append(item)
        self.worn = {mask: worn for mask, worn in self.worn.items() if worn is not item}


class Scene:
    """The game with one OStim scene in it: Mjoll and the player. Test mode is on, so every line lands in log."""

    def __init__(self, lines=1, onlookers=1):
        self.log, self.stopped, self.running, self.around, self.poll = [], [], True, [], None
        self.in_cell = []  # whom only the cell's own list has: the area search misses NPCs a script has moved
        self.scene_id, self.waited, self.during_wait, self.registered = 'missionary', 0.0, None, []
        self.mjoll = Actor('Mjoll')
        self.cast = Array([None, self.mjoll])
        self.speed = 1
        nothing = lambda *a, **k: None
        game = self.game = script_sim.load(
            SCRIPTS, NAMES,
            OThread=Namespace(IsRunning=lambda t: self.running and t == 0, GetScene=lambda t: self.scene_id, Stop=self.stop,
                              GetActors=lambda t: self.cast if self.running and t == 0 else Array(), GetFurniture=lambda t: None,
                              HasMetadata=lambda t, tag: False, GetSpeed=lambda t: self.speed),
            OActor=Namespace(GetExcitement=lambda a: a.excitement, IsInOStim=lambda a: self.running and a in self.cast,
                             GetThreadID=lambda a: 0),
            OMetadata=Namespace(IsTransition=lambda s: False, GetMaxSpeed=lambda s: 4, GetActionType=lambda s, a: a,
                                FindActionsSuperloadCSVv2=lambda s, AnyActionTag='': Array(['vaginalsex'])),
            MiscUtil=Namespace(GetRaceEditorID=lambda race: race, ScanCellNPCs=lambda center, radius: Array(self.around),
                               WriteToFile=lambda path, text, append, stamp: self.log.append(text.split('|', 1)[1].strip())),
            PO3_SKSEFunctions=Namespace(FindAllReferencesOfFormType=lambda center, kind, radius: Array([game.player, *self.around])),
            Keyword=Namespace(GetKeyword=lambda name: None), ModEvent=Namespace(Create=lambda name: 0),
            RegisterForSingleUpdate=lambda seconds: setattr(self, 'poll', seconds), UnregisterForUpdate=nothing,
            RegisterForModEvent=lambda event, name: self.registered.append(event))
        player = game.player = Actor('Kai')
        self.cast[0] = player
        player.cell = Namespace(GetNumRefs=lambda kind: len(self.in_cell) if kind == 43 else 0, GetNthRef=lambda i, kind: self.in_cell[i])
        settings = {'MAE_LiveSceneLines': lines, 'MAE_LiveSceneCooldown': 45, 'MAE_TalkBandChance': 1, 'MAE_TalkGap': 10,
                    'MAE_DirtyTalk': 0, 'MAE_TestMode': 1}
        for name in NAMES:
            script = getattr(game, name).__dict__
            script['PlayerRef'] = player
            script.update({key: Global(value) for key, value in settings.items()})
            script['Utility'] = Namespace(GetCurrentGameTime=lambda: game.day, GetCurrentRealTime=lambda: game.real, Wait=self.wait,
                                          RandomFloat=lambda low, high: 0.0)
        self.live = game.MAE_Live
        self.live.Bystander = Namespace(Candidates=lambda actors: Array(), CommentLine=lambda who, partners: '')
        self.refresh, game.MAE_Affection.Refresh = game.MAE_Affection.Refresh, lambda npc: None
        game.MAE_Affection.AftercareLine = lambda npc: ''
        game.forms[0x000826, PLUGIN] = game.MAE_Affection
        game.forms[0x000827, PLUGIN] = Namespace(Watch=nothing)
        game.forms[0x000814, PLUGIN] = Global(onlookers)
        game.real = 1000.0

    def wait(self, seconds):
        self.waited += seconds
        self.game.real += seconds
        if self.during_wait:
            happens, self.during_wait = self.during_wait, None
            happens()

    def stop(self, thread):
        self.stopped.append(thread)

    def change(self, scene_id='missionary'):
        self.scene_id = scene_id
        self.live.OnSceneChanged('ostim_thread_scenechanged', scene_id, 0.0, None)

    def climax(self, who):
        self.live.OnOrgasm(CLIMAX, self.scene_id, 0.0, who)

    def run(self, seconds):
        """The script's own polls for this long."""
        until = self.game.real + seconds
        while self.poll and self.game.real + self.poll <= until:
            self.game.real += self.poll
            self.poll = None
            self.live.OnUpdate()

    def end(self):
        """OStim's end event, as both scripts hear it."""
        self.running = False
        self.live.OnThreadEnd('ostim_thread_end', '', 0.0, None)
        self.game.MAE_Text.ClearStopAsked(0)

    def told(self):
        return [row for row in self.log if row.startswith(('EVENT|', 'KEPT|', 'TURN|'))]


def child_stop():
    print('1. the child stop and "Live scene lines"')
    for lines in (1, 0):
        for onlookers in (1, 0):
            for kind in ({'child': True}, {'child_race': True}):
                s = Scene(lines, onlookers)
                s.change()
                s.run(12)
                before = len(s.told())
                running_on = not s.stopped
                s.around = [Actor('Braith', **kind)]
                s.run(15)
                check(running_on and s.stopped == [0] and 'A child came near, so the scene ended.' in s.game.notes and len(s.told()) == before,
                      f'ended, with a note and no line: lines {lines}, onlookers noticed {onlookers}, {list(kind)[0]}')
    s = Scene(lines=0)
    s.change()
    s.around = [Actor('Braith', child=True, dead=True), Actor('Aela')]
    s.run(60)
    check(not s.stopped and s.poll, 'a dead child or an adult ends nothing, and the watch goes on')
    for distance, ended in ((300.0, [0]), (2000.0, [])):
        s = Scene(lines=0)
        s.change()
        s.in_cell = [s.game.player, Actor('Braith', child=True)]
        s.in_cell[1].distance = distance
        s.run(30)
        check(s.stopped == ended, f'a child known only to the list of the cell, {distance:.0f} units away: {"ends it" if ended else "too far"}')
    s = Scene(lines=0)
    s.change()
    s.cast.append(Actor('Braith', child_race=True))
    s.change('threesome')
    check(s.stopped == [0], 'a child added to a running scene ends it')

    print('   lines off: silent, but still a scene')
    s = Scene(lines=0)
    s.change()
    s.around = [Actor('Aela')]
    s.run(40)
    s.mjoll.excitement = s.game.player.excitement = 80.0
    s.run(400)
    s.speed = 3
    s.live.OnSpeedChanged('', '', 0.0, None)
    s.speed = 4
    s.live.OnSpeedChanged('', '', 0.0, None)
    s.climax(s.mjoll)
    s.change('cowgirl')
    s.end()
    check(s.told() == [], f'no line at all: {s.told()}')
    check(s.game.MAE_Together.Times(s.mjoll) == 1 and s.game.MAE_Aftercare.IsOpen(s.mjoll), 'counted as a time together, aftercare opens')
    s = Scene(lines=1)
    s.change()
    s.around = [Actor('Aela')]
    s.run(40)
    s.mjoll.excitement = 80.0
    s.run(20)
    s.climax(s.mjoll)
    s.end()
    told = '\n'.join(s.told())
    check(all(part in told for part in ('have started', 'Aela has walked in', 'is close to climax', 'Mjoll just climaxed', 'finished having sex')),
          'lines on: start, onlooker, excitement, climax and end are told as before')


def stop_wait():
    print('2. after a child ended the scene')
    s = Scene()
    s.change()
    s.run(8)
    s.mjoll.excitement = 100.0
    s.game.MAE_Text.MarkClimax(0)
    s.around = [Actor('Braith', child=True)]
    before = []

    def meanwhile():
        before.extend(s.told())
        s.climax(s.mjoll)
        s.change('cowgirl')
    s.during_wait = meanwhile
    s.run(6)
    check(s.waited > 0 and s.stopped == [0], 'the stop waited out the climax, then came')
    check(s.live.sceneThread == -1, 'a position change during the wait does not track the scene again')
    s.end()
    check(before == s.told(), f'no line after the child came: {s.told()[len(before):]}')
    check(s.game.MAE_Together.Times(s.mjoll) == 0, 'and it is not counted')
    s.running, s.around, s.mjoll.excitement = True, [], 0.0
    s.change()
    check(s.live.sceneThread == 0, 'the next scene is tracked')

    s = Scene()
    s.running = False
    s.game.MAE_Affection.StopThread(0)
    check(not s.game.MAE_Text.StopAsked(0), 'a stop for a scene that ended by itself leaves no mark for the next one')

    s = Scene(lines=0)
    s.game.MAE_Text.MarkStopAsked(0)  # saved while a stop waited, loaded at once
    s.running = False
    s.live.OnMenuClose('Loading Menu')
    s.running = True
    s.change()
    s.around = [Actor('Braith', child=True)]
    s.run(12)
    check(s.stopped == [0], 'a stop left over in a loaded save does not keep the next scene unwatched')


def scene_pace_registered():
    print('3. ScenePace on an older save')
    s = Scene()
    s.game.MAE_Positions.Flows = Namespace(Built=lambda: False)
    s.registered.clear()
    s.game.MAE_Positions.OnNpcAdded(s.mjoll)
    check('MantellaConversation_Advanced_Action_mantella_mae_scene_pace' in s.registered, 'heard from the next talk on, also with no built flows')


def undress_again():
    print('4. a second Undress')
    s = Scene()
    npc = s.game.MAE_Npc
    armor, boots = Namespace(IsPlayable=lambda: True), Namespace(IsPlayable=lambda: True)
    s.mjoll.worn = {1 << 2: armor, 1 << 7: boots}
    npc.Undress(s.mjoll)
    first = s.mjoll.worn == {}
    s.mjoll.worn = {1 << 2: armor}  # the game put the outfit back on
    npc.Undress(s.mjoll)
    check(first and s.mjoll.worn == {}, 'a piece the game put back on comes off again')
    check(s.game.storage.FormListCount(s.mjoll, npc.KEY_UNDRESSED) == 2, 'each piece is kept once for Redress')


OWN, OTHER = '2B002F99', '2A002F99'
FILE = 'MantellaLivingWorld/npc/002F99.json'


def shared_file():
    print('5. a file that belongs to another NPC with the same last 6 digits')
    for owner in (OTHER, OWN, ''):
        scene = Scene()
        game, mjoll, affection = scene.game, scene.mjoll, scene.game.MAE_Affection
        mjoll.GetActorBase = lambda: Namespace(GetFormID=lambda: int(OWN, 16))
        affection.WriteFact = lambda npc, path: game.json.SetStringValue(path, 'fact_affection', npc.GetDisplayName()) or True
        affection.Positions = Namespace(WriteFavourites=lambda npc, path: False)
        game.MAE_Together.WriteFact = lambda npc, path: False
        before = {'base_full': owner, 'scene': 0}
        steps = {'a refresh': lambda: affection.OnRefreshNpc(mjoll), 'the end of a scene': lambda: scene.refresh(mjoll),
                 'a scene marked': lambda: affection.UpdateScene(mjoll, 0)}
        for name, step in steps.items():
            game.json.files[FILE] = dict(before)
            step()
            written = game.json.files[FILE] != before
            check(written == (owner != OTHER), f'owner {owner or "unknown"}, {name}: {"written" if written else "left alone"}')
        check(game.storage.GetIntValue(mjoll, affection.KEY_SCENE_THREAD, -1) == 0, 'the scene is tracked on the actor either way')


def favourites_of_a_later_save():
    print('6. favourite positions from a later save')
    game = Scene().game
    positions = game.MAE_Positions
    fact = '|-1|2|Favourite positions with Kai: Missionary.'
    positions.FavouritesFact = lambda npc: str(int(game.day)) + fact
    for day, changed in ((400, True), (90, False), (100, False)):
        game.json.files[FILE] = {positions.FACT_FAVOURITES.lower(): f'{day}{fact}'}
        check(positions.WriteFavourites(None, FILE) == changed, f'day {day} in the file on day 100: {"rewritten" if changed else "kept"}')
        check(game.json.files[FILE] == {positions.FACT_FAVOURITES.lower(): f'{100 if changed else day}{fact}'}, f'...{game.json.files[FILE]}')


child_stop()
stop_wait()
scene_pace_registered()
undress_again()
shared_file()
favourites_of_a_later_save()
print(f'\n{len(fails)} failures')
sys.exit(1 if fails else 0)
