"""Static checks for the Touch line (no game needed).

1. Awwww's end= and rel= fields are read: rel picks the relation (Awwww's four words, else the same tiers from the
   game), end=enough says the NPC pulled away (not twice when the mood already says so), unknown ends say nothing.
2. A hug (I'm Glad You're Here) is worded and scored by relation: a stranger is hugged without asking, gives no care
   and gets "barely knows"; friends, followers and spouses give care; animals are still petted.
3. A burst of touches gets one answer: AskForAnswer waits for a quiet spell (a touch told meanwhile joins the waiting
   answer), a session begun meanwhile holds it back, the wait is capped and a stale wait does not block forever.
4. The NPC is named once per line: every action part says "@", and NameRefs turns the first "@" into the name and the
   rest into pronouns (checked on the real part texts from the script).
5. A sleeper who never woke (asleep, not a lap nap, still asleep at the end) is not told and gets no care; only the
   people in a talk without them hear it as seen. One who woke is told they woke up to it.
6. No Papyrus reserved word used as a variable name; no control characters.
8. Touch history: sessions, kisses and the last 3 moods are kept per NPC (also for hugs and animal pets, never for a
   sleeper who did not know); one fact at most is added (a stranger's first touch, a first kiss but not for a spouse,
   upset three times in a row, a habit from the 10th session), read before this touch is recorded.
9. Body state: a badly hurt NPC (health under 30 percent) is said so, in the Awwww line and on hugs.
10. Partners who saw it: only a kiss or the lap with someone who is not the player's spouse or lover; witnesses are
    the player's spouse or lover (rank 4), awake, adult, not the touched NPC, not in the talk, with the player in
    sight; kept for their next talk; MLWT_PartnerSees (ESL id 0x801, default 1) turns it off, and the quest fills it.
11. Only those who could see it: the rule's numbers are Direct AI Connect's group-talk earshot numbers (port run on
    cases); a touch outside the talk that nobody in it could see is not told; some saw it: "Only X saw it."; in the
    talk, the others who could not see it are named; the wording never trips the Hub's hearing-marker reader; both
    switches (touch_earshot, the Hub's group_earshot) turn it off.
12. Pacing: every answer without the player speaking goes through MLW_Pace.TryReact("touch"), after the burst wait;
    live lines (TellLive) reach only a talk the NPC is in and are never kept.

usage: py -3 check_touch.py [--awwww E:/CODING/mod-research/awwww-199040]
Exit code 1 on any failure.
"""
import argparse, os, re, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, 'Source', 'Scripts', 'MLWT_Touch.psc')
fails = []


def check(ok, msg):
    if ok:
        print('  ok   ' + msg)
    else:
        fails.append(msg)
        print('  FAIL ' + msg)


def body(src, header):
    """The text of one Function/Event, from its header line to its End line."""
    start = src.find(header)
    if start < 0:
        return ''
    end_kw = 'EndEvent' if header.lstrip().startswith('Event') else 'EndFunction'
    return src[start:src.find(end_kw, start)]


# A model of NameRefs and JoinParts, run on the part texts read from the script.
PRONOUNS = {0: ('his', 'him'), 1: ('her', 'her'), 2: ('their', 'them')}


def name_refs(text, name, sex):
    out, named = '', False
    while '@' in text:
        at = text.index('@')
        out += text[:at]
        possessive = text[at + 1:at + 3] == "'s"
        if not named:
            out += name + ("'s" if possessive else '')
            named = True
        else:
            out += PRONOUNS[sex][0 if possessive else 1]
        text = text[at + (3 if possessive else 1):]
    return out + text


def join_parts(parts):
    if len(parts) == 1:
        return parts[0]
    return ', '.join(parts[:-1]) + ' and ' + parts[-1]


