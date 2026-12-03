"""Offline checks for typed debts and contracts: the scripts themselves run on a made-up game (papyrus_sim.py), with a small stand-in for
the loan mod. No game needed.
usage: py -3 test/check_debts.py"""
import os
import re
import sys
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checklib  # noqa: E402
import papyrus_sim  # noqa: E402
from checklib import check  # noqa: E402

SCRIPTS = os.path.join(ROOT, 'Source', 'Scripts')
NAMES = ('MLWW_Debts', 'MLWW_DebtText', 'MLWW_Loans', 'MLWW_LoanMod', 'MLWW_Purse', 'MLWW_Settle', 'MLWW_Contracts', 'MLWW_Ledger')
WORLD, LOAN_MOD = 'Mantella Living World - World.esp', 'Septims on Credit.esp'
REQUESTS, RESULTS = 'MantellaLivingWorld/deals.json', 'MantellaLivingWorld/deal_results.json'


class LoanMod:
    """Septims on Credit as far as World calls it. A function its version lacks is an error, as in the game."""

    def __init__(self, version):
        self.version, self.owed, self.terms, self.visits, self.accepts = version, {}, {}, [], True

    def need(self, version):
        if self.version < version:
            raise AssertionError('the loan mod has no such function')

    def Owed(self, npc): return self.owed.get(npc, 0)
    def Text(self, npc, player): return f'{player} borrowed {self.owed[npc]} gold from them'

    def Make(self, npc, amount, rate, days, give=True):
        self.owed[npc], self.terms[npc] = amount + amount * rate // 100, (rate, days, 0)
        return True

    def Lend(self, npc, amount, rate, days, every, give=True):
        self.need(120)
        self.Make(npc, amount, rate, days)
        self.terms[npc] = (rate, days, every)
        return True

    def Pay(self, npc, amount, take=True):
        self.owed[npc] -= amount
        return amount

    def InterestDays(self):
        self.need(120)
        return 7

    def Version(self):
        self.need(131)
        return self.version

    def GiveNotebook(self, again): self.need(131)

    def VisitFor(self, debtor, creditor, owed):
        self.need(131)
        self.visits.append((debtor, creditor, owed))
        return self.accepts


def new_game(loan_mod=0, **switches):
    """A game with Lydia (travels with the player), Bellator and Nazeem; loan_mod: the installed version, 0 for none."""
    synced = []
    loans = LoanMod(loan_mod)
    util = papyrus_sim.Namespace(
        SettingOn=lambda key: switches.get(key, True), PlayerName=lambda: 'Kai', Today=lambda: int(game.day),
        Quote=lambda text: '"' + text.replace('"', '\\"') + '"', Log=lambda text: None, Hud=lambda text: game.notes.append(text))
    facts = papyrus_sim.Namespace(Sync=synced.append, Times=lambda n: {1: 'once', 2: 'twice'}.get(n, f'{n} times'))
    people = papyrus_sim.Namespace(Find=lambda name, ref, talk: game.people.get(name))
    game = papyrus_sim.Game(SCRIPTS, NAMES, MLWW_Util=util, MLWW_Facts=facts, MLWW_People=people, SOC_Loans=loans)
    game.people = {n: game.person(n, **v) for n, v in
                   {'Lydia': {'teammate': True}, 'Bellator': {'gold': 50}, 'Nazeem': {'gold': 300}, 'Mila': {'child': True}}.items()}
    game.loans, game.synced, game.letters = loans, synced, []

    def move(giver, taker, gold):
        if giver.gold < gold or gold <= 0:
            return False
        giver.gold, taker.gold = giver.gold - gold, taker.gold + gold
        return True
    game.forms[0x000808, WORLD] = papyrus_sim.Namespace(MoveGold=move)
    game.forms[0x000809, WORLD] = game.MLWW_Ledger
    game.forms[0x039F82, 'Skyrim.esm'] = papyrus_sim.Namespace(addItemToContainer=game.letters.append)
    for form, version in ((0x000824, 120), (0x00082B, 131)):
        game.forms[form, LOAN_MOD] = True if loan_mod >= version else None
    for script in NAMES:
        getattr(game, script).Game.IsPluginInstalled = lambda plugin: loan_mod > 0
    game.MLWW_Ledger.Register()
    return game


