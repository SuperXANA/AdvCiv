#!/usr/bin/env python3
"""Exercise the Portal Mist profit calculation and compact city yield limits."""

# <XANA 12-07-2026: ChatGPT check Portal Mist trade yield capacity>
import argparse
from pathlib import Path
import subprocess
import tempfile


PRELUDE = r'''
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstring>
#include <stdint.h>
#include <vector>

typedef int64_t __int64; // MSVC spelling used in the extracted code.
#define MAX_INT INT_MAX
#define MIN_INT INT_MIN
#define MAX_SHORT SHRT_MAX
int diagnostics;
#define FAssertMsg(condition, text) if (!(condition)) { ++diagnostics; }
typedef int YieldTypes;
#define FOR_EACH_ENUM(type) for (YieldTypes eLoopYield = 0; eLoopYield < 3; ++eLoopYield)
struct CvCity;
struct Portals {
    int baseProfit;
    int getTradeProfit(const CvCity&) const { return baseProfit; }
};
struct Game {
    Portals portals;
    const Portals& getPortals() const { return portals; }
};
struct Globals {
    Game game;
    const Game& getGame() const { return game; }
} GC;
struct CvPlayer {
    short modifiers[3];
    int getTradeYieldModifier(YieldTypes yield) const { return modifiers[yield]; }
} owner;
#define GET_PLAYER(player) owner

struct CvCity {
    int cityModifier, ordinaryProfit;
    short baseYield[3], tradeYield[3];
    // <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    std::vector<CvCity*> m_aTradeCities;
    int routeRegistrations;
    void setTradeRoute(int player, bool selected) {
        assert(player == 0 && selected);
        ++routeRegistrations;
    }
    void setTradeYield(YieldTypes yield, int value) {
        baseYield[yield] += value - tradeYield[yield];
        tradeYield[yield] = value;
    }
    void updateTradeYields(bool bAssignRoutes);
    // </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    int totalTradeModifier() const { return cityModifier; }
    int getOwner() const { return 0; }
    int getTradeRoutes() const { return 1; }
    // <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    CvCity* getTradeCity(int index) const { return m_aTradeCities[index]; }
    // </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    int calculateTradeProfit(CvCity const* other) const { return other->ordinaryProfit; }
    int getBaseYieldRate(YieldTypes yield) const { return baseYield[yield]; }
    int getTradeYield(YieldTypes yield) const { return tradeYield[yield]; }
    int getPortalTradeProfit() const;
    int calculatePortalTradeProfit(int, int) const;
    int calculateTradeYield(YieldTypes, int) const;
};
'''

