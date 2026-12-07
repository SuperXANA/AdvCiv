# Reject truncated SQLite bootstrap input before opening a transaction

The starting assistant head is [`21605e18`](https://github.com/SuperXANA/AdvCiv/commit/21605e185bdabaca63cc4655cffa22fe72622a4e). Read-only `AISurvivorStatTracking` is `f2575de4bb94f561d3e1f0df651489487e3742ae`. This change is independent of gameplay or persistence content.

[`CvDatabaseManager::runSchemaScript`, lines 282–320](https://github.com/SuperXANA/AdvCiv/blob/21605e185bdabaca63cc4655cffa22fe72622a4e/CvGameCoreDLL/CvDatabaseManager.cpp#L282-L320) reads the whole file as bytes, but the conversion into a C string loses everything after the first NUL. If a prefix creates a table and sets the expected schema version, bootstrap could commit that incomplete prefix. A transaction cannot protect SQL statements it was never given.

The reader now rejects any NUL in the raw input, before it begins a transaction. It uses the existing failure return. Old actual-source control against bundled SQLite 3.7.5 committed a prefix table and advanced to version 1 while leaving the intended tail table absent. The revised fixture rejected embedded NUL plus valid or invalid suffix and a terminal NUL. All three left version 0 and no prefix table. The subsequent valid retry installed its intended table and row. Existing authorizer and valid-bootstrap tests also passed, including the C++03 ASan/UBSan fixture.

Only the test harness uses a temporary version 1 schema. Production schema version remains 0. No production schema, migration, caller, vendor source, or game save format was added or enabled.
