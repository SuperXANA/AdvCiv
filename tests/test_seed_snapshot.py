#!/usr/bin/env python3
"""Cross-check the C++03 snapshot wire format against independent Python bytes.

Use python3 tests/test_seed_snapshot.py. The codec has no game or SQLite
dependencies. SQLSeedData::validate handles row relationships and UTF-8.
"""
from pathlib import Path
import os
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CPP = r'''
#include "CvSeedSnapshot.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <iterator>
typedef std::vector<unsigned char> Bytes;
using namespace Seed;

static bool decode(Bytes const& bytes, Stage& out, std::string& state)
{
    return decodeSnapshot(&bytes[0], static_cast<int>(bytes.size()), out, state);
}

static void reject(Bytes b, bool reseal = true)
{
    if (reseal)
    {
        const int n = static_cast<int>(b.size()) - 4;
        SnapshotCodec::putWord(&b[n], SnapshotCodec::checksum(&b[0], n));
    }
    Stage previous;
    previous.kCounts.iGamesSeen = 133;
    previous.endings.resize(2);
    std::string state = "SENTINEL";
    assert(!decode(b, previous, state));
    assert(state == "SENTINEL" && previous.kCounts.iGamesSeen == 133 &&
           previous.endings.size() == 2 && previous.labels.empty());
}

int main(int argc, char** argv)
{
    assert(argc == 2);
    const int integers[]={INT_MIN,INT_MIN+1,-8193,-8192,-65,-64,-1,0,1,63,64,8191,8192,INT_MAX};
    for (size_t j=0;j<sizeof(integers)/sizeof(*integers);j++) {
        unsigned char bytes[5];
        SnapshotCodec::Writer w(bytes,5);
        assert(w.value(integers[j]) && w.size>=1 && w.size<=5);
        SnapshotCodec::Reader r(bytes,w.size);
        int n=0;
        assert(r.value(n) && n==integers[j] && !r.left);
    }
    unsigned char bad[3][5]={{128,0,0,0,0},{128,128,128,128,16},{128,128,128,128,128}};
    for(int j=0;j<3;j++){
        SnapshotCodec::Reader r(bad[j],5);
        int n;
        assert(!r.value(n));
    }
    std::ifstream file(argv[1], std::ios::binary);
    std::istreambuf_iterator<char> first(file), last;
    Bytes ref(first, last), b;
    Stage k;
    std::string state;
    assert(!decodeSnapshot(NULL, 32, k, state));
    assert(!decodeSnapshot(&ref[0], -1, k, state));
    assert(!decodeSnapshot(&ref[0], MAX_SNAPSHOT_BYTES + 1, k, state));
    assert(decode(ref, k, state));
    assert(state == "SEEDED" && !k.bWinsOnly);
    Counts const& c = k.kCounts;
    assert(c.iGamesAsked == -1 && c.iMinTurns == 10 && c.iGamesSeen == 100 &&
           c.iGamesInHistory == 90 && c.iGamesUsed == 84 && c.iGamesChanged == 2 &&
           c.iGamesShort == 3 && c.iGamesOld == 5 && c.iGamesBeyond == 9 &&
           c.iScope == SCOPE_SERIES && c.iGamesOutside == 6);
    assert(k.labels.size() == 1 && k.labels[0].szSeries == "Cup" &&
           k.labels[0].szSeason == "\xC3\xA9");
    assert(k.leaders.size() == 2 && k.leaders[0].szLeaderKey == "A" &&
           k.leaders[0].szPersonalityKey.empty() && k.leaders[0].iPlayed == PLAYED_AI &&
           k.leaders[1].szLeaderKey == "B" && k.leaders[1].szPersonalityKey == "ALT_B" &&
           k.leaders[1].iPlayed == PLAYED_MIXED);
    for (int i = 0; i < NUM_LEADER_VALUES; ++i)
        assert(k.leaders[0].aiValue[i] == i && k.leaders[1].aiValue[i] == i+32);
    assert(k.pairs.size() == 1 && k.pairs[0].iLeader == 0 && k.pairs[0].iOther == 1);
    for (int i = 0; i < NUM_PAIR_VALUES; ++i)
        assert(k.pairs[0].aiValue[i] == (i==7 ? INT_MIN : i==9 ? INT_MAX : i+80));
    assert(k.victories.size() == 1 && k.victories[0].iLeader == 1 &&
           k.victories[0].iLabel == 0 && k.victories[0].szCivKey == "CIV" &&
           k.victories[0].szVictoryKey == "SPACE" && k.victories[0].iGamesEnabled == 8 &&
           k.victories[0].iGamesRetired == 4 && k.victories[0].iWins == 2 &&
           k.victories[0].iWinsUnverified == 1);
    assert(k.endings.size() == 1 && k.endings[0].szEndKey == "VICTORY" &&
           k.endings[0].iGames == 84);
    // No SQLite or game linkage. Both sides share these read-only lookups.
    Stage const& views = k;
    int a=views.findLeader("A","",PLAYED_AI);
    int z=views.findLeader("B","ALT_B",PLAYED_MIXED);
    int cup=views.findLabel("Cup","\xC3\xA9");
    assert(a==0 && z==1 && cup==0);
    assert(views.findLeader("B","",PLAYED_MIXED)==-1 &&
           views.findLeader("B","ALT_B",PLAYED_AI)==-1 && views.findLabel("Cup","")==-1);
    assert(views.findPair(a,z)==&views.pairs[0] && views.findPair(z,a)==NULL);
    assert(views.findVictory(z,cup,"CIV","SPACE")==&views.victories[0] &&
           !views.findVictory(z,cup,"CIV","CULTURE") && !views.findVictory(a,cup,"CIV","SPACE"));
    SnapshotBuffer saved;
    assert(!encodeSnapshot(k, "OFF", saved) && !saved.data && !saved.size);
    assert(encodeSnapshot(k, state, saved));
    assert(Bytes(saved.data, saved.data + saved.size) == ref);
    assert(!encodeSnapshot(k, "OFF", saved));
    assert(Bytes(saved.data, saved.data + saved.size) == ref);
    assert(encodeSnapshot(k, state, saved));
    assert(Bytes(saved.data, saved.data + saved.size) == ref);
    assert(encodeSnapshot(k, state, b) && b == ref);
    assert(!encodeSnapshot(k, "WINS_ONLY", b) && !encodeSnapshot(k, "OFF", b) && b == ref);
    for (std::size_t i = 0; i < ref.size(); i++)
    {
        assert(!decodeSnapshot(&ref[0], static_cast<int>(i), k, state));
        b = ref; b[i] ^= 1; reject(b, false);
        if (i >= 12) reject(Bytes(ref.begin(), ref.begin()+i));
    }
    b = ref; b[4] = 2; reject(b); // unknown version
    b = ref; b[9] = 'X'; reject(b); // unknown state
    b = ref; b[63] = 128; reject(b); // oversized series length
    b = ref; b.push_back(0); reject(b); // trailing data
    b = ref; SnapshotCodec::putWord(&b[59], 0xffffffffu); reject(b); // negative count
    b = ref; SnapshotCodec::putWord(&b[59], MAX_LABELS+1); reject(b);
    b = ref; SnapshotCodec::putWord(&b[59], MAX_LABELS); reject(b); // insufficient bytes
    assert(encodeSnapshot(k, state, b) && b == ref);
    k.bWinsOnly = true;
    k.victories[0].iGamesEnabled = k.victories[0].iGamesRetired = -1;
    k.labels[0].szSeries.assign(127, 'x');
    assert(!encodeSnapshot(k, "SEEDED", b));
    assert(encodeSnapshot(k, "WINS_ONLY", b));
    Stage copy;
    assert(decode(b, copy, state) && copy.bWinsOnly && state == "WINS_ONLY");
    assert(copy.findVictory(z,cup,"CIV","SPACE")->iWins==2);
    assert(copy.victories[0].iGamesEnabled == -1 && copy.victories[0].iGamesRetired == -1 &&
           copy.victories[0].iWins == 2 && copy.victories[0].iWinsUnverified == 1 &&
           copy.labels[0].szSeries.size() == 127);
    k.labels[0].szSeries += "x";
    assert(!encodeSnapshot(k, state, b));
    const char* states[] = {"", "OFF", "EMPTY", "NO_FILE", "REFUSED", "FAILED"};
    for (int i = 0; i < 6; i++)
    {
        assert(encodeSnapshot(Stage(), states[i], b));
        assert(decode(b, copy, state) && state == states[i] && copy.leaders.empty() &&
               copy.endings.empty() && copy.pairs.empty() && copy.victories.empty() &&
               copy.labels.empty() && !copy.bWinsOnly);
    }
    // Structural limits in isolation. Placeholder keys need not be semantically valid here.
    Stage limit;
    limit.labels.resize(MAX_LABELS);
    limit.leaders.resize(MAX_LEADERS);
    limit.pairs.resize(MAX_PAIRS);
    limit.victories.resize(MAX_VICTORIES);
    limit.endings.resize(MAX_ENDINGS);
    assert(encodeSnapshot(limit, "SEEDED", b) && decode(b, copy, state));
    assert(copy.victories.size() == MAX_VICTORIES && copy.pairs.size() == MAX_PAIRS);
    limit.victories.push_back(Victory());
    assert(!encodeSnapshot(limit, "SEEDED", b));
    limit.victories.pop_back();
    for (std::size_t i = 0; i < limit.victories.size(); i++)
        limit.victories[i].szCivKey.assign(127, 'x');
    for (std::size_t i = 0; i < limit.victories.size(); i++)
        limit.victories[i].szVictoryKey.assign(127, 'y');
    assert(!encodeSnapshot(limit, "SEEDED", b));
    std::cout << "Seed snapshot v1: independent bytes, all states, bounds, damage and exact round trips passed\n";
}
'''


