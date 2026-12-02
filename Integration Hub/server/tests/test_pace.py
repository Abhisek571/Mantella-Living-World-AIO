"""Offline tests for the Hub's chattiness (MLW_Pace.psc): static checks on the Papyrus source, the MCM, the plugin
records and the callers, then a small port of the pace rules run on cases. The table numbers are read from the .psc,
so the port follows the script.
usage: py -3 tests/test_pace.py server
"""
import json
import re
import sys
from pathlib import Path

SERVER = Path(sys.argv[1])
HUB = SERVER.resolve().parent
REPO = HUB.parent
HUB_PLUGIN = 'Mantella Living World - Integration Hub.esp'
SCRIPTS = HUB / 'Source' / 'Scripts'
PACE = (SCRIPTS / 'MLW_Pace.psc').read_text(encoding='utf-8')

FAILS = []


def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


def function_body(source, name):
    match = re.search(rf'^(?:\w[\w\[\]]* )?(?:Function|Event) {name}\(.*?^End(?:Function|Event)', source, re.S | re.M)
    return match.group(0) if match else ''


def table_row(name):
    """(quiet, normal, chatty) of one ByChattiness row in MLW_Pace.psc."""
    match = re.search(rf'Function {name}\(\) global\s+Return ByChattiness\(([\d.]+), ([\d.]+), ([\d.]+)\)', PACE)
    return tuple(float(v) for v in match.groups()) if match else None


def constant(name):
    match = re.search(rf'Function {name}\(\) global\s+Return ([\d.]+)', PACE)
    return float(match.group(1)) if match else None


# ---------------------------------------------------------------------------------------------------------------------
# Static: API, keys, registration, records, MCM, callers
# ---------------------------------------------------------------------------------------------------------------------
check('TryClaim keeps its exact old signature', 'bool Function TryClaim(string asSource, float afCooldown) global' in PACE)
check('TryClaim is a flavour line without a speaker', 'Return TrySpeak(asSource, 1, None, afCooldown)' in function_body(PACE, 'TryClaim'))
check('TrySpeak has the agreed signature', 'bool Function TrySpeak(string asSource, int aiPriority, Actor akSpeaker, float afCooldown) global' in PACE)
check('Release exists', 'Function Release(string asSource) global' in PACE)
check('Reset clears every pace key, survival included', 'StorageUtil.ClearAllPrefix("MLW_Pace")' in function_body(PACE, 'Reset'))
keys = set(re.findall(r'StorageUtil\.\w+\((?:None|akSpeaker|speaker|akKey), "([^"]+)"', PACE))
check('every stored key starts with MLW_Pace (so Reset reaches it)', keys and all(k.startswith('MLW_Pace') for k in keys), keys)
check('stamps use game time in real seconds', 'Utility.GetCurrentGameTime() * 86400.0 / scale' in function_body(PACE, 'Now')
      and 'GetCurrentRealTime' not in PACE)
check('timescale read from Skyrim.esm TimeScale (0x3A)', 'Game.GetFormFromFile(0x00003A, "Skyrim.esm")' in PACE)
check('Chattiness global read at 0x818', 'Game.GetFormFromFile(0x000818, HUB_PLUGIN())' in PACE)
check('every grant and refusal goes to the Hub log as "pace"', 'Log("granted: "' in PACE and 'Log("refused: "' in PACE
      and 'hub.Log("pace", asText)' in function_body(PACE, 'Log'))
location_ids = dict(re.findall(r'keywordIds\[\d\] = (0x[0-9A-F]+)\s+; (LocType\w+)', PACE))
check('location keywords are the vanilla ones', location_ids == {
    '0x0FC1A3': 'LocTypePlayerHouse', '0x01CB87': 'LocTypeInn', '0x0130DB': 'LocTypeDungeon', '0x013168': 'LocTypeCity',
    '0x013166': 'LocTypeTown', '0x0130DC': 'LocTypeDwelling', '0x039793': 'LocTypeHabitation'}, location_ids)

