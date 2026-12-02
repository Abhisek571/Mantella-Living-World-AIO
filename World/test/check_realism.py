"""Offline checks for World's realism additions, no game needed. Each part reads the Papyrus source and runs a small port
of the logic on cases:
  - who travels with you now (MLWW_Meetings: the party kept at each meeting, the change told on a later day);
  - bribes and crime reports remembered (MLWW_Crime keeps them on the guard and the witness, MLWW_Personal tells them);
  - local face (town days and city houses), what the NPC is doing (furniture, own place, night trespass);
  - banter on arriving in a city or a party member's home town (daily cap);
  - gifts and talk-trade goods in use, a gift that suits the trade (job faction table);
  - exact undress state (Advanced Nudity Detection, stub and switch), powers seen in town, loans and debts.
usage: py -3 test/check_realism.py
"""
from pathlib import Path
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checklib  # noqa: E402
from checklib import check  # noqa: E402
SCRIPTS = os.path.join(ROOT, 'Source', 'Scripts')


def source(name):
    return Path(os.path.join(SCRIPTS, name)).read_text(encoding='utf-8')


def func(src, name):
    """The text of one Papyrus function (or event), "" when missing."""
    m = re.search(r'(?m)^(?:[\w\[\]]+ )?(?:Function|Event) ' + name + r'\(.*?^End(?:Function|Event)', src, re.S)
    return m.group(0) if m else ''


# ---------------------------------------------------------------------------------------------------------------------
# Who travels with you now (MLWW_Meetings)
# ---------------------------------------------------------------------------------------------------------------------
MEETINGS = source('MLWW_Meetings.psc')
changes = func(MEETINGS, 'Changes')
check('party kept on the first meeting, the same day and a later day', changes.count('StoreParty(akNpc, party)') == 3)
check('party change read before the new party is stored',
      changes.find('PartyChange(akNpc, party, player)') < changes.rfind('StoreParty(akNpc, party)'))
check('a party member is not told about their own party', '!akNpc.IsPlayerTeammate() && StorageUtil.GetIntValue(akNpc, KEY_PARTY_KEPT) == 1' in changes)
check('the party change uses one of the three item slots', 'If n < MAX_ITEMS && partyChange != ""' in changes)
check('the NPC is never in their own kept party', 'akParty[i] != akNpc' in func(MEETINGS, 'StoreParty'))


def names(found):
    """Port of MLWW_Meetings.Names (two names kept, the rest counted)."""
    if len(found) == 1:
        return found[0]
    if len(found) == 2:
        return f'{found[0]} and {found[1]}'
    others = len(found) - 2
    return f'{found[0]}, {found[1]} and ' + ('1 other' if others == 1 else f'{others} others')


def party_change(old, now, dead, player='Vex'):
    """Port of MLWW_Meetings.PartyChange: old is the kept list, now the party here, dead those who died."""
    gone = [n for n in reversed(old) if n not in dead and n not in now]
    died = [n for n in reversed(old) if n in dead]
    joined = [n for n in now if n not in old]
    parts = []
    if gone:
        parts.append(f'{names(gone)}, with {player} last time, {"is" if len(gone) == 1 else "are"} not with them now')
    if died:
        parts.append(f'{names(died)}, with {player} last time, {"has" if len(died) == 1 else "have"} died since')
    if joined:
        parts.append(f'{names(joined)} {"is" if len(joined) == 1 else "are"} with {player} now')
    return ', and '.join(parts)


for name, old, now, dead, want in [
    ('same party: nothing', ['Lydia'], ['Lydia'], set(), ''),
    ('no party either time: nothing', [], [], set(), ''),
    ('one gone', ['Lydia'], [], set(), 'Lydia, with Vex last time, is not with them now'),
    ('one died', ['Lydia'], [], {'Lydia'}, 'Lydia, with Vex last time, has died since'),
    ('one new', [], ['Serana'], set(), 'Serana is with Vex now'),
    ('swap', ['Lydia'], ['Serana'], set(), 'Lydia, with Vex last time, is not with them now, and Serana is with Vex now'),
    ('three new', [], ['A', 'B', 'C'], set(), 'A, B and 1 other are with Vex now'),
    ('four gone', ['A', 'B', 'C', 'D'], [], set(), 'D, C and 2 others, with Vex last time, are not with them now'),
]:
    got = party_change(old, now, dead)
    check(f'party change: {name}', got == want, f'{got!r} != {want!r}')