def check_fields(src):
    print('1. end= and rel=')
    awww = body(src, 'Event OnAwwwEnded')
    check('Field(asSummary, "rel")' in awww, 'OnAwwwEnded reads rel=')
    check('Field(asSummary, "end")' in body(src, 'string Function AwwwState'), 'the end of the line reads end=')
    rel = re.findall(r'SetRelation\(\d, "(\w+)"', src)
    check(rel == ['stranger', 'friend', 'follower', 'spouse'], f'relation table has Awwww\'s four words in order: {rel}')
    game = body(src, 'string Function GameRelation')
    check(all(w in game for w in ('GetRelationshipRank(PlayerRef)', 'IsPlayerTeammate()', '"spouse"', '"follower"',
                                  '"friend"', '"stranger"')), 'without rel= the tier comes from the game')
    check('relationNames.Find(asRel)' in body(src, 'int Function RelationIndex'), 'a known rel= word wins')
    check('endNames[0] = "enough"' in src, 'end=enough is known')
    state = body(src, 'string Function AwwwState')
    check('mood != "had enough"' in state, 'end=enough is not repeated when the mood is "had enough"')
    end_text = body(src, 'string Function EndText')
    check('If i < 0' in end_text and 'Return ""' in end_text, 'an unknown end= says nothing')
    care = body(src, 'float Function CareWeight')
    check('relationWarmShare[aiRelation]' in care and 'If weight > 0.0' in care,
          'a warm mood counts by the relation share, an angry one in full')
    check(re.search(r'SetRelation\(0, "stranger", "[^"]*", 0\.0, 0\.5\)', src) is not None,
          'a stranger: no care for a hug, half for a warm mood')


def check_hug(src):
    print('2. hugs by relation')
    hug = body(src, 'Event OnGyhHug')
    check('" hugged "' not in hug, 'no fixed " hugged " wording')
    check('relationHugParts[relation]' in hug and 'Score(npc, relationHugCare[relation])' in hug,
          'hug wording and care come from the relation table')
    check('RelationNote(npc, relation, false)' in hug, 'a stranger hug gets the "barely knows" note')
    pet = hug[:hug.find('int relation')]
    check('" petted "' in pet and 'Score(npc, 1.0)' in pet and 'Return' in pet, 'animals are still petted (+1 care)')
    parts = dict(re.findall(r'SetRelation\(\d, "(\w+)", "([^"]*)"', src))
    check(parts.get('stranger') == 'hugged @ without asking', f'stranger wording: {parts.get("stranger")}')
    check(all('@' in p for p in parts.values()), 'every hug wording names the NPC through "@"')
    note = body(src, 'string Function RelationNote')
    check('!= "stranger"' in note and 'barely knows' in note, 'only a stranger gets the note')


def check_burst(src):
    print('3. one answer for a burst')
    ask = body(src, 'Function AskForAnswer')
    check('lastToldAt = Utility.GetCurrentRealTime()' in ask, 'every touch told restarts the quiet wait')
    guard = ask.find('If answerWaiting')
    check(guard >= 0 and 'Return' in ask[guard:ask.find('EndIf', guard)], 'a touch while an answer waits joins it')
    check('ANSWER_STALE_SECONDS' in ask and 'lastToldAt >= answerAskedAt' in ask,
          'a stale or pre-restart wait does not block the next answer')
    check(ask.find('WaitForBurstEnd()') < ask.find('RequestEventTurn'), 'the turn is asked only after the burst')
    check(ask.rfind('answerWaiting = false') > ask.find('RequestEventTurn'), 'the flag is cleared after asking')
    wait = body(src, 'Function WaitForBurstEnd')
    check('BURST_MAX_SECONDS' in wait and 'BURST_QUIET_SECONDS' in wait, 'the wait has a quiet spell and a cap')
    check('aliasWasEmpty && held' in wait, 'only a session begun after the alias was let go holds the answer')
    tell = body(src, 'Function Tell(')
    check(tell.count('AskForAnswer') == 1 and 'Utility.Wait' not in tell, 'Tell itself never waits')


def check_names(src):
    print('4. the NPC named once')
    actions = body(src, 'string Function AwwwActions')
    texts = re.findall(r'Add(?:Part|Counted)\(parts, count, "([^"]*)"', actions)
    check(len(texts) == 12, f'twelve action parts found ({len(texts)})')
    check(all('@' in t for t in texts), 'every action part names the NPC through "@"')
    check('name' not in actions.replace('asPlayer', ''), 'no part adds the name itself')
    refs = body(src, 'string Function NameRefs')
    check('If at > 0' in refs, 'NameRefs never calls Substring with length 0 (that means "to the end")')
    check('possessivePronouns[sex]' in refs and 'objectPronouns[sex]' in refs, 'later mentions use pronouns')
    sample = [next(t for t in texts if t.startswith('stroked') and 'long' not in t),
              next(t for t in texts if t.startswith('booped')) + ' twice',
              next(t for t in texts if t.startswith('held')),
              next(t for t in texts if t.startswith('had @'))]
    sample[-1] += "Hadvar's lap"  # the part ends where the script adds the player's name
    line = 'Hadvar ' + name_refs(join_parts(sample), 'Lydia', 1) + '.'
    want = ("Hadvar stroked Lydia's head gently, booped her nose twice, held her chin and turned her face and had her "
            "lie with her head in Hadvar's lap.")
    check(line == want, f'female sample: {line}')
    line = 'Hadvar ' + name_refs(join_parts([next(t for t in texts if t.startswith('kissed'))] + sample[:1]), 'Ulfric', 0) + '.'
    check(line == "Hadvar kissed Ulfric and stroked his head gently.", f'male sample: {line}')
    check(name_refs('hugged @', 'Lydia', 2) == 'hugged Lydia', 'a single mention is the name')
    check('subject == ""' in body(src, 'string Function RelationNote'), 'no "They barely knows": the name instead')