hub = (SCRIPTS / 'MLW_Hub.psc').read_text(encoding='utf-8')
setup = (SCRIPTS / 'MLW_Setup.psc').read_text(encoding='utf-8')
check('the Hub registers the talk events at start', 'RegisterTalkEvents()' in function_body(hub, 'OnInit'))
register = function_body(hub, 'RegisterTalkEvents')
check('the Hub hears Mantella\'s start and end events', '"MantellaConversation_Started"' in register and '"MantellaConversation_Ended"' in register)
check('the events reach the pace script', 'MLW_Pace.TalkStarted()' in hub and 'MLW_Pace.TalkEnded()' in hub)
check('MLW_Setup.Sync registers them for existing saves', 'SyncTalkEvents()' in function_body(setup, 'Sync')
      and 'hub.RegisterTalkEvents()' in function_body(setup, 'SyncTalkEvents'))

globals_dir = HUB / 'esp' / 'Globals'
chatty = globals_dir / f'MLW_Chattiness - 000818_{HUB_PLUGIN}.yaml'
check('MLW_Chattiness record at 0x818, default Normal', chatty.is_file()
      and 'FormKey: 000818:' in chatty.read_text(encoding='utf-8') and 'Data: 1' in chatty.read_text(encoding='utf-8'))
check('MLW_PaceHourly stays in the plugin (old saves)', (globals_dir / f'MLW_PaceHourly - 00080A_{HUB_PLUGIN}.yaml').is_file())
used_ids = [p.name.split(' - ')[1][:6] for p in (HUB / 'esp').rglob('*.yaml') if ' - ' in p.name]
check('no other record uses 0x818', used_ids.count('000818') == 1, used_ids)

config = json.loads((HUB / 'MCM' / 'Config' / 'Mantella Living World - Integration Hub' / 'config.json').read_text(encoding='utf-8'))
controls = [c for page in config['pages'] for c in page['content']]
chatty_controls = [c for c in controls if c.get('text') == 'Chattiness']
check('the MCM shows Chattiness as Quiet / Normal / Chatty', len(chatty_controls) == 1 and chatty_controls[0]['type'] == 'enum'
      and chatty_controls[0]['valueOptions'] == {'sourceType': 'GlobalValue', 'sourceForm': f'{HUB_PLUGIN}|818',
                                                 'options': ['Quiet', 'Normal', 'Chatty']} and chatty_controls[0].get('help'))
check('the hourly slider is gone from the MCM', not any(c.get('valueOptions', {}).get('sourceForm') == f'{HUB_PLUGIN}|80A' for c in controls))

callers = {
    'World/Source/Scripts/MLWW_Initiative.psc': ['MLW_Pace.TrySpeak("initiative", 2, best, COOLDOWN)', 'MLW_Pace.Release("initiative")'],
    'World/Source/Scripts/MLWW_Banter.psc': ['MLW_Pace.TrySpeak("banter", 1, a, COOLDOWN)', 'MLW_Pace.Release("banter")'],
    'Survival/Source/Scripts/MLWS_Util.psc': ['MLW_Pace.TrySpeak("survival", aiPriority, akSpeaker, afPaceCooldown)'],
    'Survival/Source/Scripts/MLWS_Condition.psc': ['SayToPlayer(follower, line, PACE_COOLDOWN, 3)'],
    'Survival/Source/Scripts/MLWS_Beds.psc': ['SayToPlayer(akMate, line, PACE_COOLDOWN, 2)'],
    'Relationships/Source/Scripts/MRB_Ledger.psc': ['HubLoaded() && !MLW_Pace.TrySpeak("afterscene", 2, akPartner, 0.0)'],
}
for rel, needles in callers.items():
    text = (REPO / rel).read_text(encoding='utf-8')
    check(f'{Path(rel).name} asks the pacing as agreed', all(n in text for n in needles), [n for n in needles if n not in text])
ledger = function_body((REPO / 'Relationships/Source/Scripts/MRB_Ledger.psc').read_text(encoding='utf-8'), 'StartTalk')
check('after-scene talk asks before the spell cast', 0 <= ledger.find('MLW_Pace.TrySpeak(') < ledger.find('mantellaSpell.Cast('))
for stub in ('World', 'Survival', 'Relationships'):
    text = (REPO / stub / 'build' / 'stubs' / 'MLW_Pace.psc').read_text(encoding='utf-8')
    check(f'{stub} stub has TrySpeak', 'bool Function TrySpeak(string asSource, int aiPriority, Actor akSpeaker, float afCooldown) global' in text)