check('the party texts in the port match the script',
      all(t in MEETINGS for t in ('" not with them now"', '" died since"', '" with " + asPlayer + " now"', '" and 1 other"', '" others"')))


# ---------------------------------------------------------------------------------------------------------------------
# Bribes and crime reports remembered (MLWW_Crime -> MLWW_Personal)
# ---------------------------------------------------------------------------------------------------------------------
CRIME = source('MLWW_Crime.psc')
PERSONAL = source('MLWW_Personal.psc')
settle = func(CRIME, 'Settle')
check('a bribe is remembered only after the bounty is cleared', 'Clear(crime)\n\t\tRememberDeal(akSpeaker, "bribe", cost)' in settle)
check('a persuaded guard is remembered after the clear',
      'ClearTakingGoods(crime, nonViolent, violent)\n\t\tRememberDeal(akSpeaker, "persuade", nonViolent)' in settle)
check('the Thane waiver is no deal', settle.count('RememberDeal(') == 2)
check("the bribe price is the same for every bribe", 'int cost = BribeCost(nonViolent)' in settle and 'BribeCostFrom' not in CRIME)
report = func(CRIME, 'Report')
check('the witness is stamped only once the bounty is added',
      report.find('crime.ModCrimeGold(') < report.find('KEY_REPORTED_DAY') and 'StorageUtil.SetFloatValue(witness, KEY_REPORTED_DAY' in report)
for key in ('MLWW_DealDay', 'MLWW_DealKind', 'MLWW_DealGold', 'MLWW_Bribes', 'MLWW_ReportedDay', 'MLWW_ReportedCrime'):
    check(f'{key} written by Crime and read by Personal', f'"{key}"' in CRIME and f'"{key}"' in PERSONAL)
line_fn = func(PERSONAL, 'Line')
check('deal and report items are in the line', 'Deal(akNpc, now, name, player)' in line_fn and '" reported " + player + " to the guards for "' in line_fn)
check('deal and report kept 30 days', 'afNow - day > MEMORY_DAYS' in func(PERSONAL, 'Deal') and 'now - reported <= MEMORY_DAYS' in line_fn)


def bribe_cost(bounty, speech):
    """Port of MLWW_Crime.BribeCost."""
    import math
    speech = max(0.0, min(100.0, speech))
    return math.ceil(bounty * 1.5 - speech / 100.0 * bounty * 0.5)


for bounty, speech, want in [(80, 0, 120), (80, 50, 100), (80, 100, 80), (80, -5, 120), (80, 150, 80), (1, 50, 2)]:
    check(f'bribe for {bounty} at Speech {speech} is {want}', bribe_cost(bounty, speech) == want, bribe_cost(bounty, speech))
check('earlier bribes forgotten after a quiet month', '> DEAL_DAYS' in func(CRIME, 'RecentBribes'))

# ---------------------------------------------------------------------------------------------------------------------
# Local face: days spent in this town (MLWW_Meetings)
# ---------------------------------------------------------------------------------------------------------------------
check('town days counted on location change', 'CountTownDay(MLWW_Util.TownOf(akNewLoc))' in func(MEETINGS, 'LocationChanged'))
count_fn = func(MEETINGS, 'CountTownDay')
check('a town day counts once per game day', 'StorageUtil.GetIntValue(akTown, KEY_TOWN_DAY, -1) == today' in count_fn and 'Return' in count_fn)
local_fn = func(MEETINGS, 'LocalLine')
check('local line only for a townsperson in their own town, never the party',
      'akNpc.IsPlayerTeammate()' in local_fn and 'MLWW_Util.TownOf(akNpc.GetEditorLocation()) != town' in local_fn)
check('local line told once per change', 'StorageUtil.GetIntValue(akNpc, KEY_LOCAL_TOLD) == level + 1' in local_fn
      and local_fn.find('KEY_LOCAL_TOLD) == level + 1') < local_fn.find('SetIntValue(akNpc, KEY_LOCAL_TOLD, level + 1)'))
check('the met-before flag is read before Changes stores the day',
      func(MEETINGS, 'OnNpcAdded').find('bool metBefore = StorageUtil.HasFloatValue(npc, KEY_DAY)') < func(MEETINGS, 'OnNpcAdded').find('Changes(npc)'))
