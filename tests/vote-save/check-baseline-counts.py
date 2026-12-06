"""Exercise the pinned 1.14 game-version and legacy count repair blocks."""

import argparse
import os
import pathlib
import re
import subprocess
import tempfile


def extract(source):
    writer = re.search(
        r"void CvGame::write\(FDataStreamBase\* pStream\)[^\n]*\n\{"
        r"(?P<body>.*?\bpStream->Write\(uiFlag\);)", source, re.S
    )
    if writer is None:
        raise ValueError("CvGame writer prefix not found")
    reader_start = source.index("void CvGame::onAllGameDataRead()")
    reader_end = source.index("\t// <advc.134a>", reader_start)
    reader_slice = source[reader_start:reader_end]
    migration = re.search(r"\tif \(m_uiSaveFlag < 28\)\n.*\Z", reader_slice, re.S)
    return writer.group('body'), migration.group(0) if migration else ""


STUBS = r"""
#include <cassert>
#include <cstddef>
#include <cstdlib>
#include <cstring>
#include <vector>

typedef unsigned int uint;
const int ALIVE = 0;
const int ReligionCount = 2;
const int CorporationCount = 2;

#define PROFILE_FUNC() do {} while (0)

struct City
{
    bool religion[ReligionCount];
    bool corporation[CorporationCount];
    bool isHasReligion(int i) const { return religion[i]; }
    bool isHasCorporation(int i) const { return corporation[i]; }
};

struct Player
{
    Player() : alive(false), adjustments(0)
    {
        for (int i = 0; i < ReligionCount; ++i) religion[i] = 0;
        for (int i = 0; i < CorporationCount; ++i) corporation[i] = 0;
    }
    bool alive;
    int adjustments;
    int religion[ReligionCount];
    int corporation[CorporationCount];
    std::vector<City> cities;
    int getHasReligionCount(int i) const { return religion[i]; }
    int getHasCorporationCount(int i) const { return corporation[i]; }
    void changeHasReligionCount(int i, int by) { religion[i] += by; ++adjustments; }
    void changeHasCorporationCount(int i, int by) { corporation[i] += by; ++adjustments; }
};

std::vector<Player> players;

template <int Filter> class PlayerIter
{
public:
    PlayerIter() : i(0) { skip(); }
    bool hasNext() const { return i < players.size(); }
    void operator++() { ++i; skip(); }
    Player* operator->() const { return &players[i]; }
    Player& operator*() const { return players[i]; }
private:
    std::size_t i;
    void skip() { while (hasNext() && !players[i].alive) ++i; }
};

#define FOR_EACH_ENUM(T) for (int eLoop##T = 0; eLoop##T < T##Count; ++eLoop##T)
#define FOR_EACH_CITY(name, player) for (std::size_t i = 0; i < (player).cities.size(); ++i) if (City const* name = &(player).cities[i])

struct FDataStreamBase
{
    std::vector<uint> words;
    void Write(uint i) { words.push_back(i); }
};

struct CvGame
{
    CvGame(uint flag) : m_uiSaveFlag(flag) {}
    void write(FDataStreamBase* pStream);
    void readPostLoad();
    uint m_uiSaveFlag;
};
"""


CHECKS = r"""
static void checkWrite()
{
    CvGame g(0);
    FDataStreamBase stream;
    g.write(&stream);
    assert(stream.words.size() == 1 && stream.words[0] == 28);
}

static void checkRepair(uint flag)
{
    players.assign(3, Player());
    players[0].alive = true;
    players[0].religion[0] = -126; // 130 held in a historical signed byte
    players[0].religion[1] = 2;
    players[0].corporation[0] = 0;
    players[0].corporation[1] = -125;
    for (int i = 0; i < 132; ++i)
    {
        City c = {{i < 130, i >= 130}, {false, i < 131}};
        players[0].cities.push_back(c);
    }
    players[1].alive = true;
    players[1].religion[0] = -1;
    players[1].corporation[1] = 1;
    City c = {{false, false}, {false, true}};
    players[1].cities.push_back(c);
    players[2].religion[0] = -9;
    players[2].corporation[1] = -7;

    CvGame g(flag);
    g.readPostLoad();
    if (flag < 28)
    {
        assert(players[0].religion[0] == 130);
        assert(players[0].corporation[1] == 131);
        assert(players[0].adjustments == 2);
        assert(players[1].religion[0] == 0);
        assert(players[1].adjustments == 1);
        g.readPostLoad(); // Repair is idempotent after negative counts are gone.
        assert(players[0].adjustments == 2 && players[1].adjustments == 1);
    }
    else
    {
        assert(players[0].religion[0] == -126);
        assert(players[0].corporation[1] == -125);
        assert(players[0].adjustments == 0 && players[1].adjustments == 0);
        assert(players[1].religion[0] == -1);
    }
    assert(players[0].religion[1] == 2 && players[0].corporation[0] == 0);
    assert(players[1].corporation[1] == 1);
    assert(players[2].religion[0] == -9 && players[2].corporation[1] == -7);
    assert(players[2].adjustments == 0);
}

int main(int argc, char** argv)
{
    assert(argc == 2);
    if (std::strcmp(argv[1], "writer") == 0) checkWrite();
    else checkRepair(static_cast<uint>(std::atoi(argv[1])));
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=pathlib.Path,
                        default=pathlib.Path(__file__).resolve().parents[2] /
                        'CvGameCoreDLL' / 'CvGame.cpp')
    parser.add_argument('--case', default='all', choices=['all', 'writer', '26', '27', '28', '29'])
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    writer, repair = extract(args.source.read_text(encoding='latin1'))
    source = (STUBS + "\nvoid CvGame::write(FDataStreamBase* pStream)\n{" + writer + '\n}\n' +
              "\nvoid CvGame::readPostLoad()\n{\n" + repair + '\n}\n' + CHECKS)
    flags = ['-std=c++03', '-Wall', '-Wextra', '-Werror', '-pedantic', '-fno-exceptions']
    env = os.environ.copy()
    if args.sanitize:
        flags += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie']
        env.setdefault('ASAN_OPTIONS', 'detect_leaks=0')
        env.setdefault('UBSAN_OPTIONS', 'halt_on_error=1')
    cases = ['writer', '26', '27', '28', '29'] if args.case == 'all' else [args.case]
    with tempfile.TemporaryDirectory(prefix='vote-base-counts-') as tmp:
        cpp = pathlib.Path(tmp) / 'check.cpp'
        exe = pathlib.Path(tmp) / 'check'
        cpp.write_text(source)
        subprocess.run(['g++'] + flags + [str(cpp), '-o', str(exe)], check=True)
        for case in cases:
            subprocess.run([str(exe), case], check=True, env=env)
    print('Pinned CvGame save-version and legacy count fixture passed ({})'.format(', '.join(cases)))


if __name__ == '__main__':
    main()