def request(game, number=1, **row):
    side = {f'{s}_{k}': v for s in ('who', 'whom') for k, v in (('ref', '00001234'), ('player', int(row.get(s) == 'Kai')))}
    base = {'id': f'd{number}', 'kind': 'owe', 'why': '', 'amount': 100, 'days': 7, 'pay_first': 0, 'target': '', 'player': 'Kai', 'day': game.day}
    return {**base, **side, **row}


def send(game, *rows):
    game.json.files[REQUESTS] = {'stamp': str(len(game.boxes)) + ','.join(r['id'] for r in rows),
                                 'requests': [{f'deal_{key}': value for key, value in r.items()} for r in rows]}
    game.MLWW_Ledger.HandleRequests()


def result(game):
    rows = game.json.files.get(RESULTS, {}).get('results', [])
    return rows[-1]['result'] if rows else None


def pass_days(game, days, may_ask=True):
    for _ in range(days):
        game.day += 1
        game.MLWW_Ledger.Hourly(may_ask)


def rows(game):
    debts = game.MLWW_Debts
    return [(debts.Text(r, 'kind'), debts.Text(r, 'state'), debts.Left(r)) for r in (debts.At(i) for i in range(debts.Count()))]


def debt(game, gold=1000, days=7, **row):
    game.answers.append('Make it real')
    send(game, request(game, who='Lydia', whom='Bellator', amount=gold, days=days, why='the horse', **row))
    return game.people['Lydia'], game.people['Bellator']


# --- requests ---------------------------------------------------------------------------------------------------------
game = new_game()
lydia, bellator = debt(game)
check('a debt between NPCs is asked in plain words', game.boxes[0][0] == 'Lydia owes Bellator 1,000 gold for the horse, due in 7 days.', game.boxes)
check('yes: a row, result real, both know it', rows(game) == [('owe', '', 1000)] and result(game) == 'real' and {lydia, bellator} <= set(game.synced))
text = game.MLWW_DebtText.Debts(bellator)
check('both people read the same line', text == game.MLWW_DebtText.Debts(lydia) == 'Lydia owes Bellator 1,000 gold for the horse, due in 7 days', text)
send(game, request(game, who='Lydia', whom='Bellator'))
check('a handled id is never asked again', len(game.boxes) == 1)

game = new_game()
game.answers.append('Only as a story')
send(game, request(game, who='Lydia', whom='Bellator'))
check('only as a story: nothing is made', rows(game) == [] and result(game) == 'story')

game = new_game(debts_real=False)
send(game, request(game, who='Lydia', whom='Bellator'))
check('switch off: a story, without a box', result(game) == 'story' and not game.boxes)

for name, row, want in (('a child owes nothing', {'who': 'Mila', 'whom': 'Bellator'}, 'not_possible'),
                        ('a child is owed nothing', {'who': 'Lydia', 'whom': 'Mila'}, 'not_possible'),
                        ('an unknown debtor', {'who': 'Nobody', 'whom': 'Bellator'}, 'not_possible'),
                        ('the player cannot owe a mere name', {'who': 'Kai', 'whom': 'Nobody'}, 'not_possible'),
                        ('another character', {'who': 'Lydia', 'whom': 'Bellator', 'player': 'Inga'}, None),
                        ('agreed days ago', {'who': 'Lydia', 'whom': 'Bellator', 'day': 90.0}, None),
                        ('agreed in a later save', {'who': 'Lydia', 'whom': 'Bellator', 'day': 110.0}, None)):
    game = new_game()
    send(game, request(game, **row))
    check(f'request: {name}', result(game) == want and not game.boxes and rows(game) == [], (result(game), game.boxes))

game = new_game()
game.player.IsInCombat = lambda: True
send(game, request(game, who='Lydia', whom='Bellator'))
check('in a fight the question waits', not game.boxes and result(game) is None and game.MLWW_Ledger.waiting)
game.player.IsInCombat = lambda: False
game.answers.append('Make it real')
game.MLWW_Ledger.HandleRequests()
check('and comes afterwards', result(game) == 'real')

