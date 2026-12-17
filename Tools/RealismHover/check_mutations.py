"""Check that the suite detects eight injected defects. Never writes the C++ file."""
import run_tests as suite
from fixtures import Hover, CPP, check, show

MUTATIONS = [
    ('unclamped player category', 'else if (eEffective != eBase)', 'else if (iShift != 0)'),
    ('aid tied to shift', 'if (iTrust != 0 && !kUs.isAVassal())',
     'if (iShift != 0 && !kUs.isAVassal())'),
    ('active record-only effects', 'if (iMode == 1)\n\t\t\tappendRealismLine',
     'if (iMode == 0)\n\t\t\tappendRealismLine'),
    ('opposite reason sign', '(iTarget > 0) != bGood', '(iTarget > 0) == bGood'),
    ('missing contact gate', 'if (!kPlayer.canContact(eTargetPlayer, false))', 'if (false)'),
    ('unclamped team category', 'if (eTeamBase != eBase && eTeamEffective != eTeamBase)',
     'if (eTeamBase != eBase)'),
    ('aid from a vassal', 'if (iTrust != 0 && !kUs.isAVassal())', 'if (iTrust != 0)'),
    ('wrong bond attribution', 'iTrust == 0 ?\n\t\t\t\t\t"TXT_KEY_REALISM_BOND_SHIFT"',
     'iTrust != 0 ?\n\t\t\t\t\t"TXT_KEY_REALISM_BOND_SHIFT"'),
]


def main():
    suite.main()
    source = CPP.read_text(encoding='ascii')
    for label, old, new in MUTATIONS:
        check(source.count(old) == 1, ('source changed', old))
        hover = Hover(source.replace(old, new))
        suite.show = lambda s, language: show(s, language, hover)
        try:
            for group in (suite.snapshots, suite.attitudes, suite.bonds, suite.history,
                          suite.reasons, suite.modes):
                group()
        except AssertionError:
            print('DETECTED  ' + label)
        else:
            raise AssertionError('Undetected change to ' + label)
        finally:
            suite.show = show


if __name__ == '__main__':
    main()
