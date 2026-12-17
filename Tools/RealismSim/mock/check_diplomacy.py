"""Replay the one-sided offer screen with CyPlayer results from the C++ fixture."""
from pathlib import Path
from types import SimpleNamespace
import subprocess
import re

here = Path(__file__).resolve().parent
path = here.parents[2] / 'Assets/Python/CvDiplomacy.py'
source = path.read_text(encoding='latin-1')
# Keep both full screen methods. Adapt only the Python 2 debug print syntax
# in memory so the offline Python 3 runner needs no game installation.
body = source[source.index("class CvDiplomacy:"):]
body = re.sub(r'(?m)^(\s*)print (.+)$', r'\1print(\2)', body)
game_module = dict(DebugLogging=False, true=True, false=False,
                   TradeableItems=SimpleNamespace(TRADE_PEACE_TREATY=1),
                   AttitudeTypes=SimpleNamespace(ATTITUDE_PLEASED=3),
                   DiploEventTypes=SimpleNamespace(DIPLOEVENT_ASK_HELP='ASK',
                                                  DIPLOEVENT_MADE_DEMAND='DEMAND'))
exec(compile(body, str(path), 'exec'), game_module)


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def screen(ordinary, effective, cutoff, vassal=False, war_allowed=True, team=False,
           tribute=False, war=False, accepted=False):
    # Player IDs 0 and 1 deliberately differ from team IDs 7 and 8.
    buttons, calls, sent, replies = [], [], [], []
    other_team = 8 if team else 7

    def attitude(player):
        require(player == 1, 'Expected the active human as subject')
        calls.append(player)
        return effective

    def get_player(player):
        require(player == 0, 'Expected the AI trading partner as observer')
        return SimpleNamespace(getTeam=lambda: other_team, AI_getEffectiveAttitude=attitude,
                               AI_getHelpRequestAttitudeThreshold=lambda: cutoff,
                               AI_getAttitude=lambda subject: ordinary)

    game = SimpleNamespace(getActiveTeam=lambda: 8, getActivePlayer=lambda: 1)
    teams = {7: SimpleNamespace(isVassal=lambda master: master == 8 and vassal),
             8: SimpleNamespace(canDeclareWar=lambda target: target == 7 and war_allowed)}
    gc = SimpleNamespace(getGame=lambda: game, getTeam=teams.__getitem__, getPlayer=get_player)
    diplo = SimpleNamespace(getWhoTradingWith=lambda: 0, atWar=lambda: war,
                            theirVassalTribute=lambda: tribute, offerDeal=lambda: accepted,
                            ourOfferEmpty=lambda: True, theirOfferEmpty=lambda: False,
                            isAIOffer=lambda: False, clearUserComments=buttons.clear,
                            getTheirTradeOffer=lambda i: SimpleNamespace(ItemType=0),
                            startTrade=lambda *args: None, diploEvent=lambda *args: sent.append(args))
    game_module.update(gc=gc, CyDiplomacy=lambda: diplo)
    ui = game_module['CvDiplomacy']()
    ui.isComment = lambda a, b, *args: a == b
    ui.addUserComment = lambda name, *args: buttons.append(name)
    ui.getCommentID = lambda name: name
    ui.setAIComment = replies.append
    ui.determineResponses('AI_DIPLOCOMMENT_TRADING')
    require(buttons[-2:] == ['USER_DIPLOCOMMENT_NEVERMIND', 'USER_DIPLOCOMMENT_EXIT'], buttons)
    require(len(calls) == (0 if team or tribute or war else 1), (calls, buttons))
    for button in buttons:
        if button in ('USER_DIPLOCOMMENT_ASK', 'USER_DIPLOCOMMENT_DEMAND'):
            ui.handleUserResponse(button, -1, -1)
            action = button.split('_')[-1]
            require(sent == [(action, accepted, -1)], (button, sent))
            verdict = 'ACCEPT' if accepted else 'REJECT'
            require(replies == ['AI_DIPLOCOMMENT_%s_%s' % (verdict, action)], replies)
    return buttons[:-2]


offer = ['USER_DIPLOCOMMENT_OFFER']
require(screen(2, 3, 2, team=True) == offer + ['USER_DIPLOCOMMENT_DEMAND_TEAM'], 'team priority')
require(screen(2, 3, 2, vassal=True, tribute=True) ==
        offer + ['USER_DIPLOCOMMENT_VASSAL_TRIBUTE'], 'tribute priority')
require(screen(2, 3, 2, war=True) == ['USER_DIPLOCOMMENT_PROPOSE'], 'wartime offer')

for mode in range(3):
    rows = subprocess.check_output([str(here / 'offers'), str(mode), '--buttons'], text=True)
    require(len(rows.splitlines()) == 360, 'Incomplete C++ button matrix')
    count = 0
    for row in rows.splitlines():
        vassal, ordinary, effective, cutoff, demand, accepted = map(int, row.split())
        # In modes 0 and 1 compare to the legacy screen even for custom XML cutoffs.
        ask = (not demand) if mode == 2 else ordinary >= 3
        for can_declare in (False, True):
            expected = list(offer)
            if ask:
                expected.append('USER_DIPLOCOMMENT_ASK')
            elif vassal or can_declare:
                expected.append('USER_DIPLOCOMMENT_DEMAND')
            actual = screen(ordinary, effective, cutoff, vassal, can_declare, accepted=accepted)
            require(actual == expected, (mode, row, can_declare, expected, actual))
            count += 1
    print('Diplomacy mode %d: %d button cases passed' % (mode, count))