houses = func(MEETINGS, 'OwnsCityHouse')
check('city houses read from the HousePurchase quest, one per hold city',
      'Quest.GetQuest("HousePurchase") as HousePurchaseScript' in houses
      and all(v in houses for v in ('WhiterunHouseVar', 'SolitudeHouseVar', 'WindhelmHouseVar', 'RiftenHouseVar', 'MarkarthHouseVar')))
# MLWW_State.Setup orders the holds Whiterun, Haafingar, Eastmarch, Rift, Reach: the house array must follow it.
STATE = source('MLWW_State.psc')
order = re.findall(r'SetHold\((\d), "(\w+)"', STATE)
house_order = re.findall(r'owned\[(\d)\] = houses\.(\w+)HouseVar', houses)
city_of_hold = {'Whiterun': 'Whiterun', 'Haafingar': 'Solitude', 'Eastmarch': 'Windhelm', 'Rift': 'Riften', 'Reach': 'Markarth'}
check('house slots follow the hold order of MLWW_State.Setup',
      all(dict(order).get(i) and city_of_hold.get(dict(order)[i]) == city for i, city in house_order) and len(house_order) == 5, house_order)


def local_level(days, owns):
    """Port of MLWW_Meetings.LocalLevel."""
    return 3 if owns else 2 if days >= 14 else 1 if days >= 3 else 0


def local_told(level, told, met_before):
    """Port of LocalLine's gate: the text index told, or None."""
    if told == level + 1 or (level == 0 and met_before):
        return None
    return level


for name, days, owns, told, met, want in [
    ('first visit, never met: new face', 0, False, 0, False, 0),
    ('new face told already: nothing', 1, False, 1, False, None),
    ('met before this version: no new face', 0, False, 0, True, None),
    ('third day: seen around', 3, False, 1, True, 1),
    ('two weeks: familiar face', 14, False, 2, True, 2),
    ('a house beats the days', 1, True, 3, True, 3),
    ('house told already: nothing', 40, True, 4, True, None),
]:
    got = local_told(local_level(days, owns), told, met)
    check(f'local face: {name}', got == want, got)

# ---------------------------------------------------------------------------------------------------------------------
# More reasons for party banter (MLWW_Banter: city arrival, home town)
# ---------------------------------------------------------------------------------------------------------------------
BANTER = source('MLWW_Banter.psc')
loc_fn = func(BANTER, 'LocationChanged')
arrive_fn = func(BANTER, 'OnArrival')
check('arrival only when the town changes', 'town != MLWW_Util.TownOf(akOldLoc) && Arrival(town)' in arrive_fn)
check('location banter waits out the loading screen before checking calm (menu mode)',
      loc_fn.find('Utility.Wait(') < loc_fn.find('OnArrival(') and 'Utility.Wait(' in loc_fn)
check('a banter planned on arrival starts after the Hub quiet after loading screens',
      'pendingAt += AFTER_LOAD_DELAY' in loc_fn and 'AFTER_LOAD_DELAY = 8.0' in BANTER and 'bool planned = pendingA != None' in loc_fn)
arrival = func(BANTER, 'Arrival')
check('arrivals obey the banter switch, calm and the daily cap, with no chance roll',
      all(t in arrival for t in ('MLWW_BanterOn.GetValueInt() != 1', '!Calm()', '!ArrivalAllowed()')) and 'Roll()' not in arrival)
check('home town banter comes first, a big city second',
      arrival.find('HomeComer(akTown)') < arrival.find('akTown.HasKeyword(city)') and '0x013168' in arrival)
check('every planned arrival is counted and dated', arrival.count('Arrived(') == 2 and arrival.count('Plan(') == 2)
check('home comers are party members here whose editor location is in this town',
      'MLWW_Util.TownOf(a.GetEditorLocation()) == akTown' in func(BANTER, 'HomeComer') and 'Due(a)' in func(BANTER, 'HomeComer'))
fire_fn = func(BANTER, 'Fire')
drop_fn = func(BANTER, 'DropReason')
check('a dropped banter says which check failed', 'DropReason(a, b)' in fire_fn and all(t in drop_fn for t in
      ('!Calm()', '!Near(akA) || !Near(akB)', 'IsInCombat()', 'GetCurrentScene()')) and 'Return ""' in drop_fn.split('EndIf')[-1])