# ---------------------------------------------------------------------------------------------------------------------
# Simulation: a port of the rules in MLW_Pace.psc
# ---------------------------------------------------------------------------------------------------------------------
ROWS = {name: table_row(name) for name in ('GapMin', 'GapMax', 'PlayerQuiet', 'HourlyCap', 'SpeakerCooldown', 'CooldownScale')}
check('table rows read from the script', all(ROWS.values()), ROWS)
check('table matches the agreed numbers', ROWS == {
    'GapMin': (300, 150, 60), 'GapMax': (600, 300, 150), 'PlayerQuiet': (120, 60, 20), 'HourlyCap': (4, 8, 16),
    'SpeakerCooldown': (1800, 900, 300), 'CooldownScale': (2, 1, 0.5)}, ROWS)
MIN_CLAIM_GAP, CLAIM_STARTS_TALK = constant('MIN_CLAIM_GAP'), constant('CLAIM_STARTS_TALK')
IGNORED_UNDER, MAX_BACKOFF, LONG_AGO = constant('IGNORED_UNDER'), constant('MAX_BACKOFF'), constant('LONG_AGO')


class Pace:
    """Port of MLW_Pace: store is StorageUtil (key, owner) -> value; time is moved by hand."""

    def __init__(self, chattiness=1, roll=0.5):
        self.store, self.times = {}, []
        self.now, self.chattiness, self.roll = 1000.0, chattiness, roll
        self.place, self.busy, self.talk_running, self.player_in_talk = 1.0, '', False, True

    def row(self, name):
        return ROWS[name][self.chattiness]

    def get(self, key, default=-1.0, owner=None):
        return self.store.get((key, owner), default)

    def since(self, stamp):
        return LONG_AGO if stamp < 0 or stamp > self.now else self.now - stamp

    def wait_after_last_talk(self):
        kind = self.get('EndKind', 0)
        if kind == 2:
            return self.row('PlayerQuiet')
        if kind != 1:
            return 0.0
        base = self.row('GapMin') + self.get('GapRoll', 0.5) * (self.row('GapMax') - self.row('GapMin'))
        return base * self.place * self.get('Backoff', 1.0)

    def refusal(self, source, priority, speaker, cooldown):
        if self.talk_running:
            return 'talk running'
        if priority < 3 and self.busy:
            return self.busy
        wanted = cooldown * (self.row('CooldownScale') if priority < 3 else 1.0)
        if self.since(self.get('SourceAt_' + source)) < wanted:
            return 'own cooldown'
        if priority >= 3:
            return ''
        if self.since(self.get('ClaimAt')) < MIN_CLAIM_GAP:
            return 'another line just now'
        if self.since(self.get('EndAt')) < self.wait_after_last_talk():
            return 'gap'
        self.times = [t for t in self.times if self.since(t) <= 3600]
        if len(self.times) >= self.row('HourlyCap'):
            return 'hourly limit'
        if priority <= 1 and speaker and self.since(self.get('SpokeAt', owner=speaker)) < self.row('SpeakerCooldown'):
            return 'speaker'
        return ''

    def try_speak(self, source, priority, speaker=None, cooldown=0.0):
        why = self.refusal(source, priority, speaker, cooldown)
        if why:
            self.last_refusal = why
            return False
        s = self.store
        s[('PrevSourceAt', None)] = self.get('SourceAt_' + source)
        s[('PrevClaimAt', None)] = self.get('ClaimAt')
        s[('SourceAt_' + source, None)] = s[('ClaimAt', None)] = self.now
        s[('ClaimSource', None)], s[('ClaimSpeaker', None)], s[('ClaimOpen', None)] = source, speaker, 1
        self.times.append(self.now)
        if speaker:
            s[('PrevSpokeAt', None)] = self.get('SpokeAt', owner=speaker)
            s[('SpokeAt', speaker)] = self.now
        return True

    def restore(self, key, value, owner=None):
        if value < 0:
            self.store.pop((key, owner), None)
        else:
            self.store[(key, owner)] = value

    def release(self, source):
        if self.get('ClaimOpen', 0) != 1 or self.get('ClaimSource', '') != source:
            return False
        claimed = self.get('ClaimAt')
        self.restore('SourceAt_' + source, self.get('PrevSourceAt'))
        self.restore('ClaimAt', self.get('PrevClaimAt'))
        speaker = self.get('ClaimSpeaker', None)
        if speaker:
            self.restore('SpokeAt', self.get('PrevSpokeAt'), speaker)
        if claimed in self.times:
            self.times.remove(claimed)
        self.store[('ClaimOpen', None)] = 0
        return True

    def reset(self):  # StorageUtil.ClearAllPrefix("MLW_Pace"): every key, every owner, every source
        self.store.clear()
        self.times.clear()

    def talk_started(self):
        claimed = self.get('ClaimOpen', 0) == 1
        unprompted = claimed and self.since(self.get('ClaimAt')) <= CLAIM_STARTS_TALK
        self.store[('ClaimOpen', None)] = 0
        self.store[('TalkAt', None)] = self.now
        self.store[('TalkUnprompted', None)] = int(unprompted)
        self.store[('TalkWithPlayer', None)] = int(self.player_in_talk)

    def talk_ended(self):
        started = self.get('TalkAt')
        lasted = self.since(started)
        unprompted = started >= 0 and self.get('TalkUnprompted', 0) == 1
        self.store.pop(('TalkAt', None), None)
        self.store[('EndAt', None)] = self.now
        if not unprompted:
            self.store[('EndKind', None)], self.store[('Backoff', None)] = 2, 1.0
            return
        self.store[('EndKind', None)], self.store[('GapRoll', None)] = 1, self.roll
        if self.get('TalkWithPlayer', 0) == 1:
            backoff = 1.0 if lasted >= IGNORED_UNDER else min(self.get('Backoff', 1.0) * 2.0, MAX_BACKOFF)
            self.store[('Backoff', None)] = backoff

    def talk(self, seconds):
        self.talk_started()
        self.now += seconds
        self.talk_ended()


