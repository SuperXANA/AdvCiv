# SQL commands over the net message system (draft)

XANA: 2026-12-14. A code draft that shows how a SQLite write can be sent
through `CvMessageData` / `CvMessageControl` so that every player's database
receives the same write.

For new multiplayer work, see the [two-PC LAN measurements](#lan-message-capacity).
The largest verified DLL message body was **4,078 bytes**, including all
fields written by the DLL.

<!-- XANA: 01-02-2027 Network games (Claude) -->
**Since January 2, 2027, LAN games use this message.** The host registers the
game with `SQLCOMMAND_GAME_REGISTER` and sends its labels with
`SQLCOMMAND_SETTINGS_SET_LABELS`. These two of the 40 commands may travel; the
history of past games has a message of its own. See
[Loop Memory in network games](SQLiteMultiplayer.md). Where the paragraphs
below say that only single-player games have a database, that nothing is sent,
or that no command may travel, they describe earlier builds. Real delivery
between two PCs is still untested.
<!-- XANA: 01-02-2027 Network games (Claude) -->

<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->
Update of 2026-12-16: single-player games now have a database, in memory and
in the savegame ([SQLiteGameDatabase.md](SQLiteGameDatabase.md)). Its three
commands are issued by the game itself and may not travel. The three example
commands, their two tables and their Python entry points are compiled only
where `SQL_EXAMPLE_COMMANDS` is defined, which the host tests do and the DLL
does not. So in the DLL nothing sends a `CvNetSQLCommand` at present, and
one that arrived anyway would be refused by `CvNetSQLCommand::Execute` with an
assertion, since none of the DLL's commands is a network command. The message
class and `sendSQLCommand` stay in place for a later round, and only
`tests/test_sqlite_net_command.py` exercises the round trip.
<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
Since December 21, 2026 (Build A) the game has 22 commands of its own, not
three ([SQLiteGameDatabase.md](SQLiteGameDatabase.md#round-2-stage-2-the-archive-file-build-a-and-build-b)).
Still none of them may travel, and the DLL still sends no `CvNetSQLCommand`.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

<!-- XANA: 12-23-2026 Build B, steps B4 to B9 (Claude) -->
Since December 23, 2026 (Build B) there are 36: fourteen more write the
seed of a new game
([SQLiteGameDatabase.md](SQLiteGameDatabase.md#the-seeds-rows-are-judged-and-written-as-a-whole-build-b-step-b5)).
None of them may travel either.
<!-- XANA: 12-23-2026 Build B, steps B4 to B9 (Claude) -->

## The idea in one paragraph

No SQL text is sent, and no Base64. A write is described by a `CvSQLCommand`:
an **opcode** (`SQLCommandTypes`) plus the **values** of its named parameters.
The opcode is an index into a table in `CvSQLCommand.cpp`. A table row holds
the statement-cache key, the SQL text and the list of named parameters. Every
player runs the same DLL, hence the same table, so "opcode N with values
2, 47, 131, 'text'" is the same `INSERT` everywhere. On the receiving machine
the opcode selects key and SQL, a `SQLiteStatement` is taken from the cache in
`CvDatabaseManager` as usual, and the values are bound by name
(`:iLeaderID` gets 47).

## Round trip of one message

```
 Machine A (the player clicks)                       Machine B, C, ...
 -----------------------------                       -----------------
 SQLLeaderNoteData().send(eLeader, "text")
   builds CvSQLCommand(opcode, values)
 CvMessageControl::sendSQLCommand(kCommand)
   gDLL->sendMessageData(new CvNetSQLCommand)
 EXE: CvNetSQLCommand::PutInBuffer  -> bytes ------> EXE receives the bytes
      (A writes NOTHING here)
 EXE hands the same bytes back to A as well
 EXE: CvMessageData::createMessage(type)             same three calls,
      CvNetSQLCommand::SetFromBuffer                 same order,
      CvNetSQLCommand::Execute                       on every machine
        CvSQLCommand::execute
          table row -> SQLiteStatement(key, SQL)
          bind values by name, exec
```

The sender does not write when it sends. It waits for its own message and
writes in `Execute`, like everyone else. That is why nobody writes twice, and
it is how the stock messages work: `CvNetPushOrder`, for example, changes the
build queue only in its `Execute`.

## Which code does what

| Piece | File | Role |
|---|---|---|
| `SQLCommandTypes`, `CvSQLCommand` | `CvSQLCommand.h/.cpp` | Opcodes, the command table, validation, execution, wire format |
| `GAMEMESSAGE_SQL_COMMAND` | `CvEnums.h` | Message type id, appended at the end of the enum as AdvCiv did for its own messages |
| `CvNetSQLCommand` | `CvMessageData.h/.cpp` | The message: sender + command. `createMessage` knows the new id |
| `sendSQLCommand` | `CvMessageControl.h/.cpp` | The only place that sends the message |
| `SQLLeaderNoteData`, `SQLWarHistoryData` | `CvSQLStructs.h/.cpp` | Example structs: one sends, one writes directly (host tests only, `SQL_EXAMPLE_COMMANDS`) |
| `sendSQLLeaderNote`, `sendSQLLeaderNoteClear` | `CyMessageControl*` | Example entry points for Python screens (host tests only, `SQL_EXAMPLE_COMMANDS`) |
| `getNumCommandsExecuted`, `getCommandDigest` | `CvDatabaseManager.h/.cpp` | Counter and running hash of the executed commands |

## The rule that keeps the databases identical

Ask of every write: **does this line of code run on one machine or on all?**

- **All machines** (turn processing, AI, combat, events, the `Execute` of any
  net message): call `kCommand.execute()`. Every machine does the write by
  itself. Example: `SQLWarHistoryData::record`.
- **One machine** (anything that starts with a player's mouse or keyboard:
  widgets, popups, Python screens): call
  `CvMessageControl::getInstance().sendSQLCommand(kCommand)`. Example:
  `SQLLeaderNoteData::send`.

Getting it wrong, both ways:

There is one exception since January 2, 2027. The host of a network game sends
from code that all machines run (`CvGame::updateNetworkGame`), behind a flag
that says which machine this is. Such a flag may decide what a machine sends
and nothing else ([rules](SQLiteMultiplayer.md#rules-for-code-in-network-games)).

- `execute()` from UI code writes on that one machine only.
- `sendSQLCommand` from code that all machines run makes every machine with
  a player at it send its own copy, so each database gets the row once per
  copy. (A command that the table does not offer to the network is refused
  outright.) AdvCiv's own
  `CvNetFPTest` is sent from every machine (`CvGame::updateTestEndTurn`) and
  has to guard against the copies with a done-flag in the receiving function
  (`CvGame::doFPCheck`).

Most of what the design notes plan to record (who attacked whom, events,
AI memory) comes from code that all machines run. Those writes need no
message at all. The message is for the smaller group of writes that begin
with one player's input.

Reading needs no message either. But a result that game rules or the AI use
must be read in code that all machines run, and a query that can return
several rows needs an `ORDER BY`.

## Adding a command

1. Add an enumerator to `SQLCommandTypes`, just before
   `NUM_SQLCOMMAND_TYPES`.
2. Add the row at the same position of the table in `CvSQLCommand.cpp`: cache
   key, one SQL statement with named parameters, whether it may arrive over
   the network, and the parameters with their types. A missing row does not
   compile.
3. Add a function to a struct in `CvSQLStructs` that builds the command and
   either sends or executes it (see the rule above).
4. Add the tables to
   [`CvGameDatabaseSchema.h`](../CvGameCoreDLL/CvGameDatabaseSchema.h), with
   a new `SQL_SCHEMA_VERSION`, and run `python3 tests/test_sqlite_savegame.py`.
   The test prepares every row of the command table against the schema of
   the DLL and compares the parameter names. (For the example commands, the
   tables are in the same header under `SQL_EXAMPLE_COMMANDS` and in
   `tests/fixtures/sqlite/net_command_example.sql`;
   `tests/test_sqlite_net_command.py` checks that the two agree.)

Values are integers and text. The [current limits](../CvGameCoreDLL/CvSQLCommand.h)
allow up to eight parameters, 127 bytes per text value and 255 text bytes per
command. [`CvNetSQLCommand::PutInBuffer`](../CvGameCoreDLL/CvMessageData.cpp)
writes the sending player. [`CvSQLCommand::write`](../CvGameCoreDLL/CvSQLCommand.cpp)
adds the opcode, parameter count and values. Each parameter costs four bytes
for its type and four for its integer value or text length, plus the text itself.

```text
DLL body bytes = 12 + 8 × parameter count + total UTF-8 text bytes
Declared upper bound = 12 + 8 × 8 + 255 = 331 bytes
```

The [LAN measurements](#lan-message-capacity) leave these command limits
unchanged. Two commands are allowed over the network since January 2, 2027
([the messages](SQLiteMultiplayer.md#the-messages)).

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
Text is well-formed UTF-8 without a NUL since December 21, 2026; until then
it had to be 7-bit ASCII. The two limits count bytes, not characters, and a
command has at most two text values, so that the total can never be what
refuses a text; `tests/test_sqlite_net_command.py` holds that for every row
of the table. A command also has at most eight values. Anything else is
refused on the sender's side (`sendSQLCommand` returns false) and again by
every receiver. The game's own strings are not UTF-8 as they stand: a wide
string goes through `CvSQLCommand::utf8FromWide`, a narrow string other
than a type key through `CvSQLCommand::asciiFromNarrow`. See "Text and the
database encoding" below for the reason of the old rule, and
[UTF-8 text in commands](SQLiteGameDatabase.md#utf-8-text-in-commands-build-a-step-a4)
for the new one.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

## What the draft checks on receipt

Data from another machine is not trusted. `CvSQLCommand::read` bounds every
count and length before using it. `CvNetSQLCommand::Execute` then runs the
command only if the opcode exists, the number and types of the values are
those of the table row, every text is well-formed UTF-8 without a NUL and
within the size limits (in bytes), and
the row is marked as a network command. `SQLCOMMAND_WAR_DECLARED` (an example
of the host tests) is not, and neither is any of the game's own commands, so a
modified client cannot make the other machines record wars or participants. Because only opcodes
travel, a client cannot make the others run SQL of its own choosing
(`ATTACH`, `DROP`, a `PRAGMA`). The player id in the message is stated by the
sender, as in every Civ4 message; it is range-checked but not proof of who
sent it.

## What this does not solve

The message keeps the *writes of a session* identical. It cannot make
databases identical that started out different.

<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->
Three of the points that stood here are settled for single player by
[SQLiteGameDatabase.md](SQLiteGameDatabase.md): every game starts with an
empty database in memory instead of a file with a past, the database is in
the savegame, and two game instances on one PC no longer share a file.
<!-- XANA: 01-02-2027 Network games (Claude) -->
All five points below are taken up by the build of January 2, 2027
([Loop Memory in network games](SQLiteMultiplayer.md)): the host makes the
game ID and sends its history as one encoded block, not as rows, and a machine
without a database gets the history all the same. The delivery between two
PCs and a player who joins a running game are still to be seen.
<!-- XANA: 01-02-2027 Network games (Claude) -->

What remained before network games could have a database:

- **Delivery of SQL commands.** The [LAN test](#lan-message-capacity)
  verified a diagnostic message. Delivery order and database effects of
  actual `CvNetSQLCommand` messages still need testing in a network game.
- **Game identity.** The game ID is made on the local machine today. In a
  network game the host has to make it and send it.
- **History from earlier games.** Rows from the cross-save file differ
  between players. They have to come from one authority: the host sends its
  rows as commands at the start of the game.
- **A machine can be without a database.** `DB.isValid()` is local. A
  machine whose image was refused when loading executes nothing.
- **Joining players.** Whether a player who joins a running game receives
  the game through `CvGame::write` and `CvGame::read`, and with it the
  image, has not been observed.
<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->

### Text and the database encoding

This concerns every text bind of the wrappers, not only commands.

<!-- XANA: 12-16-2026 UTF-8 database connection (Claude) -->
**Since December 16, 2026, `SQLiteConnection::open` uses `sqlite3_open_v2`,
and a database that it creates stores text as UTF-8.** `SQLiteStatement`
binds and reads text as UTF-8 as well, so SQLite stores the bytes it is
given: each of the 255 non-NUL byte values comes back unchanged
(`tests/test_sqlite_wrappers.py`, and E8 in
[SQLiteSerialization.md](SQLiteSerialization.md#utf-8-connection-december-16-2026)).

Until then the connection used `sqlite3_open16`, and a database created that
way stores text as UTF-16. SQLite then converts on the way in and replaces
every byte sequence that is not valid UTF-8. The game's narrow strings are
not UTF-8: an accented character is a single byte above 127. In the original
3.7.5 test, the eight bytes `caf\xE9 \xFC x` came back as twelve different
bytes, and two notes that differ only in such a byte came back identical.
The result was the same on every machine, so it was not a desync, but it was
not what was stored. Hence the ASCII rule for command text.

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
The rule ended on December 21, 2026 (Build A, step A4). What was left
before it could go, and what became of each point:

- `CvSQLCommand::isValid` refused non-ASCII text, and
  `tests/test_sqlite_net_command.py` asserted that it did. Both changed
  together: `isValid` asks `CvSQLCommand::isWellFormedUTF8`, and the test
  sends text of two, three and four bytes a character, expects it back byte
  for byte with the same digest on another machine, and expects 22 kinds of
  ill-formed text to be refused.
- The encoding of a database is fixed when its first table is created. A
  file that an older DLL created stays UTF-16 when the new connection opens
  it. The game's own database is in memory, and an image whose header does
  not say UTF-8 is refused. The archive file, which the game writes since
  Build A, is created as UTF-8; a file in its place that says UTF-16 is
  left alone (the reason `UTF-16`).
- The bytes are stored as they are, without a meaning. A text in the game's
  ANSI code page is not valid UTF-8: a database browser will not show an
  accented letter as that letter, and `length`, `upper` and `LIKE` do not
  treat it as one. So the game's text is converted before it is bound: a
  wide string to UTF-8 (`utf8FromWide`), and a narrow string that is no
  type key to printable ASCII (`asciiFromNarrow`), because no host test can
  run a conversion from the ANSI code page. `isValid` accepts exactly
  well-formed UTF-8: no overlong forms, no surrogates, nothing above
  U+10FFFF. (U+FFFE and U+FFFF are well-formed and pass; a UTF-8 database
  converts nothing.) Nothing is converted back after reading: no code of
  the DLL reads a display name.
<!-- XANA: 12-21-2026 Build A as built (Claude) -->
<!-- XANA: 12-16-2026 UTF-8 database connection (Claude) -->

### Detecting a divergence

<!-- XANA: 01-02-2027 Network games (Claude) -->
In network games every PC sends its command count, its digest and a hash of
its history once, and the log compares them
([receipts](SQLiteMultiplayer.md#the-messages)). The digest must **not** go
into `calculateSyncChecksum`, as proposed below: the records have the leaders'
names in the language of each PC, so the digests of a healthy game can differ.
<!-- XANA: 01-02-2027 Network games (Claude) -->

`DB.getNumCommandsExecuted()` and `DB.getCommandDigest()` change with every
executed command, including failed ones. Two machines that executed the same
commands in the same order with the same outcomes report the same numbers.
The draft does **not** add them to `CvGame::calculateSyncChecksum`. Doing so
is one line,

```cpp
iValue += static_cast<int>(DB.getCommandDigest());
```

but the two numbers must be written to and read from the savegame first.
Otherwise a player who joins mid-game starts at zero while the others do not,
and the game reports out-of-sync for as long as it runs.
<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->
Since 2026-12-16 `CvDatabaseManager::saveImage` writes them beside the image,
and `loadImage` puts them back. That happens only together with an image,
which only single-player games have: the section of a network game carries
none, so the sentence above about joining players still applies until network
games save an image (Round 3 of [SQLiteGameDatabase.md](SQLiteGameDatabase.md)).
<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->

## Message delivery: what is known and from where

- Every machine, the sender included, executes a sent message once. The DLL
  shows this: no stock sender applies its change locally.
- Messages are executed at the same point of the game on all machines. This is
  the EXE's doing and cannot be read from the DLL. The stock messages depend
  on it (a move order resolves combat with the synchronized random number
  generator inside `Execute`), and so does this draft.
- Messages are not delivered before `CvGame` has taken over game setup (see
  the advc.190c comments in `CvGame::setInitialItems` and
  `CvInitCore::reRandomizeCivsAndLeaders`).
- When the EXE executes a sent message, relative to the return of
  `sendSQLCommand`, cannot be read from the DLL either, also not for single
  player. Code that sends must not assume that the row exists on return.

## Verification

### LAN message capacity

**The largest verified DLL message body was 4,078 bytes.**
For new SQLite transfers, aim for **4,000 bytes per body** including all
metadata. This leaves 78 bytes of headroom. Split larger transfers into
bounded chunks and verify the complete transfer before applying it.

Two PCs ran Beyond the Sword over a LAN using the `CvNetExeBufferTest`
diagnostic from [Buildkite #74](https://buildkite.com/xana/advciv/builds/74)
([test source at `3f70a63`](https://github.com/SuperXANA/AdvCiv/blob/3f70a638b5a21521a158c52e2ce054f470d912f1/CvGameCoreDLL/CvMessageData.cpp#L1361-L1457)).
Each PC hosted one session. Player 0 sent every message from the host.

| Session | Host and sender | Remote client | Body sizes verified on both PCs in order (bytes) |
| --- | --- | --- | --- |
| 1 | CIV4-TEST-SYS | CIV4-TEST-SYS2 | 320, 330, 340, 680, 690, 700, 1400, 2800, 2810, 2820, 2830, 2840, 2850, 4078 |
| 2 | CIV4-TEST-SYS2 | CIV4-TEST-SYS | 320, 640, 1280, 2560, 4078 |

Both PCs checked every payload byte on all 19 sends, giving 38 successful
executions across 17 distinct sizes. Both logs in each session showed the
same final `EXECUTE` entry.

```text
EXECUTE OK player=0 bytes=4078 payload=4066 next=0
```

| Observation | Meaning for the DLL |
| --- | --- |
| `GetPosition() == 18` on entry | The stream cursor was already 18 bytes into the stream before the DLL processed its body. |
| `GetSizeLeft() == 4078` on entry | Both reads and writes reported the same space for every size, including 320 bytes. The value cannot identify the incoming body length. |
| `WROTE bytes=4078` and matching reads | The cursor advanced by 4,078 bytes to position 4,096. This supports a 4 KiB stream boundary. |
| `payload=4066` | The diagnostic used 12 bytes for three 32-bit fields (sender, body size and limit). Other message formats must account for their own fields. |

The sender derived `limit` from its stream's `left` and included it in the
message. The receiver measured its own `left` independently. In both sessions
the values agreed. The diagnostic sampled `GetSizeLeft()` only at entry.
Use the change in `GetPosition()` to check how many bytes a read or write
consumed. Validate declared lengths against the message format and available
space before allocating or reading.

The diagnostic capped the final doubling at 4,078 bytes. On the next click,
`STOP limit reached` came from the DLL before it called the EXE. The runs
leave behavior above 4,078 bytes and client-initiated sends untested.
They exercised no SQL commands or multiplayer database writes.

### SQLite 3.55.0 · December 15, 2026

[Buildkite #33](SQLite-3.55.0-Buildkite-33.md) passed in Debug and Release on MSVC 7.1.
Both jobs ran the standalone SQLite checker and linked the SQL command and
message objects into the DLL. See the [build guide](SQLiteBuildIntegration.md)
for the native project and compatibility fixes.

The separate Linux tests passed with the 87-file SQLite build. Run
[`python3 tests/test_sqlite_net_command.py`](../tests/test_sqlite_net_command.py)
from the repository root to exercise the message round trip with a stand-in for
the Civ4 executable. The [persistence tests](../tests/test_sqlite_persistence.py)
use a fixture. The DLL has been loaded in Civ4 since
([four runs](SQLiteGameDatabase.md#fourth-run-in-the-game-reported-december-22-2026)), in
single-player games, which send no such message. Checking actual delivery
of `CvNetSQLCommand` between two game clients remains open.

<!-- XANA: 12-21-2026 Build A as built (Claude) -->
Since December 21, 2026 the net-command test also covers UTF-8 text in
commands (see "Adding a command" above). That code is tested on the host
and compiles with MSVC 7.1
([Buildkite #47](SQLiteGameDatabase.md#msvc-71-buildkite-47)). In the game
it has carried ASCII names and keys so far
([fourth run](SQLiteGameDatabase.md#fourth-run-in-the-game-reported-december-22-2026)).
<!-- XANA: 12-21-2026 Build A as built (Claude) -->

### Historical SQLite 3.7.5 draft results

| Evidence | What it establishes |
|---|---|
| `python3 tests/test_sqlite_net_command.py` (also with `SQLITE_TEST_SANITIZE=1`) | The production `CvSQLCommand`, `CvSQLStructs`, `CvNetSQLCommand` and `sendSQLCommand` code, compiled as C++03 with GCC against the bundled SQLite 3.7.5 and Civ stubs. A stand-in for the EXE serializes, re-creates and executes the message. Covers: table rows against the fixture schema; round trip; replay of the same bytes on a fresh database giving the same rows and digest; a different order, a one-sided write or a different value changing the digest; malformed, truncated and oversized input; local-only opcodes; text with SQL in it; all 127 ASCII codes in a text of the maximum length; refusal of non-ASCII text; a missing database; a statement that fails when it runs. Six deliberate breakages of `CvSQLCommand.cpp` each made the test fail. |
| The other tests in `tests/` | Still pass; the wrappers changed only by the digest counter in `CvDatabaseManager`. |
| MSVC 7.1 build | [Buildkite build #26](https://buildkite.com/xana/advciv/builds/26) passed on 2026-12-14 for commit `24c3c504ed` (feature `04aae9ef02`), Release and Debug. Compiler `_MSC_VER` 1310. `JustErrors.log` and `JustWarnings.log` are empty in both configurations (the project compiles with `/W4 /WX`), and `source-hashes.diff` is empty. `Build.log` lists `CvSQLCommand.cpp` among the compiled sources, and the link line carries `CvSQLCommand.obj` and `sqlite\sqlite3.lib`. This shows that the code compiles and links with VC++ 2003. It says nothing about behaviour in a game. |
| Two machines in a real game | Not done in that draft (see [the checklist](SQLiteMultiplayer.md#checklist-for-two-pcs)). Delivery order, timing and the message size limit of the real EXE are untested for this message. |

## Building this branch

`.buildkite` is the `dll-build` template (4cc3b9f4bd) with two changes taken
from this branch's retired GitHub workflow, because the template builds
`AdvCiv.vcxproj`, which does not link SQLite:

- `vm.sh` also sends `Project/AISurvivorSQLite.vcxproj` to the builder.
- `compile.ps1` builds that project and first probes the C compiler and the
  deployment guard.

`WORKFLOW_COMMIT_SHA` in `pins.env` therefore names the commit of this branch
that added the variant, not a `dll-build` commit. The source manifest check
covers the root sources only, as in the template; the old workflow also
hashed the `sqlite` directory on the builder, and that part was not carried
over. `.github/workflows/auto-dll-build.yml` is removed on this branch so
that a push starts one build.

To build a later commit: commit the source change, set `FEATURE_COMMIT_SHA`
to it in a commit that changes only `pins.env`, and push without a
skip-ci marker in the last commit message.