# --- debts with the player --------------------------------------------------------------------------------------------
game = new_game()
nazeem = game.people['Nazeem']
game.answers += ['Make it real', 'Make it real']
send(game, request(game, who='Kai', whom='Nazeem', amount=500, why='the house'), request(game, 2, who='Nazeem', whom='Kai', amount=200))
owed = game.MLWW_Loans.Owed(nazeem)
check('what both owe each other is set off, no gold moves', owed == 300 and (game.player.gold, nazeem.gold) == (5000, 300), owed)
line = game.MLWW_Loans.Text(nazeem, 'Kai')
check('the fact says what for', line == 'Kai has a debt to them for the house, 300 gold unpaid, to be repaid within 7 days', line)
send(game, {'id': 'x-d1', 'kind': 'cancel', 'target': 'd1', 'player': 'Kai', 'day': game.day})
check('taken back: the debt ends without a question', game.MLWW_Loans.Owed(nazeem) == 0 and result(game) == 'cancelled' and len(game.boxes) == 2)

game = new_game(loan_mod=131)
nazeem = game.people['Nazeem']
loans = game.MLWW_Loans
loans.Lend(nazeem, 400, 7)
check('with the loan mod it keeps what the player owes', game.loans.owed[nazeem] == 400 and loans.Own(nazeem) == 0)
loans.Lend(nazeem, 100, 7)
check('more on top of a loan mod loan is not counted twice', loans.Owed(nazeem) == 500 and loans.Own(nazeem) == 100)
clause = loans.Repay(nazeem, 450)
check('paying back clears the loan mod first', game.loans.owed[nazeem] == 0 and loans.Own(nazeem) == 50 and clause.endswith('50 gold still unpaid'), clause)
loans.Lend(nazeem, -80, 7)
check('lending to a lender pays them, the rest is theirs', loans.Owed(nazeem) == -30 and loans.TheyOwe(nazeem) == 30)
check('they pay back no more than they owe', loans.Repay(nazeem, -100) == "; that repays Nazeem's loan in full" and loans.Owed(nazeem) == 0)
loans.Lend(nazeem, 1_000_000_000, 7)
loans.Lend(nazeem, 900_000_000, 7)
loans.Lend(nazeem, 900_000_000, 7)
check('sums stay within what the game can hold', 0 < loans.Owed(nazeem) <= 1_000_000_000, loans.Owed(nazeem))

for version, terms in ((100, (10, 5, 0)), (120, (10, 5, 7)), (131, (10, 5, 7))):
    game = new_game(loan_mod=version)
    game.MLWW_Loans.Lend(game.people['Nazeem'], 100, 5, 10)
    check(f'loan mod {version}: interest days when it has them', game.loans.terms[game.people['Nazeem']] == terms and game.MLWW_LoanMod.Version() == version)

# --- settling ---------------------------------------------------------------------------------------------------------
game = new_game()
lydia, bellator = debt(game)
lydia.gold = 3000  # stored on her by the player
pass_days(game, 8)
check("gold stored on a follower is never touched", (lydia.gold, bellator.gold) == (3000, 50) and rows(game)[0][2] == 1000)
game.MLWW_Purse.Add(lydia, 300)
pass_days(game, 1)
check('their own purse pays part of it', (lydia.gold, bellator.gold, rows(game)[0][2]) == (2700, 350, 700))
lydia.teammate = False
pass_days(game, 1)
check('nor after she left the party', lydia.gold == 2700)

game = new_game()
game.answers.append('Make it real')
send(game, request(game, who='Nazeem', whom='Bellator', amount=250, days=2))
pass_days(game, 1)
check('before the due day a stranger keeps their gold', game.people['Nazeem'].gold == 300)
pass_days(game, 1)
check('from the due day on they pay from all they carry', game.people['Nazeem'].gold == 50 and rows(game) == [('owe', 'paid', 0)])
check('the paid debt is told', game.MLWW_DebtText.Debts(game.people['Nazeem']) == 'Nazeem paid Bellator back the 250 gold owed')
pass_days(game, 9)
check('and forgotten after a week', rows(game) == [])