# Priority 3 gets past the gap, the cap and the speaker cooldown, but still counts.
p = Pace()
assert p.try_speak('banter', 1, 'Lydia', 120)
p.talk(60)
p.now += 1
check('flavour line refused inside the gap after an unprompted talk', not p.try_speak('banter', 1, 'Serana', 0) and p.last_refusal == 'gap')
check('urgent warning gets through the gap', p.try_speak('survival', 3, 'Lydia', 600))
check('urgent warning is still counted', len(p.times) == 2)
check('urgent warning still waits for its own cooldown', not p.try_speak('survival', 3, 'Lydia', 600) and p.last_refusal == 'own cooldown')
check('urgent warning still waits for a running talk', (setattr(p, 'talk_running', True), not p.try_speak('other', 3))[1])
p.talk_running = False
p.busy = 'player in combat'
check('combat refuses an owed talk', not p.try_speak('initiative', 2, 'Hulda', 0) and p.last_refusal == 'player in combat')
check('combat does not refuse an urgent warning', p.try_speak('survival2', 3, 'Lydia', 0))

# Gap counts from the END of the talk, random within the range, scaled by place.
p = Pace(roll=0.5)
assert p.try_speak('initiative', 2, 'Hulda', 0)
p.now += 5
p.talk(200)  # a long talk: the old 10 s from the claim is long over at its end
gap = 150 + 0.5 * 150  # Normal, middle of 150-300 s
p.now += gap - 1
check('owed talk still waits just before the gap from the talk end', not p.try_speak('initiative', 2, 'Belethor', 0))
p.now += 2
check('owed talk goes ahead once the gap from the talk end is over', p.try_speak('initiative', 2, 'Belethor', 0))
p = Pace(roll=0.0)
p.try_speak('banter', 1, 'Lydia', 0)
p.talk(60)
p.place = 2.0  # dungeon
p.now += 150 * 1.5
check('dungeon doubles the gap', not p.try_speak('banter', 1, 'Serana', 0))
p.now += 150 * 0.5 + 1
check('dungeon gap over', p.try_speak('banter', 1, 'Serana', 0))
p = Pace(chattiness=0, roll=1.0)
p.try_speak('banter', 1, 'Lydia', 0)
p.talk(60)
p.now += 599
check('Quiet: up to 600 s after the end', not p.try_speak('banter', 1, 'Serana', 0))
p = Pace(chattiness=2, roll=0.0)
p.try_speak('banter', 1, 'Lydia', 0)
p.talk(60)
p.now += 61
check('Chatty: 60 s after the end is enough', p.try_speak('banter', 1, 'Serana', 0))