check('banter still goes through the pacing claim when it fires', 'MLW_Pace.TrySpeak("banter", 1, a, COOLDOWN)' in fire_fn)
check('banter gives the claim back when Mantella is busy after all',
      fire_fn.find('MLW_Pace.Release("banter")') > fire_fn.find('c.IsRunning()') > fire_fn.find('MLW_Pace.TrySpeak('))
INITIATIVE = source('MLWW_Initiative.psc')
check('a walk-up asks the pacing as an owed talk for that NPC', 'MLW_Pace.TrySpeak("initiative", 2, best, COOLDOWN)' in func(INITIATIVE, 'Scan'))
approach_fn = func(INITIATIVE, 'Approach')
check('a walk-up that cannot start gives the claim back',
      approach_fn.find('MLW_Pace.Release("initiative")') > approach_fn.find('Else') > approach_fn.find('c.StartConversation(actors)'))


def arrivals_allowed(day_kept, count, today, cap=2):
    """Port of MLWW_Banter.ArrivalAllowed."""
    return day_kept != today or count < cap


for name, day_kept, count, want in [('new day', 4, 9, True), ('none yet today', 5, 0, True), ('one today', 5, 1, True), ('cap reached', 5, 2, False)]:
    check(f'arrival cap: {name}', arrivals_allowed(day_kept, count, 5) == want)

# ---------------------------------------------------------------------------------------------------------------------
# Gifts and purchases in use, gift fits who they are (MLWW_Util, MLWW_Personal, MLWW_Trade)
# ---------------------------------------------------------------------------------------------------------------------
UTIL = source('MLWW_Util.psc')
TRADE = source('MLWW_Trade.psc')
check('nothing calls Actor.GetFactions (it can crash the game)', not any('.GetFactions(' in path.read_text(encoding='utf-8', errors='replace')
                                                                           for path in Path(SCRIPTS).glob('*.psc')))
record = func(PERSONAL, 'RecordGift')
check('a gift is resolved to its form by its exact name (gold never)', 'If asItem != "Gold"\n\t\titem = MLWW_Util.FindNamed(' in record)
check('a gift that suits the trade scores double, the gold scoring is unchanged',
      'MLWW_Facts.Score(akSender, "gifts", 2.0)' in record and 'PapyrusUtil.ClampFloat(count / 100.0, 0.5, 5.0)' in record)
check('only weapons and armour (jewellery included) are kept for use checks', 'Return akItem as Weapon || akItem as Armor' in UTIL
      and '!Wearable(akItem)' in func(UTIL, 'KeepItem'))
keep = func(UTIL, 'KeepItem')
check('kept items stay at 10 with their told state beside them', '> 10' in keep and keep.count('IntList') >= 3)
check('things the player got by talk are kept on that NPC', 'MLWW_Util.KeepItem(akNpc, "MLWW_GotForms", item)' in func(TRADE, 'GiveItem'))
check('the got key matches Personal', 'KEY_GOT_FORMS = "MLWW_GotForms"' in PERSONAL)
line_fn = func(PERSONAL, 'Line')
slots = int(re.search(r'new string\[(\d+)\]', line_fn).group(1))
check(f'the line array has room for every item ({slots})', slots >= line_fn.count('n += 1'))
check('gift use read at join', 'GiftInUse(akNpc, name, player)' in line_fn and 'GotInUse(akNpc, name, player)' in line_fn)
check('the gift menu result says a gift suits the trade', '", a gift that suits " + who + "\'s trade"' in func(TRADE, 'TakeGift'))
check('the gift menu checks each item it was given', 'MLWW_Util.SuitsTrade(giftNpc, MLWW_Util.FindNamed(giftNpc, asItem))' in func(TRADE, 'OnGiftItem'))


def gift_use(worn, has, told):
    """Port of MLWW_Personal.GiftInUse for one item: (text kind or None, new told state)."""
    use = 1 if worn else 2 if has else 3
    if use == told:
        return None, told
    return {1: 'wearing', 3: 'gone'}.get(use), use


for name, worn, has, told, want in [
    ('just given, in the pack: silent', False, True, 0, (None, 2)),
    ('put on: told', True, True, 2, ('wearing', 1)),
    ('still worn: nothing', True, True, 1, (None, 1)),
    ('taken off, kept: silent', False, True, 1, (None, 2)),
    ('sold or dropped: told', False, False, 2, ('gone', 3)),
    ('still gone: nothing', False, False, 3, (None, 3)),
]:
    check(f'gift use: {name}', gift_use(worn, has, told) == want, gift_use(worn, has, told))