def sample():
    def numbers(*values):
        return struct.pack('<%di' % len(values), *values)

    def row(*values):
        buf = bytearray()
        for v in values:
            n = (v << 1) ^ (v >> 31)
            while n >= 128:
                buf.append(128 | (n & 127))
                n >>= 7
            buf.append(n)
        return bytes(buf)

    def text(value):
        data = value.encode('utf8')
        return bytes([len(data)]) + data

    body = b'CvSH' + numbers(1) + text('SEEDED')
    body += numbers(-1, 10, 100, 90, 84, 2, 3, 5, 9, 1, 6)
    body += numbers(1) + text('Cup') + text('é')
    body += numbers(2) + text('A') + text('') + row(0, *range(24))
    body += text('B') + text('ALT_B') + row(2, *range(32, 56))
    values = list(range(80, 97))
    values[7], values[9] = -(2**31), 2**31-1
    body += numbers(1) + row(0, 1, *values)
    body += numbers(1) + row(1, 0) + text('CIV') + text('SPACE') + row(8, 4, 2, 1)
    body += numbers(1) + text('VICTORY') + row(84)
    result = 2166136261
    for byte in body:
        result = ((result ^ byte) * 16777619) & 0xffffffff
    return body + struct.pack('<I', result)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='seed-wire-') as folder:
        d = Path(folder)
        (d/'test.cpp').write_text(CPP)
        (d/'sample.bin').write_bytes(sample())
        flags = ['-std=c++03', '-fno-exceptions', '-pedantic-errors', '-Wall', '-Wextra', '-O1']
        if os.environ.get('SQLITE_TEST_SANITIZE'):
            flags += ['-fsanitize=address,undefined', '-fno-sanitize-recover=undefined']
        subprocess.run([os.environ.get('CXX', 'g++')] + flags + ['-I', str(ROOT/'CvGameCoreDLL'),
                       str(d/'test.cpp'), '-o', str(d/'test')], check=True)
        subprocess.run([str(d/'test'), str(d/'sample.bin')], check=True)
