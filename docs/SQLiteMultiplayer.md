# Loop Memory in network games

January 2, 2027 · `SQLiteMultiplayerNetSupport-ClaudeAI` · Built on
`SQLiteGameMemoryRecall-ChatGPT` at `aaaeee3`

Since this build a LAN game has the in-memory database on every PC, and the
AI of a LAN game remembers past games: **the host's**. Luna can hold Sombra's
old conquest against him with a friend at the other PC, and both PCs compute
the same grudge.

**Not tested in a network game yet.** Two simulated PCs pass on the host test
machine ([tests](#host-tests)). The [checklist for two PCs](#checklist-for-two-pcs)
says how to run the first real test and what to send back.

## What happens in a new LAN game

| When | On the host | On every PC, the host included |
| --- | --- | --- |
| `CvGame::init` | notes that its own network ID is 0 | opens an empty database |
| End of the setup | | logs `not registered yet: the host of the network game does that` |
| First updates | settles who the host is | logs it: `network game: this PC is the host` or `another PC is the host` |
| Fifth update | sends the registration: its game ID, the ruleset key, the start turn | game row, participants, settings, contacts |
| When that has come back | sends the labels of its XML | writes the labels |
| When those have come back | reads its archive file and sends the history in parts of up to 3,976 bytes | collects the parts; the last one makes them the game's history, and the attitudes are worked out anew |
| Next update | | sends a receipt, and compares everybody's receipt with its own |

Every step waits until the message of the one before has been executed on
the host. The whole takes about a dozen updates plus one for each part. The
code is in [`CvGameNetwork.cpp`](../CvGameCoreDLL/CvGameNetwork.cpp).

- **The history does not go into the database.** It lives in `CvGame`
  (`getLoopHistory`) and in the savegame behind the database, as in single
  player ([Shared Loop history](SQLiteGameHistory.md)).
- **The host uses nothing before the others have it.** It reads the file into
  a history of its own, sends the bytes, and takes them back with everybody
  else. Until then no AI on any PC remembers anything.
- **Nobody but the host looks for an archive file.**
- **A host without past games says so.** The states `OFF`, `NO_FILE`, `EMPTY`
  and `REFUSED` travel like a history, so the others know that nothing is
  missing.
- **A PC without a database remembers the same.** It only has no records.
- **No network game goes into the archive file in this build.** At the end the
  log says `not archived: a network game`. The first LAN games are tests and
  should not become part of anybody's past.

LAN, direct IP and internet games use the same three game types. Pitboss,
hotseat and PBEM games have no database.

## Who is the host

The idea is XANA's: the PC whose network ID is 0. Two LAN sessions bear it
out. In the EXE's `network-2056.txt`, the hosting PC has `Our AppID = 0` and
the other PC `Our AppID = 1`, and neither changes until turn 2, where the
logs end.

The ID must be **this PC's own** (`gDLL->GetLocalNetworkID()`, which the DLL
had never asked for). The ID of player 0 is 0 on *every* PC. The active
player's ID has to be 0 as well, or nobody is taken for the host: the game then
runs without a history on all PCs.

`CvInitCore::noteLocalHost` keeps the answer in `m_bLocalHost`. `CvGame::init`
asks first of all. The updates ask again until the answer is clear, because
nothing in the DLL shows that the EXE knows the player by then, and because a
loaded game does not pass through `init`. After 100 updates without a clear
answer there is no host, and the log says so.

**Why `CvGame::setActivePlayer` changed no IDs:** the swap there runs only in
hotseat and PBEM games and when it is forced. In a network game the EXE
alone gives the IDs.

**Open:** XANA has seen the network ID in the DLL change from turn to turn.
Nothing in the code explains that. The lines `net probe:` in `sqlite.log` show
the numbers on the first five turns and whenever one of them changes.

## Rules for code in network games

Anything that the PCs compute must come out the same on all of them, and each
PC has a few things of its own: whether it is the host, its XML, its files,
its clock, its language, and whether its database is there.

- `isLocalHost` decides what a PC sends, and nothing else. The functions that
  `Execute` calls never ask for it.
- Everybody takes the host's messages on the first turn only, once each, from a
  person, and from the sender of the first one on. A second PC that takes
  itself for the host changes nothing.
- The history is accepted or refused from its bytes alone. A bad transfer gives
  `REFUSED` on every PC: all or nothing.
- `CvTeam::declareWar` does not ask UWAI what a war is worth. The record of
  such a war has no utilities. (`isRecordingHistory` asks for the local
  database, and with a diplomacy screen open the evaluator answers from a
  cache of this PC.)
- A savegame of a network game keeps its attitudes when it is loaded. In
  single player they are worked out anew. A PC that did so while the others
  play on would be out of sync.
- No number of a database goes into `CvGame::calculateSyncChecksum`. Records
  can differ in a game that is well: they have the leaders' names in the
  language of the PC.

## The messages

| Message | Sent by | Body |
| --- | --- | --- |
| `CvNetSQLCommand` with `SQLCOMMAND_GAME_REGISTER` | host, once | sender, game ID, ruleset key, start turn |
| `CvNetSQLCommand` with `SQLCOMMAND_SETTINGS_SET_LABELS` | host, once | sender, series, season, whether UWAI plans the wars |
| `CvNetLoopHistory` | host, 1 to 66 times | sender, sync seed, hash and size of the whole, number of the part, its size, up to 3,976 bytes |
| `CvNetLoopReceipt` | every PC, once | sender, both random seeds, hash and size of the history, commands and digest of the database |

No body is longer than 4,000 bytes; 4,078 are
[measured](SQLiteNetMessage.md#lan-message-capacity). A history may have
256 KiB. 49 leaders with 712 pairs take about 20 KB, six parts. If it is
larger, it goes without its table of victories, which no code of the DLL
reads yet; if that does not help, not at all.

## Checklist for two PCs

Both PCs need the same Debug DLL, XML and Python.

1. On both, set `SQL_DEBUG_EXPORT` and `SQL_DEBUG_SETUP_TRACE` to 1 in
   `Assets/XML/GlobalDefines_advc.xml`, and `LoggingEnabled = 1` in
   `CivilizationIV.ini`.
2. **Use leaders who remember.** In this branch's XML only Gandhi and
   Alexander do. In MLPCiv, `LEADER_DEFAULTS` gives every leader 100 percent.
   Check the same four `iLoop…` values on both PCs.
3. Use two PCs, not two copies of the game on one: those would share the
   archive file, and a guest that wrongly reads a file would look right.
4. Host from the PC whose archive has a known defeat. Give the victor of that
   game to a person and the loser to the AI. Use the labels (series and season)
   of that game on the host; the guest's do not matter.
5. Play about ten turns and meet that leader. Hover over its name on both PCs.
6. Save, load it as a network game, and compare again.
7. Swap hosts and repeat.
8. Send `sqlite.log`, `network-2056.txt` and `CvGameDebug.sqlite` from **both**
   PCs, and say on which one you saw what.

What to look for in `sqlite.log`:

| Line | Expected |
| --- | --- |
| `network game: this PC is the host` | on exactly one PC |
| `net probe: … local ID …` | 0 on the host, 1 on the other, on every turn |
| `net probe: closeInactiveSlots …` | on the host only, if a comment in the code is right |
| `game registered: <16 digits>, by the host (player 0)` | the same ID on both |
| `network game: history SEEDED, … hash … slices … to …` | the same line on both |
| `net receipt of player 0` and `of player 1` | `history MATCH` and `seeds MATCH` in all four lines |
| `… records MATCH` | with the same language on both; `differ` otherwise |
| `LoopMemory network … result=-1` | the same lines on both |
| `seed: …` and `thread` | `seed:` on the host only; one thread number throughout |

Anything with `ignored`, `MISMATCH`, `REFUSED`, `not back after` or `the host
sends no more` is worth a look, and so is an out-of-sync message in the game.

If an assertion dialog comes up, choose *Ignore* and not *Stop*: *Stop* ends AI
Auto Play on that PC only.

Not for the first test: a single-player savegame with *New Random Seed* that
is opened as a LAN game. Each PC then draws from its own clock, and the game
goes out of sync, with or without Loop Memory.

## Known gaps

- **The AI remembers leaders, not people.** A friend who plays Sombra gets the
  reputation that the host's past Sombras have earned.
- **The initial autosave is from before the registration.** If it is loaded as
  a LAN game, the host sends everything again, as it is still the first turn.
  Loaded in single player, the game stays without records and without a
  history.
- **A game that is saved during the transfer and loaded after the first turn**
  has no history.
- **A player who joins while the game runs** has not been looked at. On the
  first turn, during the transfer, such a player would miss the parts before.
- **If the host leaves during the transfer,** nobody goes on with it.
- **A network game that is played on in single player** is archived at its end,
  with its people as participants.
- **Wars in the first second** are on record as wars that the game found when
  it was registered.
- **A player with a tampered DLL** could send first and choose the history. It
  would still be the same on all PCs.
- **`sqlite.log` tells what a player should not know** (personalities, contacts
  of others, wars). So does every other log of a debug build.
- **AdvCiv's cache of war evaluations** (`WarEvaluator`, 16 entries) belongs to
  one PC and is not always emptied when `clearCache` is called. That is older
  than Loop Memory, and it can put a network game out of sync while a trade
  screen is open. This build calls the function when the history arrives and
  leaves the cache as it is.

Unknown until the test: when the EXE delivers these messages, how it takes
several large ones in a row, and on which thread it executes them.

## Host tests

`python3 tests/test_sqlite_multiplayer.py` compiles `CvGameNetwork.cpp` as it is
and plays two and three PCs, each with an archive file, XML, language, clock
and database of its own, over a network with delays of 0 to 6 updates.

- Both PCs end up with the host's history, byte for byte and at the same
  update, and the guest's file is never looked for.
- Lost, repeated, swapped, damaged, cut, oversized and foreign parts; two
  hosts; a PC without a database; savegames from every stage; a turn that ends
  in between.
- Text rules keep what one PC knows out of the functions that all PCs run.

The real EXE is not part of it.