def check_sleep(src):
    print('5. asleep means they do not know')
    slept = body(src, 'bool Function SleptThrough')
    check('GetSleepState()' in slept and '"lap"' in slept, 'still asleep at the end, not a lap nap')
    awww = body(src, 'Event OnAwwwEnded')
    i_seen, i_tell, i_score = awww.find('TellOnlookers'), awww.find('Tell(npc, line)'), awww.find('Score(')
    after = min(i_tell, i_score)
    check(0 <= i_seen < after and 'Return' in awww[i_seen:after],
          'a sleeper is only told to onlookers, never kept or scored')
    seen = body(src, 'Function TellOnlookers')
    check('KeepForLater' not in seen and 'InTalk(talk, akNpc)' in seen, 'onlookers only: nothing kept for the NPC')
    check('slept through it' in body(src, 'string Function AwwwLine'), 'the onlooker line says they slept through it')
    check('woke up to it' in body(src, 'string Function SleepText'), 'one who woke is told they woke up to it')


def check_text(src, raw):
    print('6. source text')
    check(re.search(r'^\s*(?:string|int|float|bool)\s+state\b', src, re.M | re.I) is None, 'no variable named "state"')
    check(not re.search(rb'[\x00-\x08\x0b\x0c\x0e-\x1f]', raw), 'no control characters')


def check_history(src):
    print('8. touch history')
    note = body(src, 'string Function HistoryNote')
    first = note.find('sessionsBefore == 0 && relation == "stranger"')
    kiss = note.find('relation != "spouse"')
    upset = note.find('UpsetStreak(akNpc, asMood)')
    habit = note.find('Return HabitNote(akNpc)')
    check(0 <= first < kiss < upset < habit, 'one fact, in order: first touch, first kiss, upset streak, habit')
    rec = body(src, 'Function RecordTouch')
    check('KEY_SESSIONS, 1' in rec and 'KEY_KISSES, 1' in rec and 'MAX_MOODS' in rec, 'counts and the capped mood list')
    check('If asMood == ""' in rec, 'a hug adds no mood')
    awww = body(src, 'Event OnAwwwEnded')
    check(awww.find('HistoryNote') < awww.find('RecordTouch') < awww.find('Tell(npc, line)'),
          'Awwww: history read before the touch is recorded, then told')
    check(awww.find('RecordTouch') > awww.find('If sleptThrough'), 'a sleeper who did not know is not recorded')
    hug = body(src, 'Event OnGyhHug')
    pet = hug[:hug.find('int relation')]
    check(pet.find('HabitNote') < pet.find('RecordTouch'), 'animal pets: habit read before recording')
    rest = hug[hug.find('int relation'):]
    check(rest.find('HistoryNote') < rest.find('RecordTouch') < rest.find('Tell(npc, line)'),
          'hugs: history read before recording')
    streak = body(src, 'int Function UpsetStreak')
    check('MoodWeight(asMood) >= 0.0' in streak and 'Return 0' in streak, 'no streak when this ending was not upset')
    check(re.search(r'int Property MAX_MOODS = 3 ', src) and re.search(r'int Property HABIT_SESSIONS = 9 ', src),
          'three moods kept, habit from the 10th session')


def check_body(src):
    print('9. body state')
    check(re.search(r'float Property HURT_HEALTH = 0\.3 ', src) is not None, 'hurt below 30 percent health')
    check('GetActorValuePercentage("Health") < HURT_HEALTH' in body(src, 'bool Function IsHurt'), 'hurt from health')
    check('If IsHurt(akNpc)' in body(src, 'string Function AwwwState'), 'the Awwww line says hurt')
    check(body(src, 'Event OnGyhHug').count('HurtNote(npc)') == 2, 'hugs and pets say hurt')