for answer, owes, left in (('Yes', 0, 600), ('Yes, and they owe me', 400, 600), ('No', 0, 1000)):
    game = new_game()
    lydia, bellator = debt(game)
    game.answers.append(answer)
    clause = game.MLWW_Settle.OfferGold(bellator, 400)
    check(f'gold to the creditor, {answer}', game.MLWW_Loans.TheyOwe(lydia) == owes and rows(game)[0][2] == left and (clause == '') == (answer == 'No'))
check('nobody owes them: no question', game.MLWW_Settle.OfferGold(lydia, 400) == '' and len(game.boxes) == 2)

# --- unpaid -----------------------------------------------------------------------------------------------------------
game = new_game()
lydia, bellator = debt(game)
pass_days(game, 18)  # 11 days late
text = game.MLWW_DebtText.Debts(lydia)
check('without the loan mod collectors come off-screen, 7 days apart', text.endswith('11 days late, Lydia got a letter about it, collectors came twice'), text)
check('a follower\'s visits are told on screen, with no box', len(game.boxes) == 1 and sum('Collectors asked Lydia' in n for n in game.notes) == 2)
lydia.dead = True
pass_days(game, 1)
check('the debtor died: the debt ends', rows(game) == [])

for answer, gold, want in (('paid', 1000, ('paid_by_player', 0)), ('taken', 1000, ('taken', 1000)), ('left', 0, ('', 1000)), ('missed', 0, ('', 1000))):
    game = new_game(loan_mod=131)
    lydia, bellator = debt(game)
    pass_days(game, 10)
    check(f'collectors of the loan mod are sent once ({answer})', game.loans.visits == [(lydia, 'Bellator', 1000)], game.loans.visits)
    game.MLWW_Ledger.OnOtherDebt('SOC_OtherDebt', answer, float(gold), lydia)
    check(f'their answer: {answer}', rows(game)[0][1:] == want and bellator.gold == 50 + (gold if answer == 'paid' else 0), rows(game))
    check(f'the player owes it only when taken over ({answer})', game.MLWW_Loans.Owed(bellator) == (1000 if answer == 'taken' else 0))
    pass_days(game, 1)
    check(f'another visit the next day only when they were missed ({answer})', len(game.loans.visits) == 1 + (answer == 'missed'))
game = new_game(loan_mod=131)
lydia, bellator = debt(game)
pass_days(game, 10)
game.player.gold = 0
game.MLWW_Debts.Remove(1)
game.MLWW_Ledger.OnOtherDebt('SOC_OtherDebt', 'paid', 1000.0, lydia)
check('paid for a debt that just ended: the gold comes back', game.player.gold == 1000)

# --- contracts --------------------------------------------------------------------------------------------------------
def contract(first, kind='follow', days=7, gold=700, who='Lydia', whom='Kai'):
    made = new_game()
    made.answers.append('Make it real')
    send(made, request(made, kind=kind, who=who, whom=whom, amount=gold, days=days, pay_first=int(first), why='clean the house'))
    return made, made.people.get('Lydia')


game, lydia = contract(False)
check('a contract is asked in plain words', game.boxes[0][0] == 'Lydia travels with you for 7 days for 700 gold, paid when it is done.', game.boxes)
pass_days(game, 7)
check('served in full: the player owes the pay', rows(game) == [('follow', 'done', 700)] and game.MLWW_Loans.Owed(lydia) == 700)
game, lydia = contract(True)
check('paid now: the gold moves and is hers', (game.player.gold, lydia.gold, game.MLWW_Purse.Has(lydia)) == (4300, 700, 700))
pass_days(game, 7)
check('nothing more is owed at the end', game.MLWW_Loans.Owed(lydia) == 0)
for first, answer, owed in ((False, 'They left', 300), (False, 'I sent them away', 300), (True, 'They left', -400), (True, 'I sent them away', 0)):
    game, lydia = contract(first)
    pass_days(game, 3)
    lydia.teammate = False
    game.answers.append(answer)
    pass_days(game, 1)
    check(f'ended after 3 of 7 days, paid first {first}, {answer}: {owed}', game.MLWW_Loans.Owed(lydia) == owed and not rows(game)[0][1] == '', (game.MLWW_Loans.Owed(lydia), rows(game)))