DRIVER = r'''
void check(CvCity const& city, int baseProfit, int expected, int expectedDiagnostics,
           int expectedTotalYield) {
    GC.game.portals.baseProfit = baseProfit;
    diagnostics = 0;
    int const portal = city.getPortalTradeProfit();
    assert(portal == expected);
    assert(diagnostics == expectedDiagnostics);
    int totalProfit = portal;
    for (size_t i = 0; i < city.m_aTradeCities.size(); ++i)
        totalProfit += city.m_aTradeCities[i]->ordinaryProfit;
    assert(city.calculateTradeYield(0, totalProfit) == expectedTotalYield);
}

int main(int argc, char** argv) {
    assert(argc == 2);
    CvCity city = { 150, 6, { 500, 100, 0 }, { 100, 0, 0 },
                    std::vector<CvCity*>(), 0 };
    city.m_aTradeCities.push_back(&city);
    owner.modifiers[0] = 100;
    owner.modifiers[1] = 50;
    // <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
#ifdef HAVE_YIELD_REFRESH
    if (std::strcmp(argv[1], "cached") == 0) {
        CvCity partner = city;
        city.m_aTradeCities[0] = &partner;
        GC.game.portals.baseProfit = 300;
        city.updateTradeYields(false);
        assert(city.tradeYield[0] == 10 && city.baseYield[0] == 410);
        assert(city.tradeYield[1] == 5 && city.baseYield[1] == 105);
        assert(city.m_aTradeCities[0] == &partner && partner.routeRegistrations == 0);
        GC.game.portals.baseProfit = 0;
        city.updateTradeYields(false);
        assert(city.tradeYield[0] == 6 && city.baseYield[0] == 406);
        assert(city.tradeYield[1] == 3 && city.baseYield[1] == 103);
        assert(city.m_aTradeCities[0] == &partner && partner.routeRegistrations == 0);
        city.updateTradeYields(true);
        assert(city.m_aTradeCities[0] == &partner && partner.routeRegistrations == 1);
        assert(city.tradeYield[0] == 6 && city.baseYield[0] == 406);
        return 0;
    }
#endif
    // </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    if (std::strcmp(argv[1], "ordinary") == 0) {
        check(city, 0, 0, 0, 6);
        check(city, 300, 4, 0, 10);
        city.cityModifier = -100;
        check(city, 300, -3, 0, 3);
        // Combined rounding happens after including existing trade routes.
        city.cityModifier = 100;
        city.ordinaryProfit = 1;
        owner.modifiers[0] = 50;
        check(city, 100, 1, 0, 1);
        return 0;
    }
    city.cityModifier = 200;
    // Both XML inputs fit a signed short; the old int product overflows.
    int const maxBaseProfit = SHRT_MAX * (100 + SHRT_MAX) / 100;
    if (std::strcmp(argv[1], "overflow") == 0) {
        owner.modifiers[0] = 10;
        owner.modifiers[1] = 0;
        check(city, maxBaseProfit, 215390, 0, 21539);
        return 0;
    }
    assert(std::strcmp(argv[1], "capacity") == 0);
    check(city, maxBaseProfit, 0, 1, 6);
    city.cityModifier = 100;
    // Total trade can fill the remaining space in the compact base yield.
    int const fittingPortal = SHRT_MAX - 400 - city.ordinaryProfit;
    check(city, fittingPortal * 100, fittingPortal, 0, SHRT_MAX - 400);
    check(city, (fittingPortal + 1) * 100, 0, 1, 6);
    // Use stored routes even if the current quota is temporarily lower.
    CvCity secondRoute = city;
    secondRoute.ordinaryProfit = 1;
    city.m_aTradeCities.push_back(&secondRoute);
    check(city, fittingPortal * 100, 0, 1, 7);
    city.m_aTradeCities.pop_back();
    // Any positive yield modifier can make a contribution unrepresentable.
    owner.modifiers[0] = 0;
    owner.modifiers[1] = 300;
    check(city, fittingPortal * 100, 0, 1, 0);
    // Even with no allocated trade yield, the public profit type is an int.
    owner.modifiers[1] = 0;
    city.cityModifier = INT_MAX;
    check(city, maxBaseProfit, 0, 1, 0);
    // A negative city modifier must not make the projected base yield negative.
    city.cityModifier = -100;
    city.ordinaryProfit = 15;
    city.baseYield[0] = 1;
    city.tradeYield[0] = 10;
    owner.modifiers[0] = 100;
    check(city, 600, -6, 0, 9);
    check(city, 700, 0, 1, 15);
    return 0;
}
'''


def compile_trade(source, directory, name, compiler):
    code = source.read_text(encoding='latin-1')
    functions = []
    # <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    signatures = ('int CvCity::getPortalTradeProfit(',
                  'int CvCity::calculatePortalTradeProfit(',
                  'int CvCity::calculateTradeYield(',
                  'void CvCity::updateTradeYields(')
    for signature in signatures:
        if signature not in code:
            continue  # The negative control predates the checked calculation.
        start = code.index(signature)
        functions.append(code[start:code.index('\n}', start) + 2])
    has_yield_refresh = signatures[-1] in code
    if has_yield_refresh:
        functions.append('#define HAVE_YIELD_REFRESH')
    # </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
    cpp = directory / (name + '.cpp')
    executable = directory / name
    cpp.write_text(PRELUDE + '\n'.join(functions) + DRIVER)
    subprocess.run([compiler, '-std=c++03', '-pedantic-errors', '-Wall', '-Wextra',
                    '-Werror', '-fno-exceptions', '-fsanitize=undefined',
                    '-fno-sanitize-recover=all', str(cpp), '-o', str(executable)],
                   check=True)
    return executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[2]
                        / 'CvGameCoreDLL/CvCity.cpp')
    parser.add_argument('--negative-control', type=Path)
    parser.add_argument('--compiler', default='g++')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='portal-trade-profit-') as temp:
        directory = Path(temp)
        fixed = compile_trade(args.source, directory, 'fixed', args.compiler)
        # <XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
        for case in ('ordinary', 'overflow', 'capacity', 'cached'):
            subprocess.run([str(fixed), case], check=True)
        print('PASS: ordinary trade, wide multiplication, stored routes and cache-only updates')
        # </XANA 12-07-2026: ChatGPT check Portal cache refresh side effects>
        if args.negative_control:
            original = compile_trade(args.negative_control, directory, 'original', args.compiler)
            subprocess.run([str(original), 'ordinary'], check=True)
            result = subprocess.run([str(original), 'overflow'], capture_output=True, text=True)
            if result.returncode == 0 or 'signed integer overflow' not in result.stderr:
                raise AssertionError('Original source did not reproduce the signed overflow')
            print('PASS: original source reproduced signed overflow in city modifier multiplication')


if __name__ == '__main__':
    main()
# </XANA 12-07-2026: ChatGPT check Portal Mist trade yield capacity>