# The job table: each job row has four slots, and every form id is one confirmed in Skyrim.esm.
suits = func(UTIL, 'SuitsTrade')
JOB_IDS = {0x05091D, 0x05091C, 0x05091B, 0x05091E, 0x050921, 0x0806A9, 0x0806A8}
KEYWORD_IDS = {0x0914EC, 0x08F958, 0x08F959, 0x0914EE, 0x08CDEB, 0x08CDEC, 0x08CDED, 0x08CDEA, 0x0A0E56, 0x0937A3, 0x0937A5,
               0x0937A4, 0x0A0E57, 0x0914ED, 0x08F95A, 0x08F95B, 0x0914EA}
jobs = {int(i): int(v, 16) for i, v in re.findall(r'jobs\[(\d+)\] = 0x([0-9A-F]+)', suits)}
goods = {int(i): int(v, 16) for i, v in re.findall(r'goods\[(\d+)\] = 0x([0-9A-F]+)', suits)}
n_jobs = int(re.search(r'new int\[(\d+)\]', suits).group(1))
check('every job slot filled with a known job faction', sorted(jobs) == list(range(n_jobs)) and set(jobs.values()) <= JOB_IDS, jobs)
check('four goods slots per job, all known keywords', f'new int[{n_jobs * 4}]' in suits and max(goods) < n_jobs * 4
      and set(goods.values()) <= KEYWORD_IDS and all(any(j * 4 <= g < j * 4 + 4 for g in goods) for j in jobs))

# ---------------------------------------------------------------------------------------------------------------------
# What the NPC is doing (MLWW_Meetings)
# ---------------------------------------------------------------------------------------------------------------------
MEETINGS = source('MLWW_Meetings.psc')
added = func(MEETINGS, 'OnNpcAdded')
check('what they are doing is sent before the scan and recognition gates',
      added.find('MLWW_Util.Send("doing", Doing(npc))') < added.find('!World.Ready()') < added.find('recognition.Unrecognised(verdict)'))
doing = func(MEETINGS, 'Doing')
check('nothing in a talk without the player (banter)', 'talk.IsRunning() && !talk.IsPlayerInConversation()' in doing)
check('trespass only in their own home, never shop or inn', 'If place == 0 && TellNightVisit(akNpc)' in doing
      and '!Trespass(akNpc)' in func(MEETINGS, 'TellNightVisit'))
own = func(MEETINGS, 'OwnPlace')
check('own place: an interior the NPC owns with the player in it',
      all(t in own for t in ('here.IsInterior()', 'here != PlayerRef.GetParentCell()', 'OwnsCell(akNpc, here)', '0x01CB86', '0x01CB87')))
check('ownership by base or by an owning faction they belong to',
      'akCell.GetActorOwner() == akNpc.GetActorBase() || (owners && akNpc.IsInFaction(owners))' in func(MEETINGS, 'OwnsCell'))
tres = func(MEETINGS, 'Trespass')
check('trespass only at night, never for the household, party, close or allies',
      all(t in tres for t in ('hour >= 6.0 && hour < 22.0', 'IsPlayerTeammate()', 'GetRelationshipRank(PlayerRef) >= 3', '"MRB_Close"', 'pairs.Household(akNpc)', 'PlayerRef.IsInFaction(owners)')))
check('activity: asleep, or the furniture in use', 'GetSleepState() == 3' in func(MEETINGS, 'Activity') and 'GetFurnitureReference()' in func(MEETINGS, 'Activity'))


def trespass(hour, player_owner=False, teammate=False, rank=0, close=False, household=False):
    """Port of MLWW_Meetings.Trespass."""
    if 6.0 <= hour < 22.0:
        return False
    if player_owner or teammate or rank >= 3 or close:
        return False
    return not household


for name, kwargs, want in [
    ('2 am stranger', dict(hour=2.0), True), ('noon stranger', dict(hour=12.0), False), ('22:00 is night', dict(hour=22.0), True),
    ('6:00 is day', dict(hour=6.0), False), ('spouse', dict(hour=2.0, household=True), False), ('follower', dict(hour=2.0, teammate=True), False),
    ('ally', dict(hour=2.0, rank=3), False), ('friend still trespasses', dict(hour=2.0, rank=1), True), ('lover', dict(hour=2.0, close=True), False),
    ('player in the owning faction', dict(hour=2.0, player_owner=True), False),
]:
    check(f'trespass: {name}', trespass(**kwargs) == want)