# Quiet after a talk the player started.
for level, quiet in enumerate(ROWS['PlayerQuiet']):
    p = Pace(chattiness=level)
    p.talk(30)  # no claim before it: the player started it
    p.now += quiet - 1
    refused = not p.try_speak('banter', 1, 'Lydia', 0)
    p.now += 2
    check(f'player-started talk: quiet {int(quiet)} s on level {level}', refused and p.try_speak('banter', 1, 'Lydia', 0))

# A claim long before a talk does not make the talk unprompted.
p = Pace()
p.try_speak('banter', 1, 'Lydia', 0)
p.now += CLAIM_STARTS_TALK + 5
p.talk(5)
check('a talk long after a claim counts as the player\'s', p.get('EndKind', 0) == 2 and p.get('Backoff', 1.0) == 1.0)

# The same NPC does not speak up again too soon (flavour only).
p = Pace(chattiness=1)
p.try_speak('banter', 1, 'Lydia', 0)
p.store.pop(('ClaimAt', None))  # no gap in the way
p.now += 899
check('same NPC refused for banter inside 15 min', not p.try_speak('banter2', 1, 'Lydia', 0) and p.last_refusal == 'speaker')
check('another NPC may banter', p.try_speak('banter2', 1, 'Serana', 0))
p.store.pop(('ClaimAt', None))
check('an owed talk ignores the speaker cooldown', p.try_speak('afterscene', 2, 'Serana', 0))
p = Pace(chattiness=2)
p.try_speak('banter', 1, 'Lydia', 0)
p.now += 301
check('Chatty: the same NPC again after 5 min', p.try_speak('banter2', 1, 'Lydia', 0))

# Hourly cap: a rolling hour, all sources together.
for level, cap in enumerate(ROWS['HourlyCap']):
    p = Pace(chattiness=level)
    granted = 0
    for i in range(int(cap) + 3):
        p.now += MIN_CLAIM_GAP + 1
        granted += p.try_speak(f'source{i}', 2, f'npc{i}', 0)
    check(f'hourly cap {int(cap)} on level {level}', granted == cap and p.last_refusal == 'hourly limit')
    p.now = p.times[0] + 3601
    check(f'oldest claim leaves the rolling hour on level {level}', p.try_speak('later', 2, 'npc', 0))

# Module cooldowns scale with Chattiness.
for level, scale in enumerate(ROWS['CooldownScale']):
    p = Pace(chattiness=level)
    p.try_speak('initiative', 2, 'Hulda', 600)
    p.now += 600 * scale - 1
    p.store.pop(('ClaimAt', None))
    early = not p.try_speak('initiative', 2, 'Belethor', 600)
    p.now += 2
    check(f'own cooldown x{scale} on level {level}', early and p.try_speak('initiative', 2, 'Belethor', 600))

# Back-off: an ignored unprompted talk doubles the gap, up to x4; reset by a longer one or the player's talk.
p = Pace(roll=0.0)
base = 150.0
for want in (2.0, 4.0, 4.0):
    p.now += 10000
    assert p.try_speak('initiative', 2, None, 0)
    p.talk(IGNORED_UNDER - 5)
    check(f'ignored talk: back-off x{int(want)}', p.get('Backoff', 1.0) == want and p.wait_after_last_talk() == base * want)
p.now += 10000
p.try_speak('initiative', 2, None, 0)
p.talk(IGNORED_UNDER + 30)
check('an unprompted talk that lasts resets the back-off', p.get('Backoff', 1.0) == 1.0)
p.now += 10000
p.try_speak('initiative', 2, None, 0)
p.talk(5)
p.now += 10000
p.talk(5)  # the player's own talk
check('a talk the player starts resets the back-off', p.get('Backoff', 1.0) == 1.0)
p = Pace()
p.player_in_talk = False
p.try_speak('banter', 1, 'Lydia', 0)
p.talk(5)  # two NPCs and one line: never "ignored"
check('short banter between NPCs is not counted as ignored', p.get('Backoff', 1.0) == 1.0 and p.get('EndKind', 0) == 1)

