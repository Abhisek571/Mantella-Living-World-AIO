"""Offline checks that run the sleep script (MLWS_Beds.psc) on a made-up game (the OStim Expansion tests' script_sim.py).

A follower who shared the player's night and stays in bed keeps the whole night: the hourly look after it goes on counting
from the night's start, also when that look came before the player's waking was handled. An earlier start stays, and a
new sleep after getting up counts from its own start.

The bed's owner, the innkeeper and the bedmates are found by powerofthree's area search (over an outdoor cell border too)
or, when it misses them or is not installed, by the cell's own list; nobody dead, disabled or too far away.

usage: py -3 check_beds.py
Exit code 1 on any failure.
"""
import os
import sys

SURVIVAL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(SURVIVAL), 'OStim Expansion', 'test'))
import script_sim  # noqa: E402
from script_sim import Array, Namespace  # noqa: E402

HOUR = 1 / 24
AWAKE, ASLEEP = 0, 3
fails = []


def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok:
        fails.append(msg)


class Sleeper:
    def __init__(self, name): self.name, self.sleep_state = name, ASLEEP
    def GetDisplayName(self): return self.name
    def GetSleepState(self): return self.sleep_state
    def GetFurnitureReference(self): return None
    def GetCurrentLocation(self): return None
    def IsInInterior(self): return True


def new_game():
    party = Array()
    game = script_sim.load(
        os.path.join(SURVIVAL, 'Source', 'Scripts'), ['MLWS_Beds'], MLWS_Native=Namespace(PartyNear=lambda radius: party),
        MLWS_Util=Namespace(SettingInt=lambda key, missing: missing))
    game.player, game.lydia = Sleeper('Hadvar'), Sleeper('Lydia')
    party.append(game.lydia)
    beds = game.beds = game.MLWS_Beds
    beds.PlayerRef = game.player
    # what else a night leaves behind (drinks, bedmates, the bed's owner, an attack) is not looked at here
    beds.SleepInBedLoaded, beds.DrinksBefore, beds.CutKind = (lambda: False), (lambda who, at: 0), (lambda interrupted, now: 0)
    beds.NoteWatch = beds.NoteDrinks = beds.NoteOwner = lambda *night: None
    return game


def look(game, hours_later):
    """The hourly look at the party; the hours of sleep it leaves on the follower."""
    game.day += hours_later * HOUR
    game.beds.CheckPartyRest(game.day)
    return slept(game)


def slept(game): return game.storage.GetIntValue(game.lydia, 'MLWS_BedHours')


def night(game, hours=8, look_first=False):
    game.beds.SleepStart(game.day, game.day + hours * HOUR)
    game.day += hours * HOUR
    if look_first:
        game.beds.CheckPartyRest(game.day)
    game.beds.SleepStop(False)


def shared_night():
    game = new_game()
    night(game)
    check(slept(game) == 8, f'on waking the follower slept 8 hours: {slept(game)}')
    hours = look(game, 1)
    check(hours == 9, f'still in bed an hour later, 9 hours: {hours}')

    game = new_game()
    night(game, look_first=True)
    hours = look(game, 1)
    check(hours == 9, f'the hourly look came before the waking, 9 hours: {hours}')


def other_sleep():
    game = new_game()
    look(game, 0)  # in bed since an hour before the player
    night(game)
    hours = look(game, 1)
    check(hours == 10, f'in bed before the player, their own start stays: {hours}')

    game = new_game()
    night(game)
    game.lydia.sleep_state = AWAKE
    check(look(game, 1) == 8, 'up after the night: 8 hours stay')
    game.lydia.sleep_state = ASLEEP
    hours = look(game, 10)
    check(hours == 1, f'a new sleep counts from its own start: {hours}')


class Person(Sleeper):
    """Someone near the bed, who is their own base record."""
    def __init__(self, name, distance=100.0, dead=False, disabled=False, innkeeper=False, rank=0):
        super().__init__(name)
        self.distance, self.dead, self.disabled, self.innkeeper, self.rank, self.bed = distance, dead, disabled, innkeeper, rank, None

    def GetActorBase(self): return self
    def GetDistance(self, other): return self.distance
    def IsDead(self): return self.dead
    def IsDisabled(self): return self.disabled
    def GetFactionRank(self, faction): return 0 if self.innkeeper else -2
    def GetRelationshipRank(self, other): return self.rank
    def GetFurnitureReference(self): return self.bed


def room(in_area=(), in_cell=(), po3=True):
    """The player's bed with these people found by the area search and by the cell's own list."""
    fakes = {'PO3_SKSEFunctions': Namespace(FindAllReferencesOfFormType=lambda center, kind, radius: Array(in_area if kind == 62 else ()))} if po3 else {}
    game = script_sim.load(os.path.join(SURVIVAL, 'Source', 'Scripts'), ['MLWS_Beds', 'MLWS_Util'],
                           SKSE=Namespace(GetPluginVersion=lambda plugin: 1 if po3 else -1), **fakes)
    game.player = Person('Hadvar')
    # a cell lists its references by the type of their base: 43, an NPC record
    game.player.GetParentCell = lambda: Namespace(GetNumRefs=lambda kind: len(in_cell) if kind == 43 else 0, GetNthRef=lambda i, kind: in_cell[i])
    game.forms[0x05091B, 'Skyrim.esm'] = 'JobInnkeeperFaction'
    game.MLWS_Util.IsParty = lambda who: False
    game.MLWS_Util.SettingInt = game.MLWS_Util.SettingFloat = lambda key, missing: missing
    game.remembered = []
    beds = game.beds = game.MLWS_Beds
    beds.PlayerRef = game.player
    beds.Remember = lambda who, key, now, text: game.remembered.append(who.name)
    return game


def people_around():
    for name, where in (('the area search alone, across a cell border', lambda who: dict(in_area=[who])),
                        ('only in the cell (moved there by MoveTo)', lambda who: dict(in_cell=[who])),
                        ('in both', lambda who: dict(in_area=[who], in_cell=[who])),
                        ("without powerofthree's extender", lambda who: dict(in_cell=[who], po3=False))):
        host = Person('Hulda', innkeeper=True, rank=4)
        game = room(**where(host))
        check(game.beds.NearByBase(host, game.player) is host, f'{name}: the owner of the bed is found')
        game.beds.NoteGuest(game.day, 8, 'Hadvar')
        check(game.remembered == ['Hulda'], f'{name}: the innkeeper hears of the night {game.remembered}')
        bed = host.bed = Namespace(GetParentCell=game.player.GetParentCell)
        game.beds.NoteBedmates(bed, True)
        mates = [mate.name for mate in game.storage._list('listForm', game.beds.self, game.beds.KEY_MATES)]
        check(mates == ['Hulda'] and game.storage.GetIntValue(host, game.beds.KEY_MATE_SAME) == 1, f'{name}: asleep in the same bed {mates}')
    for name, who in (('dead', Person('Hulda', dead=True, innkeeper=True)), ('disabled', Person('Hulda', disabled=True, innkeeper=True)),
                      ('too far away', Person('Hulda', distance=99999.0, innkeeper=True))):
        game = room(in_area=[] if name == 'too far away' else [who], in_cell=[who])
        game.beds.NoteGuest(game.day, 8, 'Hadvar')
        check(game.beds.NearByBase(who, game.player) is None and not game.remembered, f'{name}: not found')


shared_night()
other_sleep()
people_around()
print(f'\n{len(fails)} failure(s)')
sys.exit(1 if fails else 0)
