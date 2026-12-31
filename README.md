# Summoning leaders and civilizations in AdvCiv 1.14

**SummonReservedSlots-ChatGPT** reserves up to four unused Closed player slots for summons. Set `SUMMON_RESERVED_PLAYER_SLOTS` in [GlobalDefines_advc.xml](Assets/XML/GlobalDefines_advc.xml) to change the count or use 0 to disable it. [Configuration, build and single-player test](docs/reviews/summon-reserved-slots.md).

This branch integrates the XANA summoning changes from [367a4af](https://github.com/SuperXANA/AdvCiv/commit/367a4af78ad9a0d9c212c7fa871f89a9c8e88c4b) with the 1.14 sources. The build pins are in [.buildkite/dll/pins.env](.buildkite/dll/pins.env). Use the DLL from the matching Buildkite job. The binary checked into the original Assets directory is the baseline DLL.

Start a **fresh game** for the 25-player build. The [integration notes](docs/reviews/summon-integration.md) cover the rules and local checks. The [optional single-player fixture](tests/fixtures/summoning/README.md) exercises explicit and weighted summoning without adding random events to normal games.

The [simultaneous-turn multiplayer fixture](tests/fixtures/summoning-mp/README.md) generates a disposable overlay and checks activation order across two client logs.