# Release gives the claim back.
p = Pace()
p.try_speak('banter', 1, 'Lydia', 120)
p.now += 20
p.try_speak('banter', 1, 'Serana', 120)  # refused: own cooldown
p.now += 200
before = (dict(p.store), list(p.times))
assert p.try_speak('banter', 1, 'Serana', 120)
check('another source cannot release the claim', not p.release('initiative'))
check('release by its source', p.release('banter'))
check('release undoes the count, the cooldowns and the speaker stamp',
      p.times == before[1] and p.get('SourceAt_banter') == before[0][('SourceAt_banter', None)]
      and p.get('SpokeAt', owner='Serana') == -1.0 and p.get('ClaimAt') == before[0][('ClaimAt', None)])
check('after a release the next claim is not blocked by it', p.try_speak('banter', 1, 'Serana', 120))
p.talk_started()
check('no release once the talk started', not p.release('banter'))

# Reset clears everything, survival included.
p = Pace()
p.try_speak('survival', 3, 'Lydia', 600)
p.talk(5)
p.reset()
check('reset clears the survival cooldown', p.try_speak('survival', 3, 'Lydia', 600))
check('reset source text clears survival too (no fixed source list)', 'sources[' not in function_body(PACE, 'Reset'))

# TryReact: an answer inside a running talk (Touch). Static checks, then a port.
react = function_body(PACE, 'TryReact')
react_why = function_body(PACE, 'ReactRefusal')
check('TryReact has the agreed signature', 'bool Function TryReact(string asSource, Actor akSpeaker, float afCooldown) global' in PACE)
check('TryReact never counts toward the hourly cap or the gap',
      'MLW_PaceTimes2' not in react and 'MLW_PaceClaimAt' not in react and 'MLW_PaceClaimOpen' not in react)
check('TryReact stamps its own key (Reset reaches it)', 'StorageUtil.SetFloatValue(None, "MLW_PaceReactAt_" + asSource, now)' in react)
check('TryReact needs a running talk and a Hub that is not quiet',
      '!talk || !talk.IsRunning()' in react_why and 'hub.IsQuiet()' in react_why)
check('TryReact cooldown scales with Chattiness', 'afCooldown * CooldownScale()' in react_why)
touch_text = (REPO / 'Touch/Source/Scripts/MLWT_Touch.psc').read_text(encoding='utf-8')
ask = function_body(touch_text, 'AskForAnswer')
check('Touch asks TryReact before every event turn',
      0 <= ask.find('MLW_Pace.TryReact("touch", akNpc, REACT_COOLDOWN)') < ask.find('RequestEventTurn'))


def try_react(store, now, source, cooldown, scale, talk_running=True, quiet=False):
    """Port of TryReact: True and stamped, or False and untouched."""
    if quiet or not talk_running:
        return False
    stamp = store.get(source, -1.0)
    since = LONG_AGO if stamp < 0 or stamp > now else now - stamp
    if since < cooldown * scale:
        return False
    store[source] = now
    return True


for level, scale in enumerate(ROWS['CooldownScale']):
    reacted = {}
    first = try_react(reacted, 100.0, 'touch', 20.0, scale)
    early = try_react(reacted, 100.0 + 20.0 * scale - 1, 'touch', 20.0, scale)
    later = try_react(reacted, 100.0 + 20.0 * scale + 1, 'touch', 20.0, scale)
    check(f'reaction cooldown x{scale} on level {level}', first and not early and later)
check('no reaction without a running talk', not try_react({}, 100.0, 'touch', 20.0, 1.0, talk_running=False))
check('no reaction while the Hub is quiet', not try_react({}, 100.0, 'touch', 20.0, 1.0, quiet=True))
check('a stamp from a later save never blocks a reaction', try_react({'touch': 500.0}, 100.0, 'touch', 20.0, 1.0))

print('RESULT:' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