def check_partner(src):
    print('10. partners who saw it')
    awww = body(src, 'Event OnAwwwEnded')
    call = awww[awww.find('Score('):]
    check('(kissed || IntField(asSummary, "lap") > 0) && relationNames[relation] != "spouse"' in call
          and 'TellPartnersWhoSaw(npc, line)' in call, 'only romantic touches of someone not a spouse or lover')
    check('TellPartnersWhoSaw' not in body(src, 'Event OnGyhHug'), 'hugs never make a partner jealous')
    tell = body(src, 'Function TellPartnersWhoSaw')
    check(tell.find('PartnerSees.GetValueInt() == 0') < tell.find('LivingAround('), 'the setting is read before any scan')
    check('KeepForLater(witness' in tell, "kept for the partner's next talk")
    check('IsPartnerWhoSaw(witness, akNpc, talk) && FirstSightToday(witness)' in tell,
          'the day stamp is checked only for a partner who really saw it')
    first = body(src, 'bool Function FirstSightToday')
    check(0 <= first.find('== today') < first.find('SetIntValue(akWitness, KEY_PARTNER_SAW_DAY, today)'),
          'once a game day per partner: compare, then stamp')
    check('StorageUtil.GetIntValue(akWitness, KEY_PARTNER_SAW_DAY, -1)' in first, 'the stamp lives on the witness')

    def first_sight(stamp, game_time):
        today = int(game_time)
        return (False, stamp) if stamp == today else (True, today)
    seen, stamp = first_sight(-1, 10.2)
    again, stamp = first_sight(stamp, 10.9)
    next_day, stamp = first_sight(stamp, 11.1)
    check((seen, again, next_day) == (True, False, True), 'port: kept the first time, not again that day, again the next day')
    who = body(src, 'bool Function IsPartnerWhoSaw')
    for need, what in (('akWitness == akNpc', 'not the touched NPC'), ('GetRelationshipRank(PlayerRef) < 4', 'spouse or lover'),
                       ('IsMinor(akWitness)', 'no child'), ('GetSleepState() >= 3', 'awake'),
                       ('InTalk(akTalk, akWitness)', 'not already in the talk'), ('HasLOS(PlayerRef)', 'the player in sight')):
        check(need in who, 'witness: ' + what)
    records = os.path.join(REPO, 'tools', 'make_records.py')
    with open(records, encoding='utf-8') as f:
        rec = f.read()
    check("MLWT_PartnerSees - 000801_" in rec and 'Data: 1' in rec, 'the setting is a global at 0x801, on by default')
    check(r'Name: PartnerSees\n      Object: 000801:' in rec, 'the quest fills the PartnerSees property')
    check(0x800 <= 0x801 <= 0xFFF, 'the id is in the ESL range')


def number(src, name):
    found = re.search(rf'float Property {name} = ([\d.]+) AutoReadOnly', src)
    return float(found.group(1)) if found else None


def can_see(facts, sight, wall):
    """Port of CanSee: facts = dict(asleep, same_space, metres, los)."""
    if facts['asleep'] or not facts['same_space']:
        return False
    if facts['metres'] > sight:
        return False
    return facts['metres'] <= wall or facts['los']


