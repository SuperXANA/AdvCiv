# Closed slots for summoned leaders

`SummonReservedSlots-ChatGPT` starts at [SummonCatchupDraft-ChatGPT commit 03f2467](https://github.com/SuperXANA/AdvCiv/commit/03f2467e9bc4fd0b7aa3dd13a96063344ba91c3c). [Compare the two implementations](https://github.com/SuperXANA/AdvCiv/compare/OpenComputerSlots-ChatGPT..SummonReservedSlots-ChatGPT) using their full trees.

## Configuration

Use the 25-player DLL from [Buildkite #73](https://buildkite.com/xana/advciv/builds/73) with this branch's Assets. The checked-in DLL under Assets is the stock binary. For an existing mod with the summoning integration, merge this entry into [GlobalDefines_advc.xml](../../Assets/XML/GlobalDefines_advc.xml) and include the two updated BUG Python modules. Restart Civ IV after editing XML. All multiplayer peers need the same value.

```xml
<Define>
    <DefineName>SUMMON_RESERVED_PLAYER_SLOTS</DefineName>
    <iDefineIntVal>4</iDefineIntVal>
</Define>
```

Start a normal game with the desired number of opponents. No team or lobby setting is required. The define protects the highest N civilization IDs while they are Closed and have never been alive. The DLL defaults to 4 if the key is absent. Zero or a negative value disables reservations. A value above the player limit covers all unused Closed IDs. The barbarian ID is outside this range.

| Starting civilizations including you | Ordinary unused IDs | Protected IDs with the default |
| --- | --- | --- |
| 18 | 18–20 | 21–24 |
| 21 | None | 21–24 |
| 23 | None | 23–24 |
| 25 | None | None |

These examples assume consecutive starts from player ID 0 and separate teams. A high ID already occupied or unsafe to summon into reduces usable capacity. No starting player is removed. Lower IDs never become reserved just because a higher one was used.

## Selection and lifetime

- A summon tries safe reserved slots first, other safe unused slots second, then eligible defeated AI slots. Within each group the lowest player ID wins. Four reservations do not limit the game to four summons. The event still needs a valid leader, civilization and city.
- Colony checks and colony creation use the same selector. They skip fresh reserves and any player currently initializing a summon. The original human-only fallback for defeated players remains. A defeated former summon has already consumed its reservation.
- The reservation is a read-only test. It creates no units, cities, human claims or team assignments. Closed rows stay outside the alive and ever-alive caches. On activation, the original `addPlayer` path assigns `SS_COMPUTER`. The existing `initInGame`, `CvAgents::colonyCreated` and enabled UWAI hooks handle the new player. The summon guard still defers turns during transfer.
- The save format and lobby enums are unchanged. ID, slot status and player history determine reservations under the loaded XML. Changing the define between sessions will change the policy for remaining unused slots. A script explicitly calling `addPlayer` with an ID bypasses automatic allocation.
- BUG Autolog uses living player IDs and a stable array stride. The optional map exporter skips dormant IDs in its location and description loops. Its original non-colony count limit remains. Python lacks the colony parent field, so an interleaved lower-ID colony can still displace a higher ID in the exported list.

## Single-player check

The included standard event lists have no live summon events. MLPCiv can use its existing events. For a reproducible test with this repository's stock identities, run the following from the checkout with Python 3. Supply a new directory name.

```sh
python3 tests/fixtures/summoning/prepare.py ../summon-reserved-test
```

Copy the generated Assets into a disposable copy of this branch. The overlay contains complete test event lists and would replace customized event files. Use the [fixture instructions](../../tests/fixtures/summoning/README.md) for prerequisites and the console command. Start with 18 civilizations and default reservations. Keep Washington, Elizabeth, America and England available.

Run these console lines before summoning, after the explicit Washington choice, and again after reloading the save.

```python
from CvPythonExtensions import CyGlobalContext
gc = CyGlobalContext()
p = gc.getPlayer(21)
print (p.isAlive(), p.isEverAlive(), p.isHuman(), p.getNumCities())
print [i for i in range(gc.getMAX_CIV_PLAYERS()) if gc.getPlayer(i).isAlive()]
```

Expect player 21 to change from `(False, False, False, 0)` to `(True, True, False, 1)` after a successful transfer. IDs 18–20 should still be available for colonies. Check normal AI play on the next turn. On a control start with the define at 0, the first eligible slot should be 18. With 21 starting players and the default, verify that no fresh colony can be created before any player has died.

## Verification

The [local checks](summon-integration.md#validation) use C++03 engine substitutes and Python mocks. They cover 1,400 allocation sequences at 25 slots, a colonies-first run, missing and extreme define values, safety filters, activation, slot reuse, cache ordering, Autolog and map export. These checks do not run the Civ IV executable. In-game events, save/reload and multiplayer synchronization remain runtime checks.

[Buildkite #73](https://buildkite.com/xana/advciv/builds/73) passed on [2d77256](https://github.com/SuperXANA/AdvCiv/commit/2d772565eeb9879333a026b58b2e9b9341509316) with feature source [f7e3bca](https://github.com/SuperXANA/AdvCiv/commit/f7e3bca377006b541bb6934ff0c33c624d8277fb). Both jobs verified MSVC 7.1 (`_MSC_VER == 1310`). The follow-up adds the map export guard, tests and documentation with the same DLL source tree and XML.

| Configuration | Warnings | Errors | Uploaded artifacts |
| --- | --- | --- | --- |
| [Release](https://buildkite.com/xana/advciv/builds/73#01a2ca74-1b8d-44d0-930c-43e62acac61f) | 0 | 0 | DLL (6,582,272 bytes) |
| [Debug](https://buildkite.com/xana/advciv/builds/73#01a2ca74-1b91-4aac-910c-69c7e0c53785) | 0 | 0 | DLL (25,276,416 bytes) and PDB |