game, lydia = contract(False)
lydia.teammate = False
pass_days(game, 1, may_ask=False)
check('a day of grace, and no question at a bad moment', len(game.boxes) == 1)
game = new_game()
game.player.gold = 10
game.answers += ['Make it real', 'OK']
send(game, request(game, kind='follow', who='Lydia', whom='Kai', amount=700, pay_first=1))
check('not enough gold to pay now: nothing is made', rows(game) == [] and result(game) == 'not_possible' and 'only 10 gold' in game.boxes[-1][0], game.boxes)

for who, whom, first, answer, want in (('Nazeem', 'Kai', False, 'Yes', 200), ('Nazeem', 'Kai', True, 'Yes', 0), ('Nazeem', 'Kai', True, 'No', -200),
                                       ('Nazeem', 'Kai', False, 'No', 0), ('Kai', 'Nazeem', False, 'Yes', -200), ('Kai', 'Nazeem', True, 'No', 200)):
    game, _ = contract(first, 'task', 2, 200, who, whom)
    game.answers.append(answer)
    pass_days(game, 2)
    owed = game.MLWW_Loans.Owed(game.people['Nazeem'])
    check(f'job of {who} for {whom}, paid first {first}, {answer}: {want}', owed == want, owed)
game, _ = contract(False, 'task', 2, 200, 'Nazeem', 'Bellator')
game.answers += ['3 more days', 'Yes']
pass_days(game, 4)
check('3 more days: no question before that', len(game.boxes) == 2 and rows(game) == [('task', '', 200)])
pass_days(game, 1)
check('a job between NPCs ends in a debt between them', rows(game) == [('task', 'done', 200), ('owe', '', 200)], rows(game))

# --- letters ----------------------------------------------------------------------------------------------------------
game = new_game()
nazeem = game.people['Nazeem']
game.MLWW_Loans.Lend(nazeem, 900, 2)
pass_days(game, 5)
check('an overdue lender writes once per due day', len(game.letters) == 1)
game.answers.append('Ask for 7 more days')
game.MLWW_Ledger.ReadLetters()
pass_days(game, 9)
check('more time: another letter after the new day', len(game.letters) == 2)
game.player.gold = 500
game.answers.append('Pay 500 gold')
game.MLWW_Ledger.ReadLetters()
check('the letter takes part of it', game.MLWW_Loans.Owed(nazeem) == 400 and nazeem.gold == 800)
game.player.gold = 500
game.answers.append('Pay 400 gold')
game.MLWW_Ledger.ReadLetters()
game.MLWW_Ledger.ReadLetters()
check('a settled letter says so', game.notes[-1] == 'This debt is settled' and game.MLWW_Loans.Owed(nazeem) == 0)
for setup in ({'loan_collect': False}, {'loan_mod': 131}):
    game = new_game(**setup)
    game.MLWW_Loans.Lend(game.people['Nazeem'], 900, 2)
    pass_days(game, 5)
    check(f'no letter of ours with {setup}', game.letters == [])

# --- the notebook, the texts ------------------------------------------------------------------------------------------
game = new_game(loan_mod=131)
lydia, _ = debt(game)
game.MLWW_Loans.Lend(game.people['Nazeem'], -250, 7)
lines = game.storage.data['listString', None, 'soc_notebooklines']
check('the notebook lists who owes the player and the debts between NPCs', lines == ['Nazeem owes you 250 gold, due in 7 days', 'Lydia owes Bellator 1,000 gold for the horse, due in 7 days'], lines)
game = new_game(loan_mod=120)
debt(game)
check('an older loan mod gets no lines', not game.storage.data.get(('listString', None, 'soc_notebooklines')))
banned = re.compile(r'\b(should|must|soon|recently|ago|today|grateful|angry|trusts?)\b', re.I)
source = Path(SCRIPTS, 'MLWW_DebtText.psc').read_text(encoding='utf-8')
check('fact texts hold no feeling or relative date', not [t for t in re.findall(r'"([^"]*)"', source) if banned.search(t)])
game = new_game()
for number in range(12):
    game.answers.append('Make it real')
    send(game, request(game, number, who='Lydia', whom='Bellator', why='a long story about a horse and a cart', amount=10 + number))
check('many debts still fit the fact line', len(game.MLWW_DebtText.Debts(game.people['Lydia'])) <= 280)

print(f'{checklib.fails} failed')
sys.exit(1 if checklib.fails else 0)
