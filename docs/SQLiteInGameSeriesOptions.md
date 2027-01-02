# Series, Season and Match typed in the game

<!-- XANA: 01-01-2027 Game labels typed in the game (Claude) -->
January 1, 2027 · SQLiteInGameSeriesOptions-ClaudeAI · Built on
SQLiteGameMemoryRecall-ChatGPT at `7b827754cd37c210c83b0bee12a73753178e80d8`.

**Round 1 is built, tested on the host, compiled with MSVC 7.1
([Buildkite #75](#msvc-71-buildkite-75)) and has run in the game
([first run](#first-run-in-the-game-reported-january-2-2027)).** Round 1 of
two: the labels of a single-player game can be typed on a new tab of the
Options screen before the game starts. The XML entries stay as the
defaults. A game that takes labels which were typed and applied has been
seen too (the second report of that day).

**Round 2 is built and tested on the host (January 2, 2027). Not compiled
with MSVC 7.1 yet and not run in the game.** The labels of the running
game can be changed in its popup "Game Details" until its first turn ends
or two teams meet: [round 2](#round-2-the-labels-in-game-details).

| | |
| --- | --- |
| What is typed | Series, Season, a new third label **Match**, and the scope of the seed (SEASON, SERIES, ALL) |
| Where | Main menu, Options, tab "Game Labels" |
| Which game takes it | The next new single-player game, once. After that the XML values apply again |
| In the running game (round 2) | Esc menu, "Game Details": the same four values of this game in four boxes, changeable until its first turn ends or two teams meet |
| What a game says | `game registered (labels: typed)`, `(labels: kept)` or `(labels: XML)` on screen |
| Schema | Per-game 8 (column `GameSettings.szMatch`), archive file 3 (column `Game.szMatch`), 37 commands; save flag 30 and record hash version 2 unchanged |

## How to use it

1. Install the DLL of the pin, and by hand what no build ships: the Python
   files, the text file and the XML entries listed under
   [What to install](#what-to-install).
2. Main menu, Options, "Game Labels". The boxes show the XML values. Type
   the labels, choose the scope, press **Apply**. The boxes then show the
   text as it is stored: a character that is not plain ASCII is a `?`, a
   text is cut at 127 characters, blanks at both ends are gone. The status
   line says that the labels wait, and whether the text was adjusted.
3. Start a single-player game any way you like (Custom Game, Play Now, a
   scenario). It takes the labels and says so. The game after it uses the
   XML values again. **Last used** brings the text that was applied last
   back into the boxes; nothing waits until Apply is pressed again.
4. Inside a running game the tab shows what that game is recorded with,
   read-only, without the three buttons.
5. Round 2: on the first turn of a new game, Esc menu, **Game Details**
   (or Alt+Shift+D). Below the game's name, the password and "Allow Debug
   Tools" stand the Series, the Season and the Match of this game and a
   box with the scope's word (`SEASON`, `SERIES` or `ALL`). Change them
   and press OK: the game says `labels changed` and reads its seed anew.
   This also repairs a forgotten Apply. Once the first turn has ended or
   two teams have met, and in every game that was loaded, the boxes are
   switched off.

An empty box, or the word `NONE`, means no label. Labels are compared
letter for letter: `League` and `league` are two series. **XML defaults**
gives up what is waiting and puts the XML values back into the boxes.

The Match is for whoever reads the archive file, for example `Final` or
`Game 3`. Which past games a new game learns from goes by the Series, the
Season and the scope, never by the Match.

## Rules

| Case | Result |
| --- | --- |
| Nothing applied | Series, Season, Match and scope from the XML, as before |
| Applied, then a new single-player game | The game takes all four values. An empty typed box is "no label" even if the XML has one |
| A box that still shows the XML text when Apply is pressed | Stored as the XML has it, byte for byte: opening the tab and pressing Apply changes no label |
| Applied, then a hotseat, PBEM or network game | Discarded (such a game has no database). The tab says so until the next Apply |
| Applied, then a savegame is loaded | Still waiting: a loaded game never takes typed values |
| Regenerate Map by the player | The game keeps its own recorded labels, Match and scope. Typed values keep waiting for the next new game |
| Regenerate Map in a game without a database or without its settings row | The XML values, and typed values keep waiting |
| Regenerate Map in a game whose seed was refused or never asked for | Its own labels and Match, the scope of the XML |
| The map that the game regenerates by itself during setup | Not a regeneration in this sense: the new game takes the typed values |
| A game that gives up its database before its labels are written (a participant's row or the settings fail) | Typed labels are reported as discarded, not as used |
| Savegame from before the labels existed | The XML values at the time of the load, as before |
| Round 2: Game Details closed with OK, nothing changed | Nothing: no command, no line, no read of the archive file |
| Round 2: a label, the Match or the scope changed while the gate holds | The row gets the new labels and Match, the game's history becomes the seed of the new labels and scope, `labels changed` on screen |
| Round 2: changed, but the first turn has ended, two teams have met, AI Auto Play runs or the game was loaded | Nothing changes; one line in the log. The popup shows the boxes switched off then |
| Round 2: changed, but the archive file cannot be used, or the call is not on the database's thread | Nothing changes; a problem line says why |
| Round 2: a change in a game whose seed was refused when it was set up | It starts from the scope of the XML, which is what the popup shows for such a game |
| Round 2: Regenerate Map after a change | The game keeps the changed values |
| Civ4 is quit | Nothing is remembered: the store lives in memory only |

A game gets all four values from the store or all four from the XML, never
some of each.

## What changes for a game that is set up without the tab

1. **A regenerated game keeps its labels.** It used to read the XML again.
   It now keeps what it was recorded with, whatever the XML says by then.
2. **The registration line on screen names the source:**
   `game registered (labels: XML)`. The line in `sqlite.log` is still
   `game registered`. The screen keeps 90 characters of an event (it kept
   60), so that the longest line with a seed fits.
3. **The per-game database is at schema version 8.** `GameSettings` has a
   column `szMatch`, which is NULL unless `SQL_ARCHIVE_MATCH` is set. A game
   without a Match runs the same commands as before.
4. **The archive file goes to version 3** the first time this DLL writes
   into it: `Game` gets the column `szMatch`.

Nothing else changes: the command count, digest and rows of such a game are
those of the DLL before this branch, apart from the schema version. A
regenerated game differs in three more ways: its screen line says
`(labels: kept)`, `sqlite.log` has one line `labels: kept, ...`, and if its
labels read `NONE` in the XML its digest is another one (the labels command
gets an empty text where it got the word `NONE`). Its command count and
rows are the same.

## Older and newer DLLs

| | |
| --- | --- |
| Savegame of an earlier DLL, loaded by this one | Upgraded by step 8: `szMatch` is NULL. (A savegame from before schema version 3 has no settings: it gets them at that load, with the XML's Match if one is set) |
| Savegame of this DLL, loaded by an earlier one | The database is refused (`refused: version`), as with every earlier step; the game itself loads |
| Archive file of version 2, written to by this DLL | Upgraded to 3 inside the write's transaction |
| Archive file of version 3, used by the DLL of the pin before | Accepted: that DLL names its columns and ignores what a later version added. Its games have no Match |
| Seed reader | Unchanged. The Match is outside the window, the record hash and the check for a changed game |

No shipped schema step was edited. Both steps are appended.

## What BeyondTheGame does, and why this is not a copy

The mod BeyondTheGame (BTG) opens option sub-menus from the multiplayer
staging room. Its Python, XML and DLL sources were read for this branch,
and every finding was checked a second time against the source.

- **Game options, not player options.** `CIV4PlayerOptionInfos.xml` only
  gained `iCategory`, which splits the ordinary Options screen into two
  tabs. `gDLL->sendPlayerOption` plays no part in the sub-menus. The tags
  are on `CIV4GameOptionInfos.xml`.
- **The tags.** A sub-menu lists the options whose `iCategory` is that of
  the clicked head option and whose `iParent` and `iMenuParent` are 0.
  `iMenuParent` only has to be non-zero to open a menu. `iParent` and
  `iChild` are a separate family that opens nothing: hidden child options
  take their parent's value at launch.
- **The click.** Six visible head options with `bDefault` 0 act as push
  buttons. The EXE calls `CvInitCore::setOption(e, true)`; BTG's DLL calls
  Python (`showLobbySubMenu(category, menuParent)`) and stores `false` again.
- **The screen** is a modal `CyGTabCtrl` with check boxes and buttons. No
  lobby screen of BTG has an edit box; its only edit boxes are numeric ones
  in a popup of the running game. BTG never moves text this way.
- **No message from the lobby.** The check boxes write the clicking
  machine's own setup data (the author's comments: "You cannot do MOD NET
  yet!!!", "it cannot work on lobby"). The values are sent again after
  launch, from `CvGame::setInitialItems`, as mod net messages of five
  numbers, and the comments record out-of-sync trouble. AdvCiv's own note
  in `CvGame.cpp` (advc.190c) says the same about early messages.
- **Not in any source:** that the EXE reports each click on the
  single-player Custom Game screen (BTG relies on it in the staging room
  only), and that an edit box takes keys in a tab control that is opened
  over a setup screen.

The one place where edit boxes are known to work before a game is the
stock Options screen, so the labels went there.

**The popups with the leader's name, the civilization and the e-mail
address** ("Your Details", and "Game Details" with the game's name) are
built by this DLL (`CvDLLButtonPopup.cpp`), edit boxes included. They are
known to open in a running game (Esc menu, Alt+D, Alt+Shift+D). Whether a
setup screen ever asks the DLL for them is not in the source; the trace
switch below answers it. The wxPython screens with the SMTP settings belong
to the PitBoss server program, which this mod does not ship.

## How it is built

| Part | Where |
| --- | --- |
| The store: typed, kept, last used, last outcome | `SQLGameLabels` in [`CvSQLStructs`](../CvGameCoreDLL/CvSQLStructs.h) |
| Registration takes the store | `CvGame::registerInDatabase`, `recordSettings`, `seedFromArchive` |
| Regenerate Map keeps | `CvGame::keepGameLabels`, called by `regenerateMap` for the player's regeneration |
| Match | command `SettingsSetMatch`, per-game step 8, archive step 3, `SQL_ARCHIVE_MATCH` |
| Python | `CyGame.applyGameLabels`, `clearGameLabels`, `isGameLabelsPending`, `getGameLabel`, `getGameLabelScope`, `getGameLabelOutcome` |
| The tab | [`CvGameLabelsScreen.py`](../Assets/Python/Screens/CvGameLabelsScreen.py), drawn by `CvOptionsScreen.py`, callbacks in `CvOptionsScreenCallbackInterface.py`, texts in `CIV4GameText_GameLabels.xml` |
| Trace | `CvGame::traceSetup`, switch `SQL_DEBUG_SETUP_TRACE` |
| Round 2: the gate and the change | `CvGame::canRelabelGame`, `relabelGame`, `relabelInDatabase`, `requestSeed`, `getGameLabelScopeShown`, `getGameLabelScopeTyped`; `SQLSettingsData::queryUWAI`; `CvDatabaseManager::isOwnerThread` |
| Round 2: the popup | `CvDLLButtonPopup::launchAdminPopup` and the case `BUTTONPOPUP_ADMIN` of `OnOkClicked`; three more keys in `CIV4GameText_GameLabels.xml` |

**The store** is one object for the process, outside `CvInitCore`: the EXE
resets and copies `CvInitCore` at times that the source does not show, and
a store of its own cannot be lost that way. It holds its texts in fixed
buffers of 128 bytes a label, so it owns no heap memory. It has three
slots. *Typed* is set by Apply and taken once. *Kept* is set by the
player's Regenerate Map and dropped when that game is set up. *Last used*
is a copy of the last Apply and is never taken.

**Every registration attempt of a new game takes the store,** so nothing
typed outlives the next game. Typed labels are discarded, with a line in
the log and a note for the tab, in four places: the game has no database,
the game is not running, the game cannot be registered, or the game gives
up its database before it has written its labels. A game that has its row
already takes nothing, and a load never gets there.

**A box** is stored as printable ASCII of at most 127 bytes without blanks
at its ends. A box that still shows the XML text is stored as the XML has
it.

**The six functions for Python** read and fill the store and read the XML
and the game's records. None writes to the database or the log.
`getGameLabel(iLabel, iSource)` and `getGameLabelScope(iSource)` take a
label (0 Series, 1 Season, 2 Match) and a source:

| Source | Labels | Scope |
| --- | --- | --- |
| 0 | What the XML says, as a game would store it (`NONE` is empty) | The XML's |
| 1 | What waits for the next new game, or else source 0 | The same |
| 2 | What was applied last in this session | -1 if nothing was applied |
| 3 | What the running game is recorded with | What its seed was asked with; -1 if it asked for none, its history was refused or the game is of a kind that has no database (hotseat, PBEM, network) |

`getGameLabelOutcome()` is 0 for nothing to tell, 1 typed labels used,
2 kept labels used, 3 to 5 discarded (no database, not running, not
registered).

**In `sqlite.log`** a game that takes typed or kept values has one line,
`labels: typed, 6|2|5 bytes, scope SERIES`, and each discard has one,
`labels discarded: this game has no database` (or `the game is not
running`, `the game could not be registered`). The lines have the source
and the lengths, never the text. A game on the XML values logs nothing new.

**The tab** is the fifth of the stock Options screen. It is attached only
if its module can be imported, the DLL has the functions and the callback
file has the tab's callbacks, and it is drawn last; a fault leaves it out
and the four stock tabs as they are, with the reason in `PythonDbg.log`.
It can be edited exactly when `CyInterface().isInMainMenu()`. A button
whose work fails clears what is waiting, so that the status line ("Failed.
Nothing is waiting") is true, and shows a message box. A second line under
the status tells what became of the labels that a game was last to take,
until the next Apply.

The status line and the line under it are labels whose text is replaced
(`setText`), as the stock WorldBuilder diplomacy screen does with a label
of its tab control. A line that cannot be written is logged and changes
nothing else: Apply still stores the labels. At the main menu the tab makes
no call that the stock screens do not make. In a running game the recorded
values stand in edit boxes that are switched off (`setEnabled`, which only
BUG's options tab calls); a box that cannot be switched off stays a box,
and nothing reads it.

## The trace switch

`SQL_DEBUG_SETUP_TRACE` in `GlobalDefines_advc.xml`: 0 for playing, and a
missing entry counts as 0. With 1, `sqlite.log` gets one line for each of
these calls, each as the call begins:

```
setup trace: <call> <d1> <d2> <d3> <d4>, type <t>, active <p>, final <f>
```

`t` is the game type and `p` the active player (-1: none) of the game's own
init core (number 0 below), whichever init core the call is on. `f` says
whether the game is final-initialized. That flag belongs to the last game
until `CvGame::reset` runs, which it does when a game is left for the main
menu (first run): the setup screens after a game say 0 as well. A number
that a call does not use is 0.

| Call | d1 | d2 | d3 | d4 |
| --- | --- | --- | --- | --- |
| `CvInitCore::setOption` | init core | option | new value | depth |
| `CvInitCore::resetGame` | init core | bBeforeRead | | depth |
| `CvInitCore::resetGame(pSource)` | init core | source's init core (-1: none) | bClear | depth |
| `CvInitCore::setType`, `setMode`, `setActivePlayer` | init core | new value | | depth |
| `CvGame::init` | handicap | | | |
| `CvGame::reset` | handicap | bConstructorCall | | |
| `CvGame::setInitialItems` | | | | |
| `CvGame::setFinalInitialized` | new value | | | |
| `CvGame::doControl` (the two Details controls only) | control | | | |
| `CvDLLButtonPopup::launchButtonPopup` | popup type | option 1 | leader of the active player (-1: none) | |

The init core is 0 for the one of the game, 1 for the one a savegame is
read into, 2 for the one of the .ini file, 3 for any other. The depth
counts copies from another init core that are under way: above 0 the call
comes from inside such a copy and not from the EXE. (With 0 it can still
come from the DLL's own code.) The popup types to look for are 21
(`BUTTONPOPUP_DETAILS`, "Your Details") and 22 (`BUTTONPOPUP_ADMIN`, "Game
Details"). Game types: 0 `GAME_SP_NEW`, 1 `GAME_SP_SCENARIO`, 2
`GAME_SP_LOAD`.

Each call site asks `GC.isCachingDone()` first, so nothing is asked of the
XML before it is loaded. With the switch on, every popup of a running game
makes a line too, and a trace line reports the SQLite error that the
database manager has noted for its next event: read SQLite's error numbers
from `sqlite.log` then, not from the screen.

## Round 2: the labels in Game Details

<!-- XANA: 01-02-2027 Game labels changed in the running game (Claude) -->
No game option, no new enumerator in `CvEnums.h` and no change to
`CvInitCore`. The plan had two routes. Route A, three boxes in "Your
Details" on a setup screen, needed the EXE to ask the DLL for that popup
before a game; the
[first run](#first-run-in-the-game-reported-january-2-2027) showed that it
does not. **Route B is built:** the popup "Game Details" of the running
game (Esc menu, or Alt+Shift+D).

**The popup.** Its old widgets are untouched: the game's name, the
password, and in single-player "Allow Debug Tools". Below them, only for a
game that has its labels on record (`CvGame::hasGameLabels`: a database and
its settings row; not hotseat, PBEM or network), four edit boxes:

- `Series:`, `Season:`, `Match:`, each with a box that shows what the game
  is recorded with. A box takes 128 characters; the game cuts a label at
  127;
- a line that says what to type, and a fourth box that holds the scope as
  its XML word: `SEASON`, `SERIES` or `ALL`. Capital and small letters are
  the same here, and blanks around the word do not count. An empty box, a
  number or any other word leaves the scope as it is;
- a last line: "The labels of this game can be changed until its first
  turn ends or two teams meet." or, with all four boxes switched off, "The
  labels of this game are fixed."

The scope was two check boxes in the first draft. The popup has a set of
check boxes already, "Allow Debug Tools", and no popup of the DLL or of
the game's Python has two sets; the stock helper `pyHelper/Popup.py` says
of them "only 1 set allowed per popup". Edit boxes in the groups 0 to 6
are what "Your Details" has, so the scope is an edit box.

**The scope that the popup shows** (`CvGame::getGameLabelScopeShown`) is
the one that the game's seed was asked with. A game without a scope on
record, whose seed was refused when it was set up, is shown the scope of
the XML, which is also what such a game hands on at Regenerate Map; a
scope that was typed for it is not kept. A change starts from the scope
that is shown.

**The gate** (`CvGame::canRelabelGame`), asked when the popup is built and
again at OK. All of: the game is recording (set up, registered, running,
no ending); its database is not the image of a savegame; the settings row
is there; no turn has ended; AI Auto Play is off; the active player is
alive, human and has its turn; **and no two teams have met.** That last
term is the Esc menu's own condition for Regenerate Map: on the first turn
that entry is offered exactly when no two teams have met (and the map is
not a scenario's). The AI takes its attitude from the seed only towards a
team it has met, so until then nothing in the game has used the old seed.
A scenario whose teams know each other from the start has its labels fixed
from the start, and so has a scenario with a minor civilization, which is
at war with everyone and has therefore met everyone.

**OK** hands the four boxes to `CvGame::relabelGame`, whether or not
anything was typed. It answers in this order:

| Answer | When | What happens |
| --- | --- | --- |
| `CLOSED` | The game has no database or no labels on record | Nothing, and nothing is said |
| `REFUSED` | The call is not on the database's thread | One problem line, `labels NOT changed: not the database's thread`, before anything is asked of the game's database; also for an OK with nothing typed, which cannot be told from a change without asking |
| `SAME` | All four values are what the game is recorded with (an empty box and `NONE` are both "no label") | Nothing: no command, no line, no read of the archive file. This is the ordinary case |
| `CLOSED` | Something differs, and the gate does not hold | One line in the log: `labels NOT changed: the labels of this game are fixed` |
| `REFUSED` | Something differs, the gate holds, and the archive file cannot be used for the new seed (busy, not a database, no path) | One problem line: `labels NOT changed: seed left out: <reason>`. The seed is read first, into a stage of its own, so nothing has changed |
| `REFUSED` | A command fails after that | `given up: the game's labels could not be written`, and the game gives up its database, as everywhere |
| `DONE` | Otherwise | See below |

A change that is done: one command if the Series or the Season differs
(with the row's own `bUWAI`, read back by the new
`SQLSettingsData::queryUWAI`, because that value is under the record hash),
one if the Match differs, also when it is taken away, and none for the
scope, which lives in the history. The game's history becomes the seed of
the new labels and scope. The log has `labels changed: 6|2|5 bytes, scope
SERIES`, the seed's line as at a registration, and `labels changed`, which
the screen shows with the seed's news. Then the debug copy, a refresh of
the AI's attitudes if the old or the new history has pairs, and the trace
of Loop Memory with the phase `relabel`. No file that is missing, no game
that counts and a seed that is switched off are answers, not refusals: a
game can be relabelled before there is an archive file.

**How close that comes to a fresh registration.** After a change the game
has the rows, the history and the scope of a game that was registered
with the new labels; it hands the same on at Regenerate Map, shows the
same in the tab, and is archived and read back by a later seed as such a
game. What differs: its command count and digest, and with them the hash
of its image, are those of a game with one or two more commands; the tab's
line about what became of typed labels is not touched; and the first
autosave has the old labels.

**What this changes about the rules.** "A game keeps the labels it was set
up with" becomes "the labels of a game are fixed when its first turn ends
or the first two teams meet". The archive file is read once more for each
such change, and the debug copy is written after it. A game that was
loaded is never relabelled, so "loading a game never refreshes its
history" stays true. (Regenerate Map in a loaded game on its first turn
sets up a new game, whose labels can be changed again.) The store of
typed labels is not touched by a change. No savegame format, schema step
or command is new; `seedFromArchive` and the new function share one helper
(`CvGame::requestSeed`), and a registration does what it did before.

**The first autosave** of a game is written before the popup can be
opened. It keeps the labels that the game was set up with, and a game
loaded from it cannot be relabelled.
<!-- XANA: 01-02-2027 Game labels changed in the running game (Claude) -->

## Multiplayer later

Network, hotseat and PBEM games have no database, so typed labels have no
use there yet. That build first needs a database in network games with a
game ID that all machines share. Then the host sends its labels and scope
into a further slot of the store that a registration prefers, and a machine
in a network game never uses its own typed or XML values. The store, the
Match column, both schema steps, the tab and the Python functions stay as
they are.

<!-- XANA: 01-02-2027 What is known for the multiplayer build (Claude) -->
**What is known for that build** (XANA, January 2, 2027):

- **How large a message may be.** On the branch
  `SQLiteGameMemoryRecall-ChatGPT` a diagnostic message was sent between
  two PCs over a LAN, each hosting once: the largest body that the DLL
  wrote and both machines read back whole had **4,078 bytes**, and 4,000
  bytes a message is the figure to plan with
  ([LAN message capacity](https://github.com/SuperXANA/AdvCiv/blob/271822387d082f2a218f5eb8690dd82aac59fb11/docs/SQLiteNetMessage.md#lan-message-capacity),
  commit `2718223`; this branch was cut before it and does not have that
  section). The three labels and the scope are at most 381 bytes of text
  and fit one message. The seed does not: its snapshot has to travel in
  pieces of that size and be checked as a whole before it is used.
- **Who the host is.** Before a game is set up, a machine can tell that it
  is the host by its NetID, which is 0 then. Once the game runs, that value
  changes whenever a player takes a turn. (This is XANA's observation of
  the value that the test in the DLL reads. The EXE's own log, next item,
  numbers the two connections 0 and 1 for the whole game.) So a feature
  that needs the host
  has to note the answer in a flag before the game starts and ask the flag
  afterwards, for example to send one message from the host's machine to
  everyone when the game begins.
- **What the EXE's network log shows** (the logs of that test, and the one
  of the [first run](#first-run-in-the-game-reported-january-2-2027)): the
  machine that hosts is NetID 0 and hands out the IDs, a machine that
  joins is NetID 1, and a single-player game is hosted the same way with
  one peer. When the host leaves, the log of the other machine says "Host
  responsibilities have migrated to us!": the flag says who was the host
  when the game was set up, not who is now.
<!-- XANA: 01-02-2027 What is known for the multiplayer build (Claude) -->

## What to install

No build ships Python or XML. Copy from the branch into the mod:

- `Assets/Python/Screens/CvGameLabelsScreen.py` (new)
- `Assets/Python/Screens/CvOptionsScreen.py`
- `Assets/Python/EntryPoints/CvOptionsScreenCallbackInterface.py`
- `Assets/XML/Text/CIV4GameText_GameLabels.xml` (new)
- in `Assets/XML/GlobalDefines_advc.xml` the entries `SQL_ARCHIVE_MATCH`
  and `SQL_DEBUG_SETUP_TRACE`

The new Python on an older DLL leaves the tab out and changes nothing else.
So does a set of Python files that is not complete: the tab needs all three.
The new DLL without the two XML entries has no Match and no trace.

**For round 2** only the DLL and `CIV4GameText_GameLabels.xml` are new: the
text file has three more keys for "Game Details". With the old text file
the popup shows the names of those keys in place of their texts. The three
Python files and the XML entries are those of round 1.

## Verified on the host

All of this is on the host, with g++ in C++03 mode against the drivers'
stand-ins. None of it is MSVC or the game.

- **The 18 host drivers pass on the final tree:** the nine
  `tests/test_sqlite_*.py`, `test_revival_sql.py`, `test_colony_revival.py`,
  `test_regenerated_sessions.py`, `test_seed_snapshot.py`,
  `seed_capacity/test_seed_capacity.py`, `test_loop_refresh.py`,
  `test_loop_attribution.py`, `test_loop_controller.py` and
  `test_loop_recall.cpp`.
- **Compiled cases,** in `tests/test_sqlite_savegame.py`: the store
  (`gameLabels`), registration with typed, kept and XML labels and every
  discard (`labelsAtSetup`), the upgrade of every earlier image to version 8
  (`matchUpgrades`), Regenerate Map (`labelsAtRegeneration`), the six
  functions for Python (`labelsForTheScreen`) and the trace (`setupTrace`).
  `tests/test_sqlite_archive.py` upgrades a version-2 file and lets a DLL
  that is built as archive version 2 write into a version-3 file.
- **The tab** is run under Python 3 against stand-ins for the game, the
  interface, the translator, the popup and a strict tab control, through
  the real callback block: the draw at the menu and in a game, Apply, Last
  used, XML defaults, each outcome, twelve failure paths, and tab controls
  that refuse or ignore a label's new text or refuse to switch a box off.
  The three new pieces of `CvOptionsScreen.py` run against stand-ins too:
  an old DLL, an old callback file, failing imports and a failing draw.
- **Text checks** for what nothing compiles: the Python is ASCII, has no
  syntax or builtin from after Python 2.4 and reads no name but those of
  the game and seven builtins; every tab-control call has a precedent in
  the repository with the same number of arguments; every text key exists
  in five languages and says what its key means; every trace call is the
  first statement of its function behind `GC.isCachingDone()`, and every
  function that it calls through the const `GC` is const in `CvGlobals.h`;
  the six `CyGame` functions and their `.def` lines.
- **Deliberate breakages.** Each step was built by one agent and checked
  by a second one in a copy of the tree. Both broke the code on purpose,
  more than 150 times in all, and a test had to fail each time. Where one
  did not (four times for the tab, a few for the store), the tests were
  extended until it did.
- **One defect that no test could see** was found by reading:
  `CvInitCore.cpp` called two functions that are not const through the
  const `GC` and would not have compiled. It is repaired, and the text
  check named above now guards it.
- **The review before the pin** read the whole branch through five lenses,
  each with a second reader who tried to refute the first: the MSVC 7.1
  compile of what no host test compiles, the Python tab, the behaviour of
  every path, savegames and the archive across DLL versions, and the trace.
  It used the stock Beyond the Sword Python and the Boost 1.32 and Python
  2.4 headers that XANA supplied. No finding would have stopped the build,
  crashed the game or changed what a game without typed labels records.
  One finding was major: every button of the tab relied on `setText` on an
  edit box that is switched off, which no stock screen does. The status
  lines are labels since then, and a line that cannot be written no longer
  undoes what a button has done. The other findings were sentences of this
  note, missing test cases and missing log lines; all are repaired, and the
  repairs were checked by a further reader with ten deliberate breakages.
  The `std::wstring` bindings are declared by the Boost headers for the way
  to Python; the way from Python is decided inside the compiled library,
  which the headers do not show.
- **With `SQLITE_TEST_SANITIZE=1`** (ASan and UBSan) the ten drivers that
  support it pass.
- **Round 2** was built in two steps, each by one agent and checked by a
  second one in a copy of the tree. Compiled cases in
  `tests/test_sqlite_savegame.py` (`relabels`): an untouched popup changes
  nothing and reads no file; the Series, the Season, the Match and the
  scope changed alone and together, with the row's `bUWAI` kept when the
  game option has changed since; a Match taken away; each term of the gate
  false on its own; a file that cannot be used, and the wrong thread; a
  change followed by Regenerate Map, by a save and a load, and by the
  debug copy; a row with a byte that is not ASCII. `tests/test_loop_refresh.py`
  compiles `relabelGame` with the real refresh of attitudes. The popup's
  two functions are cut out of `CvDLLButtonPopup.cpp` and compiled against
  the real `CvString.h` and `PopupReturn`: the widgets of the open form,
  the fixed form and a game without labels, and OK with untouched, changed,
  empty and over-long texts, 42 ways to type the scope's word, and returns
  that lack a box. The two agents that built it made 36
  deliberate breakages and the two that checked it 20 more; one was not
  caught at first (the recorded labels compared without the conversion
  that the popup shows them in), and a case for it was added.
- **The review of round 2 before its pin** had four lenses, each with a
  second reader: the MSVC 7.1 compile, the behaviour of the gate and of
  every answer, the popup as the EXE will run it, and these docs against
  the code and the logs of the first run. No finding would have stopped
  the build or changed a game whose labels are not changed: one reader
  compiled the `seedFromArchive` of before next to the new one and found
  no difference in 25 states of the archive file and the XML. What the
  review changed: the scope was two check boxes beside "Allow Debug
  Tools", a second set that no stock popup has, and is an edit box now; a
  game whose seed was refused at setup no longer has its scope narrowed to
  SEASON by a change; a call on another thread is refused before a
  statement runs, also with the seed switched off; a label box takes 128
  characters; and a dozen sentences of this note. The repairs were built
  by one agent and checked by another (17 and 10 deliberate breakages, all
  caught), with more compiled cases: a relabelled game archived and
  counted by the next game's seed, a busy archive file at a registration
  and at a change, a row that holds the word `NONE`.

## MSVC 7.1: Buildkite #75

<!-- XANA: 01-02-2027 Buildkite #75 and the first run (Claude) -->
[Buildkite #75](https://buildkite.com/xana/advciv/builds/75) · January 1,
2027 · checkout `f4ba788`, feature `12d1503` · **Passed**

| Configuration | Windows host | MSBuild time | Warnings | Errors | DLL bytes | DLL SHA-256 |
|---|---|---:|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/75#01a2d097-794f-4857-8a22-7dd70019c505) | `CIV4-BUILD-SYS2` | 00:04:51.24 | 0 | 0 | 7,512,064 | `fe709281ee7a88a751344113329553cc7a8b4fd4d38057fd2766d781ecc80c19` |
| [Debug](https://buildkite.com/xana/advciv/builds/75#01a2d097-7955-49d2-ac29-a23a502d0c56) | `CIV4-BUILD-SYS` | 00:04:13.01 | 0 | 0 | 27,070,464 | `2344253b7cfe43bfe76b7a9efbf38d0eae8fa99ab244ea42f838f280d4f1e676` |

**MSVC 7.1 has compiled round 1 at the first attempt,** with the files
that no host test compiles: `CvInitCore.cpp`, `CvDLLButtonPopup.cpp`,
`CvGameInterface.cpp` and the three Cy files with the six new bindings.
Both jobs verified `_MSC_VER == 1310`, printed `SQLite static check PASS
3.55.0`, and the console check's file section ended with `file section
finished: every line was checked`. The warning, error and
source-difference logs are empty in both. The Debug PDB has 74,370,048
bytes (SHA-256
`0894d07f654fadd9f0be54cfda521f0efd5b6f1c08af127f739a64740bffb936`).

## First run in the game (reported January 2, 2027)

XANA ran the Debug DLL of #75 ("DLL of Jan 1 2027 04:32:02, assertions
on") with the Python files, the text file and the XML entries installed,
`SQL_DEBUG_SETUP_TRACE` 1 and `SQL_DEBUG_EXPORT` 1, in several sessions.
The XML had the labels `AI Survivor`, `Season 10` and `Game 1`. Read here:
the `sqlite.log` of one session (1,140 lines, one thread, no SQLite
error), the debug copy that it left, `PythonDbg.log`, two
`PythonErr` logs, the EXE's network log of another session, six
screenshots, and the trace lines of two more sessions that XANA quoted.

| Seen | Evidence |
| --- | --- |
| The fifth tab at the main menu, with the XML values in three boxes that take the cursor, the scope's drop-down, the three hints, the status line and the buttons Apply, Last used, XML defaults and Exit | Screenshot. The status reads "Nothing is waiting: the next new game takes the XML values." The four stock tabs are there |
| The tab in a running game: the same values in boxes that are switched off, the scope as text in such a box, "Read-only in a running game", no button but Exit | Screenshot. `setEnabled` on an edit box of this tab control works, and `CyInterface().isInMainMenu()` tells the menu from a game |
| No fault in the Python | `PythonErr.log` is empty. `PythonDbg.log` has `load_module CvGameLabelsScreen` and no line of the tab's failure log |
| A new game on the XML labels | `seed: 0 games, 61 leaders, 0 pairs (7 seen, 6 in the victory history, 6 under other labels, 1 short)`, then `game registered` with 69 commands and 16 participants; no `labels:` line, as it should be for the XML |
| The Match from the XML, in a database of schema version 8 | Debug copy: `user_version` 8, `GameSettings` with `szSeries` `AI Survivor`, `szSeason` `Season 10`, `szMatch` `Game 1`; `SeedInfo.szScopeKey` `SEASON`, 6 games outside the window. `integrity_check` says ok |
| A savegame of this DLL loaded | `loaded`, `savegame read`, `debug copy written` |
| Regenerate Map after that load keeps the labels | `labels: kept, 11\|9\|6 bytes, scope SEASON` in the log, and on screen `game registered (labels: kept); seed: 0 games, 61 leaders, 0 pairs` (screenshot): a line of 66 characters is shown whole, where the screen kept 60 before |
| One thread | Every line says `thread 1040 (database opened by 1040)` once the database is open, the lines of the Esc menu's popups among them |
| The trace | 1,079 lines of the twelve calls, each as the section on the trace describes it |

**Route B is decided.** No `launchButtonPopup` line with popup type 21 says
`final 0`, in any of the three sessions:

- On the setup screens (Play Now, Custom Game) Alt+D and Alt+Shift+D do
  nothing, and the log has no `doControl` line before a game.
- The dialog "Player Details" of the setup screens, with the leader's
  name, the civilization's names, a password, an e-mail address and an SMTP
  server, is the EXE's own: opening it writes no line.
- The DLL is asked for popups only once a game runs. Dawn of Man is
  popup type 20 (`BUTTONPOPUP_PYTHON_SCREEN`), the Esc menu 1, a
  confirmation 2. "Game Details" is `CvGame::doControl 56` and then popup
  type 22; "Your Details" is `doControl 55` and then popup type 21. All of
  these lines say `final 1`.

**What the trace tells about the EXE,** for later work:

- **A click on an option of the Custom Game screen** is one
  `CvInitCore::setOption` line for that option with its new value, then a
  sweep over all 28 options and `setMode`, on init core 0 with depth 0. So
  the EXE does report each click on the single-player Custom Game screen
  to the DLL, which BeyondTheGame's sources could not show.
- **A setup starts** with the .ini's init core (2) copied into the one for
  savegames (1) and into the game's (0): `resetGame(pSource)` with depth 1
  inside.
- **Leaving a game for the main menu** resets the three init cores and
  calls `CvGame::reset`; the next lines say `final 0` and `no game is set
  up: no database`. The flag does not stay 1 at the main menu, whatever an
  older comment in `CvGame.cpp` says. A load sets it while the savegame is
  read.
- **Regenerate Map** is `CvGame::setFinalInitialized 0`, `new database`,
  `setInitialItems`, `setFinalInitialized 1`, then the registration.
- **The EXE's network layer** hosts a single-player game as a LAN game with
  one peer ("HOSTING a SINGLEPLAYER, NEW, LAN game!"), and a loaded one as
  "SINGLEPLAYER, SAVED". That is for the multiplayer build to know.

**The second report of January 2, 2027: Apply works.** The first files
held no game that had taken typed labels. XANA then sent another session's
`sqlite.log` (341 lines, one thread, no SQLite error) and two screenshots:

| Seen | Evidence |
| --- | --- |
| Apply changes the status line | Screenshot of the tab: `AI Survivor`, `Season 10`, `Game 2`, the drop-down at "ALL: every game of this mod", and the status "Applied: these labels wait for the next new single-player game." So `setText` replaces the text of a label of this tab control |
| The next new game takes the typed labels | `labels: typed, 11\|9\|6 bytes, scope SERIES`, then the seed's line, then `game registered`; on screen `game registered (labels: typed); seed: 0 games, 61 leaders, 0 pairs` |
| The scope that came with the typed labels is in the seed's line | `seed: 0 games, 61 leaders, 0 pairs (7 seen, 6 in the victory history, 6 under other labels, 1 short, scope SERIES)`: the games in the file have no labels, so a window of this series holds none of them. (The screenshot of the tab, with ALL, is of another Apply than the one that this game took) |
| The buttons | XANA: the controls of the tab work and change the status |

That game has 70 commands where the two games of the first log have 69,
with the same game options on. The labels run the same commands on either
path, so the one more is a setting or a first contact of that game; its
debug copy would say which.

**Not seen yet:**

1. The tab back at the main menu after a game, with the line that says
   what became of the labels; and one Apply followed through: the scope
   that the drop-down shows is the one on the game's `labels: typed` line.
2. Typed labels before a hotseat game (the discard), and a scenario.
3. Regenerate Map on turn 0 of a new game (seen after a load only).
4. The archive file at version 3 after an ending, a savegame of schema 7,
   and the file under the DLL of the pin before.
<!-- XANA: 01-02-2027 Buildkite #75 and the first run (Claude) -->

## What to check in the game

With the Debug DLL of the pin, `LoggingEnabled = 1`,
`SQL_DEBUG_SETUP_TRACE` 1 and `SQL_DEBUG_EXPORT` 1. Afterwards send
`sqlite.log`, `PythonDbg.log` and `PythonErr.log`, all three whole: if the
tab is missing, empty or a button fails, the reason is in `PythonDbg.log`.

### Run 2: Game Details

<!-- XANA: 01-02-2027 Game labels changed in the running game (Claude) -->
Install the DLL of round 2's pin and the new `CIV4GameText_GameLabels.xml`.
Start a new single-player game and do not move a unit first. **The sign
that the labels can be changed:** on the first turn the Esc menu offers
Regenerate Map exactly when no two teams have met (and the map is not a
scenario's). If that entry is missing, two teams met when the game was set
up and Game Details shows the fixed form: start another game.

1. **Esc, Game Details, on the first turn.** "Allow Debug Tools" is still
   there with its tick. Below it: Series, Season and Match with the game's
   labels, the line "Past games that this game learns from. Type SEASON
   ...", a fourth box with the game's scope as `SEASON`, `SERIES` or `ALL`,
   and the line that says until when the labels can be changed. Does the
   popup fit the screen?
2. **OK with nothing touched:** nothing on screen, and no line after the
   `launchButtonPopup 22` line in `sqlite.log`. If `labels changed: n|n|n
   bytes, scope ...` follows an untouched OK, a box did not give its text
   back as it was shown, and the byte counts and the scope on that line
   tell which box. Try it once more in a game with a label of 127
   characters (type 200 on the tab and Apply) and, if you like, with an
   XML label that ends in a blank.
3. **Change the Match, OK:** `labels changed` on screen. In the log
   `labels changed: n|n|n bytes, scope ...`, the seed's line, `labels
   changed` and `debug copy written`, each with the same number for
   `thread` and `database opened by`. The debug copy and the Game Labels
   tab show the new Match.
4. **Change the Series. Then the scope:** type `series`, then `ALL`, then
   `season`, with OK after each. Each change writes `labels changed: ...
   scope SERIES`, `scope ALL`, `scope SEASON`; the seed's line adds
   `, scope SERIES` or `, scope ALL` and nothing for SEASON. The word that
   the game has already, and a word that is none of the three, write
   nothing. Empty a label's box: that label is gone. Type `NONE`: the same.
5. **The game's name, the password and Allow Debug Tools** work as before.
   Tick only Allow Debug Tools, OK: no `labels changed`; open again: still
   ticked.
6. **Esc instead of OK** after a change: is the change made?
7. **End the turn, open Game Details again:** the four boxes are switched
   off, and the last line reads "The labels of this game are fixed." Press
   OK: nothing on screen. If the log gets `labels NOT changed: the labels
   of this game are fixed` at every such OK, a box that is switched off
   does not give its text back: say so.
8. **Regenerate Map after a change** (first turn): `(labels: kept)`, with
   the changed values in the tab.
9. **A loaded game,** also one saved on its first turn: the boxes are
   switched off. (Regenerate Map in a loaded game on its first turn sets
   up a new game: there the boxes are open again.) **AI Auto Play:** off
   as well.
10. **A hotseat game:** Game Details as it always was, without the labels.
11. **A forgotten Apply:** start a game on the XML values, give it its
    labels in Game Details, retire: the archive file has them.
12. **One Apply followed through:** on the tab choose ALL, Apply, start a
    game: its line reads `labels: typed, ... scope ALL`.

From round 1's list below, still open: the tab back at the main menu after
a game (6), a scenario and the discard before a hotseat game (7),
Regenerate Map on the first turn of a new game (8), and the archive file
and older savegames (9).
<!-- XANA: 01-02-2027 Game labels changed in the running game (Claude) -->

### Round 1's list

**Do step 3's setup-screen part first, right after starting Civ4,** before
any game is launched or loaded.

1. Main menu, Options: the fifth tab is there with the XML values, and all
   three boxes take keys. The four stock tabs and their Exit buttons are as
   before.
2. Type an accented letter, 200 characters, blanks at both ends and the
   word NONE; Apply; read the boxes and the status line. Try Last used and
   XML defaults. Read the status line and the line under it to their end:
   a label does not wrap, and the longest texts have about 110 characters.
   **If the boxes change on Apply but the status line does not,** the EXE
   does not write to that label; Apply has worked, go on.
   A message box that says "Failed" means something else went wrong, and
   `PythonDbg.log` says what.
3. On every setup screen (the pages of Play Now, Custom Game, a scenario):
   click anything named Details and press Alt+D and Alt+Shift+D. Then tick
   a stock option twice, leave, come back and launch. **A
   `launchButtonPopup` line with popup type 21 that says `final 0` opens
   route A; none means route B.** (Lines with popup type 21 that say
   `final 1` come from a running game. A scenario has no
   `CvGame::setInitialItems` line, and Regenerate Map adds one in a running
   game, so that line is no marker.) If an assertion (`CvDLLButtonPopup.cpp`,
   `getActivePlayer() != NO_PLAYER`) or a crash follows a click or a key on
   a setup screen, that is the existing popup code, which needs an active
   player, and it answers route A: copy `sqlite.log` while the assertion's
   dialog is still open. In the game, open Game Details and Your Details
   once from the Esc menu, so that the trace has the known path too.
4. `game registered (labels: typed)` on screen; the three labels in
   `GameSettings` of `CvGameDebug.sqlite`; `labels: typed, ... scope ...`
   in `sqlite.log`.
5. In that game, Options: the tab shows the same values, read-only, with
   no button but Exit. The `launchButtonPopup` line of the Esc menu that
   led there shows the same number for `thread` and `database opened by`.
6. Back at the main menu the tab can be edited again and shows the XML
   values; the line under the status says that a new game took the typed
   labels. Apply works for a second game.
7. Play Now with nothing applied: `(labels: XML)`. Apply, then a scenario.
   Apply, then a hotseat game; back at the menu the tab says that the
   labels were discarded.
8. Regenerate Map on turn 0, in a new game and after a load:
   `(labels: kept)`.
9. Retire: the archive file has `szMatch` and `user_version` 3. Load a
   savegame of the DLL before this one (schema 7 to 8). Use the archive
   file once with the DLL of the pin before, with its Python.

## Known gaps

1. **Not everything has run in the game.** Seen in the
   [first run](#first-run-in-the-game-reported-january-2-2027): the tab at
   the main menu and in a game, `CyInterface().isInMainMenu()` as the test
   for "no game is running", `setEnabled` on an edit box, `setText` on a
   label of this tab control, and a game that takes typed labels. Still
   the EXE's business: the text file's characters in the other four
   languages, and everything about round 2's popup (gaps 10 to 14).
2. **The Python, the XML, `CvInitCore.cpp`, `CvDLLButtonPopup.cpp`,
   `CvGameInterface.cpp` and the Cy files are compiled by no host test.**
   Text checks, and for the tab a run under Python 3 against stand-ins;
   MSVC 7.1 and the game are their tests.
3. **A forgotten Apply** leaves a game on the XML labels. The source on
   the registration line and the read-only tab show it, and round 2
   repairs it: Game Details, before the first turn ends.
4. **A typed character that is not ASCII becomes one `?`;** the same
   character in the XML file can become two.
5. **The scope has no column.** It stays in the savegame's history section;
   the archive file does not say which scope a game used. A game whose
   history was refused has no scope on record.
6. **Labels typed before a hotseat, PBEM or network game are lost,** with
   a line in the log and a note on the tab, and no message in that game.
7. **The line about what became of the labels** stays until the next Apply,
   also after later games that took the XML values.
8. **If the tab cannot be drawn completely,** its tab item stays, empty or
   partial and without an Exit button; the four stock tabs have theirs.
9. **A typed `NONE` is shown as `NONE`** while it waits; the game that
   takes it stores no label.
10. **Round 2 has not been compiled by MSVC 7.1 and has not run in the
    game.** `CvDLLButtonPopup.cpp` is compiled by no host driver as a
    whole; its two changed functions are cut out and compiled against the
    real `CvString.h`, the real `PopupReturn` and declarations taken from
    the real headers.
11. **On which thread the OK of Game Details arrives** has not been seen.
    In the first run the Esc menu's OK, and the confirmation's OK that ran
    a whole Regenerate Map with the seed's read of the archive file and
    the debug copy, were on the database's thread. An OK on another thread
    changes nothing: the game answers `labels NOT changed: not the
    database's thread` before it asks its database anything, also when
    nothing was typed.
12. **What the EXE returns for the popup's boxes:** whether a box gives
    its first text back byte for byte (a label with a blank at an end,
    with `<`, `>` or `&`, or of 127 characters), and whether a box that is
    switched off gives its text back. A box that comes back changed would
    show as `labels changed` after an untouched OK on the first turn; a
    switched-off box without its text as one log line `labels NOT changed`
    at every OK of the fixed form.
13. **Whether Esc closes the popup without OK,** and whether the longer
    popup fits every screen height. The line above the scope's box has up
    to 160 characters and wraps.
14. **The gate is strict.** A scenario whose teams have met or that has a
    minor civilization, a game under AI Auto Play and every loaded game
    cannot be relabelled (a loaded game only after Regenerate Map on its
    first turn, which sets up a new game); the first autosave keeps the
    labels of the setup.
15. **The scope is typed as a word.** A word that is none of `SEASON`,
    `SERIES` and `ALL` leaves the scope as it is, without a message. The
    fixed form keeps the line "Type SEASON ..." above its switched-off box.
16. **A game whose seed was refused when it was set up** has no scope on
    record. The tab shows none for it; Game Details shows the scope of the
    XML, and a change starts from that one. A scope that was typed for
    such a game is not kept, as at Regenerate Map.