check('a blacksmith takes ingots, an apothecary ingredients', goods[0] == 0x0914EC and jobs[0] == 0x05091D and goods[4] == 0x08CDEB)

# ---------------------------------------------------------------------------------------------------------------------
# Exact undress state (MLWW_Recognition, Advanced Nudity Detection when loaded)
# ---------------------------------------------------------------------------------------------------------------------
RECOG = source('MLWW_Recognition.psc')
level_fn = func(RECOG, 'UndressLevel')
check('Advanced Nudity Detection is called only when its plugin is loaded',
      level_fn.find('Game.GetModByName(plugin) == 255 && Game.GetLightModByName(plugin) == 65535') < level_fn.find('AND_ModEventListener.'))
STUB = Path(os.path.join(ROOT, 'build', 'stubs', 'AND_ModEventListener.psc')).read_text(encoding='utf-8')
for name in set(re.findall(r'AND_ModEventListener\.(\w+)\(', RECOG)):
    check(f'stub declares AND_ModEventListener.{name}', f'Function {name}(Form ActorForm) Global Native' in STUB)
undress_fn = func(RECOG, 'UndressLine')
check('the undress line has a switch (missing = on)', 'JsonUtil.GetIntValue(SETTINGS_FILE, "undress_line", 1) == 0' in undress_fn)
check('nothing undressed is told while sneaking unseen', '!(PlayerRef.IsSneaking() && Unrecognised(line))' in func(RECOG, 'OnNpcAdded'))


def undress(level, told):
    """Port of MLWW_Recognition.UndressLine: (text index or None, new told)."""
    if told == level + 1 or (told == 0 and level == 0):
        return None, level + 1
    return level, level + 1


for name, level, told, want in [
    ('first meeting dressed: silent', 0, 0, (None, 1)), ('first meeting naked: told', 4, 0, (4, 5)),
    ('still naked: silent', 4, 5, (None, 5)), ('dressed again: told', 0, 5, (0, 1)), ('topless after dressed: told', 2, 1, (2, 3)),
]:
    check(f'undress: {name}', undress(level, told) == want)
check('five undress texts', len(re.findall(r'texts\[\d\] = "', undress_fn)) == 5)

# ---------------------------------------------------------------------------------------------------------------------
# Seen you shout, raise the dead or change form in town (MLWW_Personal, hooks in MLWW_PlayerAlias / MLWW_Job)
# ---------------------------------------------------------------------------------------------------------------------
PERSONAL = source('MLWW_Personal.psc')
ALIAS = source('MLWW_PlayerAlias.psc')
JOB = source('MLWW_Job.psc')
check('the player alias passes spells and race switches on', 'job.PlayerCast(akSpell)' in ALIAS and 'job.PlayerRaceChanged()' in ALIAS)
check('the job base has empty hooks for them', 'Function PlayerCast(Form akSpell)' in JOB and 'Function PlayerRaceChanged()' in JOB)
check('shouts are heard through the Voice Fire action, only the player counts',
      'RegisterForActorAction(ACTION_VOICE_FIRE)' in func(PERSONAL, 'Register') and 'ACTION_VOICE_FIRE = 4' in PERSONAL
      and 'akActor != PlayerRef || aiActionType != ACTION_VOICE_FIRE' in func(PERSONAL, 'OnActorAction'))
check('raising the dead is a Reanimate effect', 'GetEffectArchetypeAsString(effect) == "Reanimate"' in func(PERSONAL, 'RaisesDead'))
check('beast form is the shared helper (Initiative uses it too)', 'MLWW_Util.InBeastForm(PlayerRef)' in func(PERSONAL, 'PlayerRaceChanged')
      and 'MLWW_Util.InBeastForm(PlayerRef)' in source('MLWW_Initiative.psc'))
saw = func(PERSONAL, 'SawPower')
check('only in a town, witnesses not of the party, capped', 'If !MLWW_Util.TownOf(PlayerRef.GetCurrentLocation())' in saw
      and '!InParty(a)' in saw and 'seen < MAX_WITNESSES' in saw)
