# Simultaneous-turn summoning test

Use a disposable copy on each peer. The normal 1.14 records and the separate single-player fixture stay unchanged. The two generated triggers use weight `-1` to enter the ordinary synchronized event loop without waiting for a lucky roll. Avoid console-triggering events on individual clients.

## Prepare identical clients

1. From the assembled checkout, run `python3 tests/fixtures/summoning-mp/prepare.py` to validate the generated XML in a temporary directory. Run `python3 tests/fixtures/summoning-mp/prepare.py MP-overlay` to create a new output folder.
2. Copy the generated `Assets` tree over a clean disposable mod copy. Install the matching Buildkite DLL in that copy. Distribute the same files and mod folder name to both machines. Enable Python logging with `LoggingEnabled = 1` in the Beyond the Sword INI and restart both clients.
3. Start a fresh network multiplayer game with **simultaneous player turns**, two human players on separate machines, random events enabled and unrestricted leaders disabled. Use separate teams. Include AI Julius Caesar of Rome. Leave Washington and America unused. Do not include the single-player fixture in this mod copy.

## Exercise the slots

Use a scenario or play until Caesar has at least four cities. Make exactly one eligible for transfer, an inland population-four city without occupation, disorder, a government center, holy city status or corporate headquarters. Leave a regular military unit there. The fixture offers Caesar only the explicit Washington–America choice. The first eligible Roman event pass after turn zero should summon him.

- **Fresh slot.** Leave a closed, unused slot on its own team.
- **Defeated slot.** In a separate game fill all 25 civilization slots with distinct teams and leave Washington and America out. Keep Rome eligible for one round with no available slot. Expect no summon. Then eliminate exactly one AI other than Caesar and let its defeat complete. Record its slot number from the standard alive-status log. On the next eligible Roman turn verify that Washington uses that exact number.
- **Missing target.** With a free slot, keep Caesar at three cities or make all Roman cities ineligible. Verify no Washington activation. Restore eligibility and advance through two complete game turns.
- **Control.** On a disposable replay with random events disabled, neither forced trigger should run.

## Check the order

The generated Python hooks write lines containing `SUMMON_MP` to each client's Python output log (`Logs/PythonDbg.log`). The probe is a Washington-only trigger with no city requirement. Its `PythonCanDo` logs and always returns zero. It cannot reach event application or launch another summon. It does not call the RNG. All fixture hooks are confined to the generated overlay.

| Phase | Expected observation |
| --- | --- |
| `aliveChange` | Turn T, zero cities, inactive |
| `acquired` | Same slot and turn T, one city, inactive |
| `begin` | Turn T + 1, one or more cities, active |
| `events` | After `begin` on T + 1, one or more cities, active |

Keep Washington alive and avoid further transfers during this window. Check both clients for the same sequence and no out-of-sync message. Run `python3 tests/fixtures/summoning-mp/verify.py host.log peer.log` on logs from a single successful run, optionally adding `--slot N` for the recycled slot. This checks the first two turns only. Check that both clients can finish the next turn and that no AI strategy assertion appears in Debug. Remove the disposable copies after testing. Fixture saves depend on the extra XML records.