def check_earshot(src):
    print('11. only those who could see it')
    coding = os.path.dirname(REPO)
    dac = os.path.join(coding, 'Direct AI Connect', 'Source', 'backend', 'src', 'conversation', 'earshot.py')
    sight, wall, units = number(src, 'SIGHT_RANGE_M'), number(src, 'WALL_RANGE_M'), number(src, 'UNITS_PER_METRE')
    if os.path.isfile(dac):
        with open(dac, encoding='utf-8') as f:
            rule = f.read()
        check(f'NORMAL_RANGE_M = {sight}' in rule and f'WALL_RANGE_M = {wall}' in rule, 'the ranges are Direct AI Connect\'s')
        conv = os.path.join(coding, 'Direct AI Connect', 'Scripts', 'Source', 'MantellaConversation.psc')
        with open(conv, encoding='utf-8') as f:
            check(f'1.0 / {units}0' in f.read(), 'game units per metre as Direct AI Connect')
    near = dict(asleep=False, same_space=True, metres=5.0, los=True)
    check(can_see(near, sight, wall), 'port: awake, close, in sight')
    check(not can_see(dict(near, metres=12.5), sight, wall), 'port: too far')
    check(not can_see(dict(near, los=False), sight, wall), 'port: behind a wall at 5 m')
    check(can_see(dict(near, los=False, metres=2.5), sight, wall), 'port: through a door up close')
    check(not can_see(dict(near, asleep=True), sight, wall), 'port: asleep')
    check(not can_see(dict(near, same_space=False), sight, wall), 'port: another cell')
    rule = body(src, 'bool Function CanSee')
    check('GetSleepState() == 3' in rule and 'SameSpace(akWitness, akNpc)' in rule and 'metres > SIGHT_RANGE_M' in rule
          and 'metres <= WALL_RANGE_M || akWitness.HasLOS(akNpc) || akWitness.HasLOS(PlayerRef)' in rule, 'CanSee as ported')
    seen = body(src, 'Function TellAsSeen')
    check(seen.find('If seenCount == 0') < seen.find('Return', seen.find('If seenCount == 0')) < seen.find('AddEvent(line)'),
          'nobody in the talk could see it: not told')
    check('" Only " + JoinParts(seen, seenCount) + " saw it."' in seen, 'some saw it: they are named')
    check('If !EarshotOn()' in seen and 'AddEvent(asLine)' in seen, 'rule off: told as before')
    tell = body(src, 'Function Tell(')
    check('AddEvent(asLine + UnseenNote(talk, akNpc))' in tell and 'TellAsSeen(talk, akNpc, asLine)' in tell, 'Tell uses the rule both ways')
    check('TellAsSeen(talk, akNpc, asLine)' in body(src, 'Function TellOnlookers'), 'a sleeper\'s onlookers too')
    on = body(src, 'bool Function EarshotOn')
    check('"touch_earshot", 1) != 0' in on and '"group_earshot", 1) != 0' in on, 'both switches, missing = on')
    hub = os.path.join(coding, 'Integration Hub', 'server')
    if os.path.isdir(hub):
        sys.path.insert(0, hub)
        from living_world import earshot_memory
        samples = ["Hadvar booped Lydia's nose. Only Faendal and Uthgerd saw it.",
                   "Hadvar booped Lydia's nose. Faendal did not see it."]
        check(all(earshot_memory.parse(s) is None for s in samples), 'the wording is never read as a hearing marker')
    check('did not hear this' not in src and 'Heard by:' not in src, 'no hearing-marker phrases in the script')


def check_pacing(src):
    print('12. pacing')
    ask = body(src, 'Function AskForAnswer')
    check(0 <= ask.find('WaitForBurstEnd()') < ask.find('MLW_Pace.TryReact("touch", akNpc, REACT_COOLDOWN)') < ask.find('RequestEventTurn'),
          'one answer per burst, and the pacing has the last word')
    check(number(src, 'REACT_COOLDOWN') == 20.0, 'twenty seconds between answers at Normal')
    live = body(src, 'Function TellLive')
    check('!talk || !InTalk(talk, akNpc)' in live and 'KeepForLater' not in live and 'AskForAnswer(talk, akNpc)' in live,
          'live lines: only to a talk the NPC is in, never kept')
    check(src.count('AskForAnswer(') == src.count('AskForAnswer(talk, akNpc)') + 1, 'every caller names the NPC')


def check_awwww(path):
    strings = os.path.join(path, 'dll-strings.txt')
    if not os.path.isfile(strings):
        return
    print('7. Awwww 2.2 strings')
    with open(strings, encoding='utf-8', errors='replace') as f:
        text = f.read()
    check('v=%d;end=%s;mood=%s;rel=%s;' in text, 'Awwww sends end= and rel=')
    lines = set(text.splitlines())
    check({'stranger', 'friend', 'follower', 'spouse', 'enough'} <= lines, 'Awwww has the rel words and "enough"')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--awwww', default='E:/CODING/mod-research/awwww-199040')
    a = ap.parse_args()
    with open(SCRIPT, 'rb') as f:
        raw = f.read()
    src = raw.decode('utf-8')
    check_fields(src)
    check_hug(src)
    check_burst(src)
    check_names(src)
    check_sleep(src)
    check_text(src, raw)
    check_history(src)
    check_body(src)
    check_partner(src)
    check_earshot(src)
    check_pacing(src)
    check_awwww(a.awwww)
    print(f'\n{len(fails)} failure(s)')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
