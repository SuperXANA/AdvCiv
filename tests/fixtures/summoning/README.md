# Single-player summoning fixture

Run `python3 tests/fixtures/summoning/check.py` from the repository root. It checks element order and occurrence counts against the event schema, resolves fixture IDs and verifies the text placeholders. This is a structural test. It does not run the Civ IV XML loader.

## In-game check

The records here are deliberately outside `Assets`. In a disposable copy of the assembled mod, append the two `EventInfo` records and one `EventTriggerInfo` record inside their existing lists in `Assets/XML/Events`. Keep the original records. Copy `CIV4GameText_SummoningTest.xml` into `Assets/XML/Text`. Use the assembled DLL and schema.

Start a fresh single-player game with random events enabled and unrestricted leaders off. Leave America, England, Washington and Elizabeth unused, with a free player slot. Give the active player at least four cities, including an inland city of population four without occupation, disorder, a government center, holy city status or corporate headquarters. Leave a normal military unit, a settler and a unit with `bGoldenAge=1` in the target city. Save before triggering the event.

The trigger has zero random weight. To invoke it from the Civ IV Python console, run the following in the test game.

```python
from CvPythonExtensions import CyGlobalContext
gc = CyGlobalContext()
eventTrigger = gc.getInfoTypeForString("EVENTTRIGGER_SUMMON_TEST")
if eventTrigger >= 0: gc.getActivePlayer().trigger(eventTrigger)
```

- The popup should offer two choices without needing to select another player.
- The explicit choice summons Washington with America.
- Reload the pre-event save to try the weighted choice. With both pairs available, Washington has two tickets and Elizabeth three. A reload with the same RNG state can repeat the same result.
- Check that the eligible city changes hands once, the new leader receives the intended guards when a conscript is available, and only eligible troops defect. Both fixture chances are 100%. The settler and Great Person should remain with the original owner, though the transfer may move them elsewhere.
- Check for one notification per eligible observer and one replay entry.