line_fn = func(PERSONAL, 'Line')
check('a seen power fades after POWER_DAYS', 'now - sawPower <= POWER_DAYS' in line_fn and re.search(r'POWER_DAYS = 1\.5 ', PERSONAL))
slots = int(re.search(r'new string\[(\d+)\]', line_fn).group(1))
check(f'the line array still has room for every item ({slots})', slots >= line_fn.count('n += 1'))

# ---------------------------------------------------------------------------------------------------------------------
# Loans and debts (MLWW_Loans, MLWW_Trade, MLWW_Facts, MLWW_Initiative)
# ---------------------------------------------------------------------------------------------------------------------
import json  # noqa: E402
LOANS = source('MLWW_Loans.psc')
TRADE = source('MLWW_Trade.psc')
action = json.loads(Path(os.path.join(ROOT, 'SKSE', 'Plugins', 'MantellaSoftware', 'data', 'actions', 'mantella_mlww_trade.json')).read_text(encoding='utf-8'))
loan_param = action['parameters'].get('loan_days', {})
check('Trade action takes loan_days 1-90, optional', loan_param.get('minimum') == 1 and loan_param.get('maximum') == 90 and 'loan_days' not in action['required'])
check('the handler reads loan_days bounded by the same maximum', 'Amount(aiArguments, "loan_days", LOAN_DAYS_MAX)' in TRADE and 'LOAN_DAYS_MAX = 90 ' in TRADE)
give = func(TRADE, 'GiveGold')
check('borrowing asks the player Yes/No before any gold moves', give.find('"Loan from " + who') < give.find('akNpc.RemoveItem(Gold()'))
check('a loan is not held to the stranger rule, a debt the NPC owes may be paid back', 'If aiLoanDays <= 0 && !Free(akNpc)' in give and 'credit + theyOwe' in give)
check('a loan is recorded only after the gold arrived', give.find('PlayerRef.GetItemCount(Gold()) - had < aiAmount') < give.find('MLWW_Loans.Lend(akNpc, aiAmount, aiLoanDays, rate)') > 0)
check('a lender takes the gold from the strongbox only after the player said yes', 0 < give.find('"Loan from " + who') < give.find('akNpc.AddItem(Gold(), fetched'))
check('only MLWW_LoanMod calls the loan mod', all('SOC_Loans.' not in source(n) for n in ('MLWW_Loans.psc', 'MLWW_Trade.psc', 'MLWW_Facts.psc')))
ask = func(TRADE, 'AskGold')
check('lending to the NPC is recorded after the payment, and buys nothing', ask.find('PayGold(akNpc, amount)') < ask.find('MLWW_Loans.Lend(akNpc, -amount, aiLoanDays)')
      and 'UseCredit(akNpc, amount)  ; a loan is no payment for goods' in ask)
check('gold the other way pays a loan off first', 'MLWW_Loans.Repay(akNpc, amount)' in ask and 'MLWW_Loans.Repay(akNpc, -aiAmount)' in give)
check('the loan is a fact for named NPCs', 'Put(path, "fact_loan", DayOf(akNpc, "MLWW_LoanDayInt"), 2, MLWW_Loans.Text(akNpc, player))' in source('MLWW_Facts.psc'))
check('generic NPCs hear the loan in the personal line', 'MLWW_Loans.Text(akNpc, player)' in func(PERSONAL, 'Line') and '!base.IsUnique()' in func(PERSONAL, 'Line'))
check('overdue lenders are checked from the initiative scan', 'MLWW_Loans.CheckDebts(self)' in func(source('MLWW_Initiative.psc'), 'Scan'))
debts = func(LOANS, 'CheckDebts')
check('an overdue lender asks once a game day, at most MAX_ASKS times', '"MLWW_LoanCheckDay", -1) == today' in debts and 'asks < MAX_ASKS()' in debts
      and 'Owed(lender) > 0 && Overdue(lender)' in debts)
banned = re.compile(r'\b(owes?|should|must|soon|recently|ago|today|grateful|angry|trusts?)\b', re.I)
texts = re.findall(r'"([^"]*)"', func(LOANS, 'Text'))
check('the loan fact text holds no relative date or feeling', not [t for t in texts if banned.search(t)], texts)


def lend(owed, add):
    """Port of MLWW_Loans.Lend's sum (the player's debt, below 0 the NPC's)."""
    return owed + add


def repay(owed, to_npc):
    """Port of MLWW_Loans.Repay: (new owed, clause kind)."""
    if owed == 0 or (owed > 0) != (to_npc > 0):
        return owed, None
    paid = owed if abs(to_npc) > abs(owed) else to_npc
    left = abs(owed - paid)
    return owed - paid, 'full' if left == 0 else f'part {abs(paid)} left {left}'


for name, owed, to_npc, want in [
    ('no debt: nothing', 0, 50, (0, None)), ('player pays part of their debt', 200, 50, (150, 'part 50 left 150')),
    ('player pays it all', 200, 200, (0, 'full')), ('player overpays: the rest is a plain hand-over', 200, 300, (0, 'full')),
    ('NPC pays back what they borrowed', -100, -100, (0, 'full')), ('NPC gives gold while the player owes: no repayment', 200, -50, (200, None)),
]:
    check(f'loan repay: {name}', repay(owed, to_npc) == want, repay(owed, to_npc))
check('loan lend adds up the same way round', lend(100, 50) == 150 and lend(-100, -50) == -150)

# ---------------------------------------------------------------------------------------------------------------------
# Player switches in world_settings.json (missing key = on): loan_collect, onlooker_remarks
# ---------------------------------------------------------------------------------------------------------------------
UTIL = source('MLWW_Util.psc')
setting_fn = func(UTIL, 'SettingOn')
check('SettingOn reads world_settings.json, a missing key is on',
      'JsonUtil.GetIntValue("MantellaLivingWorld/world_settings.json", asKey, 1) != 0' in setting_fn)
check('no bribe_markup switch is read any more', 'bribe_markup' not in CRIME)
check('bribes are still remembered', 'RememberDeal(akSpeaker, "bribe", cost)' in settle)
debts_fn = func(LOANS, 'CheckDebts')
check('loan_collect off: no walk-up, checked before anything else',
      0 <= debts_fn.find('If !MLWW_Util.SettingOn("loan_collect")') < debts_fn.find('WantToTell'))
check('loan_collect leaves the loan fact alone', 'SettingOn' not in func(LOANS, 'Text'))
power_read = func(PERSONAL, 'Line')
check('onlooker_remarks gates the powers-seen line', 'now - sawPower <= POWER_DAYS && MLWW_Util.SettingOn("onlooker_remarks")' in power_read)
night_fn = func(MEETINGS, 'TellNightVisit')
check('the night-visit clause goes through TellNightVisit', 'If place == 0 && TellNightVisit(akNpc)' in func(MEETINGS, 'Doing'))
check('onlooker_remarks gates the night-visit line, before the once-a-night stamp',
      0 <= night_fn.find('MLWW_Util.SettingOn("onlooker_remarks")') < night_fn.find('StorageUtil.SetIntValue(akNpc, KEY_NIGHT_TOLD, night)'))
check('the stamp is written only after a trespass and a new night',
      night_fn.find('!Trespass(akNpc)') < night_fn.find('== night') < night_fn.find('SetIntValue(akNpc, KEY_NIGHT_TOLD'))
check('NightOf shifts by 6 hours', '(afGameTime - 0.25) as int' in func(MEETINGS, 'NightOf'))


def night_of(game_time):
    """Port of MLWW_Meetings.NightOf (Papyrus 'as int' truncates)."""
    return int(game_time - 0.25)


def night_visit(told, game_time, on=True, trespass=True):
    """Port of MLWW_Meetings.TellNightVisit: (tell, new told)."""
    if not on or not trespass:
        return False, told
    night = night_of(game_time)
    if told == night:
        return False, told
    return True, night


check('23:00 and 03:00 the next day are the same night', night_of(5 + 23 / 24) == night_of(6 + 3 / 24) == 5)
check('the next evening is a new night', night_of(6 + 22 / 24) == 6)
told = -1
first, told = night_visit(told, 5 + 23 / 24)
again, told = night_visit(told, 6 + 2 / 24)
next_night, told = night_visit(told, 6 + 23 / 24)
check('night visit: told at the first talk, not again that night, again the next night', (first, again, next_night) == (True, False, True))
check('night visit: switch off tells nothing and stamps nothing', night_visit(-1, 5.95, on=False) == (False, -1))
check('night visit: no trespass stamps nothing', night_visit(-1, 5.95, trespass=False) == (False, -1))

print(f'{checklib.fails} failed')
sys.exit(1 if checklib.fails else 0)
