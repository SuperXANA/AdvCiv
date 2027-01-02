# Database images for savegames and multiplayer on SQLite 3.55.0

XANA: 2026-12-15 (Claude). First round of the serialization plan: experiments
and findings, no game code. The database stays off in the game
(`SQL_SCHEMA_VERSION` is 0). Base: `SQLiteNetMessage-3231-ChatGPT` at
`1cbf8fb`, SQLite 3.55.0 ([Buildkite #33](SQLite-3.55.0-Buildkite-33.md)).

Everything below was measured by `tests/test_sqlite_serialize.py` on the host
(GCC, 64-bit Linux) against the bundled sources with the defines of
`BuildSQLite/Makefile.sqlite`, unless a line says otherwise. The image
comparison (E2) also ran under MSVC 7.1, in
[Buildkite #34](#e2-on-windows-buildkite-34). **Nothing here has run in a game
yet**; see [Still open](#still-open).

<!-- XANA: 12-16-2026 UTF-8 database connection (Claude) -->
Update of 2026-12-16: the connection now creates UTF-8 databases, which was
the one condition of this round. See
[UTF-8 connection](#utf-8-connection-december-16-2026). The findings below
are worded for that state; "UTF-16 database" is what the connection created
before.
<!-- XANA: 12-16-2026 UTF-8 database connection (Claude) -->

<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->
Second update of 2026-12-16: the save hook is in the DLL for single-player
games. [SQLiteGameDatabase.md](SQLiteGameDatabase.md) has the design and what
is implemented; [the rules below](#rules-for-the-save-hook) say where each is
carried out. The manager now creates its database in memory from a schema
that is compiled in, so the experiments that rewrote the schema file ended;
their results are kept in the table and marked.
<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->

## Summary

- **The same statements give the same bytes**, with any number of saves and
  loads in between, as long as the database is of the "loaded" kind from its
  first statement (E1, E5). A fixed workload gave the same eight images
  under GCC on 64-bit Linux and under MSVC 7.1, Release and Debug, on two
  Windows builders (E2).
- **Save, quit, load and continue through `CvDatabaseManager` and
  `CvSQLCommand` works** with a UTF-8 database: same rows, same digest, same
  image as a game that was never saved (E5).
- **SQLite 3.55.0 removes the load hazards of 3.23.1.** It refuses a load
  while a statement is in mid-step or a transaction is open, and statements
  kept in the manager's cache are safe across a load. 3.51.0 still accepted
  the first and then used freed memory.
- **One condition: the database must be UTF-8. Met since 2026-12-16.**
  `SQLiteConnection::open` uses `sqlite3_open_v2`, and the database it
  creates is UTF-8. On a UTF-16 database, which `sqlite3_open16` created
  until then, the first statement after a load fails.
- **The commands that arrived since 3.7.5 fit the design**: UPSERT,
  `RETURNING`, `STRICT` tables, generated columns and schema changes all give
  byte-identical images with a save and load in the middle (E12).
- **An image check cannot tell damaged row content from real content.** SQLite
  keeps no checksums; 39% of randomly damaged images pass every check (E7).

## What was decided

| Question | Decision |
|---|---|
| Reloading an older save | Finished games only: a game's record is copied into the cross-game file once, when the game ends. |
| Multiplayer memory | The host's: at the start of a new game the host sends its relevant rows with the opcode messages. |
| This round | Experiments and findings. |

## What 3.55.0 offers

"Measured" names the experiment. Where it says so, the image stayed
byte-identical with a save and load in the middle.

### For the savegame

| Feature | Measured | Use |
|---|---|---|
| `sqlite3_serialize`, `SQLITE_SERIALIZE_NOCOPY` | E4, E6: a loaded database hands out its live buffer in 0.03 us; a plain one returns NULL | The image written in `CvGame::write`, without a copy |
| `sqlite3_deserialize` with `FREEONCLOSE` and `RESIZEABLE` | E5, E6 | The load in `CvGame::read`; SQLite owns the buffer, also after a failed call |
| Refusal with `SQLITE_BUSY` in mid-step or inside a transaction | probes | A load at the wrong moment fails cleanly |
| `sqlite3_txn_state` | E12: NONE, READ, WRITE as documented | The manager can ask before saving or loading |
| `SQLITE_DESERIALIZE_READONLY` | E6: a write returns `SQLITE_READONLY` | Checking an image from a save without being able to change it |
| `SQLITE_FCNTL_SIZE_LIMIT` | E12: at 256 KB the next insert fails with `SQLITE_FULL`, database intact, deletes and small inserts still work | A ceiling for the save. The default is 1 GiB, and **a load resets it** |
| `SQLITE_DBCONFIG_DEFENSIVE` | E12: an `UPDATE` of `sqlite_schema` is refused; survives a load; image unchanged by it | No statement can edit the schema table |
| `ALTER TABLE` `ADD`, `RENAME` and `DROP COLUMN` | E12: byte-identical with a load before and after | Upgrading the schema of an older save in memory |
| `VACUUM INTO 'file'` | E12: image untouched, file passes `integrity_check` with the same rows; refuses an existing file | Writing the running game's database out for a database browser |

### For the command table of the net message

| Feature | Measured | Use |
|---|---|---|
| UPSERT (`ON CONFLICT ... DO UPDATE`) | E12: 1200 tallies equal a count of the rows | One opcode maintains a tally; no read-then-write in game code |
| `RETURNING` | E12: same ids with and without a load | The new row id from the statement itself. `last_insert_rowid()` does not survive a load (E11) |
| `STRICT` tables | E12: text for an `INTEGER` column fails with `SQLITE_CONSTRAINT_DATATYPE`, image unchanged in every byte. An ordinary table stores the text | A bad value fails the same way on every machine |
| Generated columns | E12: indexed pair key, same bytes | Derived keys computed by SQLite, not twice in C++ and Python |
| Authorizer reports each function at prepare time | E12: `abs`, `last_insert_rowid`, `random`, `unixepoch` reported; refusing `random` fails the prepare | A start-up check that no networked command calls a function that differs between machines |
| Window functions, `ORDER BY` inside an aggregate, JSON | E12: result equals a count made in C++; image unchanged | Read side only: "whom did each leader attack most", or a leader's rivals as one text value for Python |

Example from E12 (an experiment table, not part of the game's schema):

```sql
INSERT INTO Rivalry (iLeaderA, iLeaderB, iWars, iLastTurn) VALUES (:a, :b, 1, :turn)
ON CONFLICT (iLeaderA, iLeaderB) DO UPDATE SET iWars = iWars + 1, iLastTurn = excluded.iLastTurn;
```

### Not in this build

Math functions (`sqrt`, `pow`), FTS5, R-Tree, `generate_series`, `dbstat` and
extension loading are not enabled. The session extension (changesets) is
declared in `sqlite3.h` and its source is in the tree, but it is not among the
87 compiled files.

## Two kinds of in-memory database

- **Plain**: what `sqlite3_open(":memory:")` gives. Three header fields stay
  0: the file change counter (bytes 24 to 27), version-valid-for (92 to 95)
  and the library version (96 to 99).
- **Loaded**: a database after `sqlite3_deserialize`. It lives in one buffer,
  and SQLite maintains the three fields as it does for a file.

After a workload of inserts, replacements and deletes of single rows, a plain
and a loaded database differ only in those twelve bytes. That does not hold
in general: right after a delete that frees pages they differ in 1205 other
bytes (E11). **Only two loaded databases can be compared byte for byte.** The
design therefore makes every database loaded from its first statement.

## Findings

| # | Question | Result | Consequence |
|---|---|---|---|
| E1 | Same statements, same bytes? | Yes: two runs; reloaded once; reloaded 19 times; page sizes 512 to 8192; UTF-8 and UTF-16. | An image hash can serve as a sync check. |
| E2 | The same images from another compiler? | Yes: MSVC 7.1 (32-bit, Release and Debug) and GCC (64-bit Linux) give the same size and hashes for all eight images of the fixed workload. | For integer and text columns, the bytes did not depend on compiler, word size, optimization or operating system. |
| E1 | Do reads, `quick_check`, `integrity_check` or serializing change the image? | No. | Saving and checking have no side effects. |
| E1 | A write in one run only | Image differs, also if the row is deleted again (15,898 bytes). A rolled-back write leaves no trace. | A local write shows in an image hash. |
| E1 | Same rows, written in transactions of ten | Image differs in 36 bytes. | Transaction boundaries must not depend on anything local. |
| E1 | `VACUUM` | Same bytes if both runs do it at the same statement; another size than without. | Never as part of saving. |
| E1 | Same rows, opposite insert order | Image differs in 5,589 bytes. | The image reflects history, not only content. |
| E3 | Size, empty | Example schema: 3.5 KB at page size 512, 5 KB at 1024, 20 KB at 4096. Ten tables and six indexes: 10.5 KB, 19 KB, 68 KB. | Page size 1024 or 512. |
| E3 | Size, filled | 53 to 56 bytes per short row including its index entry. Deleting 900 of 1000 rows does not shrink the image. | A save grows by tens of KB per thousand rows. |
| E4 | Time (host, indicative) | 188 KB image: copy 4.5 us, load 49 us, FNV-1a hash 0.2 ms, `quick_check` 0.3 ms, `integrity_check` 1.0 ms. 2.9 MB image: 0.2 ms, 0.4 ms, 3.1 ms, 4.8 ms, 21 ms. | Saving costs nothing noticeable. A hash per turn is affordable; per statement is not for large images. |
| E5 | Save at 300 statements, quit, load, continue to 600; and a run that only loads that save | Same rows, digest and image (every byte) as the run without a save. UTF-8 database, loaded from the start. Since 2026-12-16 through the DLL's own `saveImage` and `loadImage`. | The save hook can be this simple. |
| E5 | A load on a UTF-16 database, which the connection created until 2026-12-16 (now on a connection of the test's own) | The next statement fails: "attached databases must use the same text encoding as main database". | The per-game database must be UTF-8. The DLL's loader refuses a UTF-16 image by its header. |
| E5 | What the image does not carry | The command counter and digest of `CvDatabaseManager`. | Save them beside the image, or keep them in a table (E9). |
| E5 | After a load | `foreign_keys` still on, transaction tracking works, statement cache refills. | No extra work for those. |
| E6 | Serialize inside an open transaction | Plain: the image contains the uncommitted row. Loaded: it does not; with a transaction that updates 60,000 rows the image is a damaged database. | Never save inside a transaction. |
| E6 | Without `RESIZEABLE` | Growing beyond the buffer fails with `SQLITE_FULL`. | Always pass it for the game's database. |
| E7 | Hand-made bad images | Empty, short, truncated, one page long, wrong magic or page size, marked as WAL, all 0xFF: refused before SQLite sees them. Extra trigger, view or table, missing index, other schema or `user_version`: refused by comparing `sqlite_schema` and the version. | These checks belong in the load hook. |
| E7 | Each page of a 21-page image wiped in turn | `integrity_check` refuses 14 of 20. One passes with all rows intact (a free page). Five pass with changed rows, for instance the last page of a long text. | A structural check is not a content check. |
| E7 | 1,055 distinct randomly damaged images | 1% refused by the size and header checks, 58% by `integrity_check` (`quick_check` would miss 12 of those 617), 2% by the schema comparison. 39% pass, and all of them took 200 more statements and a final `integrity_check` without error. No crash, also not in the instrumented build. | Use `integrity_check`. To notice accidental damage, store a hash of the image in the save. |
| E8 | Text bytes | UTF-8 database: all 255 non-NUL byte values come back unchanged, also through an image. UTF-16 database: 255 bytes in, 447 out. | With UTF-8 the ASCII-only rule for command text can go. (It went on 2026-12-21: text in a command is well-formed UTF-8.) |
| E8 | The database that the manager creates (since 2026-12-16) | Encoding UTF-8, page size 1024; all 255 non-NUL byte values come back unchanged, also through an image. | No `PRAGMA` is needed in the schema. |
| E8 | Could the schema file choose encoding and page size? (Measured while the schema was a file; no longer run.) | `PRAGMA encoding` took effect (asked for UTF-16, got it). `PRAGMA page_size` did not: the manager had already begun its transaction. | The manager sets the page size before `BEGIN IMMEDIATE`, and the compiled-in schema must not contain a `PRAGMA`. |
| E9 | Counter and digest in a one-row table | Travels with the image; same bytes after a reload. One page more; 9.0 instead of 7.6 us per statement. | An alternative to saving the two numbers separately. |
| E10 | Host's rows on three databases with different cross-game files | Per-game images byte-identical. Attaching, the end-of-game copy and detaching do not touch the per-game image. A load keeps the file attached. | The two-database design holds. |
| E10 | The same game ends twice | The second ending adds nothing. | Decided: the first ending stays (2026-12-16, and again in the [decisions of December 21, 2026](SQLiteGameDatabase.md#decisions-of-december-21-2026)). |
| E12 | The newer commands | See [What 3.55.0 offers](#what-3550-offers). | |

## Where byte equality ends

E11. Each row is a way for two machines that ran the same game to hold
different bytes. The game has to stay clear of them.

| What | 3.55.0 | Rule |
|---|---|---|
| One side changes `cache_size`, `secure_delete` or `reverse_unordered_selects`, or calls `sqlite3_db_cacheflush` | Images differ (417 to 134,173 bytes) | Connection settings are the same on every machine and never set from Python or a config file. |
| `PRAGMA secure_delete = ON` across a load | The load resets it to 0; images differ | Leave it at its default. |
| `PRAGMA foreign_keys` on one side only | Images differ: with it on, an update of a self-referencing column is carried out as delete plus insert (19,456 against 16,384 bytes for the same rows; measured in the review of the save-hook plan, not by the test) | The manager turns it on for every database, before the first statement. |
| `locking_mode = EXCLUSIVE` on one side | Header counters differ | As above. |
| `auto_vacuum = INCREMENTAL` with a load between delete and vacuum | 6 bytes differ | Do not use it. |
| `last_insert_rowid()` in a statement, load before it | Differs: the value belongs to the connection, not the image | Use `RETURNING`. `changes()` and `total_changes()` are connection values too (not run). |
| `INSERT` without a rowid once the largest rowid is taken | Two runs differ: SQLite picks a random one | Do not write explicit rowids near the maximum. |
| `random()`, `randomblob()`, `'now'`, `unixepoch()` | Not run; differ by definition | Never in a networked command. The authorizer can enforce it for functions. |
| TEMP tables | Not part of the image | Game state never goes into them. |
| REAL arithmetic | Not measured. The DLL is 32-bit x87 code | Integers only until it is measured in the DLL. |

Measured as safe in 3.55.0, and not in 3.23.1: a one-column `WITHOUT ROWID`
table, `REINDEX` right after a load, `ANALYZE` followed by
`INSERT ... SELECT`, and `ALTER TABLE ADD COLUMN` followed by `ANALYZE`.

## What the upgrade changed

The same experiments against the 3.23.1 and 3.51.0 amalgamations from
sqlite.org and the bundled 3.55.0.

| Behaviour | 3.23.1 | 3.51.0 | 3.55.0 |
|---|---|---|---|
| Load while a statement is in mid-step | accepted, then a use after free | accepted, then a use after free | refused, `SQLITE_BUSY` |
| Load inside an open read or write transaction | accepted | accepted | refused, `SQLITE_BUSY` |
| Statement prepared before a load, table now at another root page | writes to the wrong table | writes to the wrong table | writes to the right table |
| Manager's statement cache kept across a load, versus cleared | images differ | images differ | byte-identical |
| `SQLITE_DESERIALIZE_READONLY` | ignored | honoured | honoured |
| Buffer after a failed load with `FREEONCLOSE` | left to the caller | freed by SQLite | freed by SQLite |
| Load on a UTF-16 database | works | fails | fails |
| Read past a string literal in every load | present | gone | gone |
| SQLite's b-tree code under UBSan, 20,000 inserts | reported | clean | clean |

An earlier version of these experiments ran against 23 releases. From it:
the read past the literal is fixed in 3.26.0, and the UTF-16 failure begins
with 3.32. The image bytes of the same workload differ between releases, so
all players need the same SQLite, as they already need the same DLL.

To repeat the comparison, point the test at a directory that holds another
version's `sqlite3.c` and `sqlite3.h`:

```bash
SQLITE_TEST_SOURCE=/path/to/amalgamation python3 tests/test_sqlite_serialize.py
```

<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->
Since the save hook, the experiments compile the DLL's manager, which needs
SQLite 3.37 or later (`STRICT` tables, `sqlite3_txn_state`). For 3.23.1 and
3.51.0, run the test of commit `4f66aa1` instead.
<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->

## E2 on Windows: Buildkite #34

[Buildkite #34](https://buildkite.com/xana/advciv/builds/34) · December 15,
2026 · checkout `8eab776`, feature `d3ec91d` · **Passed**

`check35x.exe` runs before the DLL link. It builds eight images of one fixed
2000-statement workload (`check-image.h`) and prints each next to the values
that GCC produced on the host. Both jobs printed the same lines:

```text
image utf8-1024-plain            size=84992 all=21999b2c body=64871bbc SAME-AS-HOST
image utf8-1024-plain-resumed    size=84992 all=0e42191f body=64871bbc SAME-AS-HOST
image utf8-1024-loaded           size=84992 all=70580873 body=64871bbc SAME-AS-HOST
image utf8-1024-loaded-resumed   size=84992 all=70580873 body=64871bbc SAME-AS-HOST
image utf8-4096-loaded           size=98304 all=664e3ebf body=6041f2e0 SAME-AS-HOST
image utf16-4096-plain           size=167936 all=cdb3cec9 body=050dba99 SAME-AS-HOST
image utf16-4096-loaded          size=167936 all=633a2dde body=050dba99 SAME-AS-HOST
image utf16-4096-loaded-resumed  size=167936 all=633a2dde body=050dba99 SAME-AS-HOST
```

`all` is a 32-bit FNV-1a hash of every byte, `body` the same without the
twelve header bytes. "Resumed" reloads the database after 1000 statements,
with freed heap blocks overwritten first. Equal sizes and hashes are strong
evidence of equal bytes, not a byte comparison.

| Configuration | Windows host | MSBuild time | Warnings | Errors | DLL bytes | DLL SHA-256 |
|---|---|---:|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/34#01a278ef-17a5-4c17-8868-1b8c17d48414) | `CIV4-BUILD-SYS2` | 00:04:35.51 | 0 | 0 | 7,262,208 | `2c87e54b09bad55b5bb436754da21bb370c99f1202e417ad711770a42bdbf631` |
| [Debug](https://buildkite.com/xana/advciv/builds/34#01a278ef-17a8-4899-b0ad-9a2fef8ba2ed) | `CIV4-BUILD-SYS` | 00:04:10.09 | 0 | 0 | 26,476,544 | `1ca4176462935323f1cb448b091f39765cf7c0331f20bdaa0dd79422baaf1b8c` |

Both jobs verified `_MSC_VER == 1310`, printed the SQLite 3.55.0 source id of
Buildkite #33 and the `SQLite static check PASS` line, and uploaded empty
warning, error and source-difference logs. The provenance check passed: the
checked-out `CvGameCoreDLL` tree equals base plus feature
(`f0e2a0bbe37343e00f8d01eb0d97ef1210f33f9b`).

## UTF-8 connection: December 16, 2026

<!-- XANA: 12-16-2026 UTF-8 database connection (Claude) -->
XANA's commit
[`67e670e`](https://github.com/SuperXANA/AdvCiv/commit/67e670ecd7234fefc0232bd459013ea7d5db3c66)
on `AISurvivorStatTracking` moves the connection from UTF-16 to UTF-8. It is
imported here unchanged as `2068b04`, and the commit after it completes it.

| | Before | Now |
|---|---|---|
| File name held by `SQLiteConnection` | `CvWString`, UTF-16 | `CvString`, UTF-8 |
| Open call | `sqlite3_open16` | `sqlite3_open_v2`, read and write, create if missing |
| Encoding of a new database | UTF-16le | UTF-8 |
| `CvDatabaseManager::getLocationForFile` returns | `CvWString` | `CvString`, UTF-8 |

### What the import needed

The 13 changed lines did not compile as imported. The first three rows are
errors in any C++ compiler; the host type check reports them with the
constructors and operators of `CvString.h`.

| As imported | Why it fails | Completed as |
|---|---|---|
| `sqlite3_open_v2(name, &db)` | The function takes four arguments. | Flags `SQLITE_OPEN_READWRITE \| SQLITE_OPEN_CREATE` and a `NULL` VFS name, which is what `sqlite3_open` passes. |
| A `std::string` folder handed to `CreateDirectoryW` | That function takes UTF-16. | The path stays UTF-16 inside `getLocationForFile`. |
| `"-MP_" + GC.getGame().getName()` | The game name is a `CvWString`; there is no narrow-plus-wide operator. | As above. |
| `CvString(szPath)` from the `wchar_t` buffer | Compiles, but narrows through `%S`, which is not UTF-8 and loses characters beyond ASCII (see the advc note at that constructor). | One conversion at the `return`: `WideCharToMultiByte(CP_UTF8, ...)`. |

On `AISurvivorStatTracking` itself three more lines stop the compiler, all
fixed on this branch since the October review: `SHGetFolderPathA` declared
with `char*` and called with a `wchar_t` buffer, `FreeLibrary(hKernel)`
outside the block that declares `hKernel`, and a missing semicolon after
`".sqlite"`.

Why the path is not built with the narrow Windows functions: they use the
ANSI code page, which is UTF-8 only for ASCII. SQLite converts the name it is
given from UTF-8 to UTF-16 before it opens the file (`os_win.c`). With a
Documents folder such as `C:\Users\Jürgen\Documents`, the ANSI bytes are not
valid UTF-8, SQLite would look for another folder, and that machine would be
without a database. So Windows is asked in UTF-16, and the path becomes UTF-8
at the point where SQLite takes over.

### Evidence

| Evidence | What it establishes |
|---|---|
| `python3 tests/test_sqlite_windows_path.py` | The path function and the conversion type-check as C++03 against the constructors, conversions and operators that `CvString.h` declares. Run against imitations of its Windows calls: folders are requested in UTF-16; the returned name is the UTF-8 spelling, with two-, three- and four-byte sequences (the last from a surrogate pair); every failure gives an empty path, and every library is released. The real `WideCharToMultiByte` is not called. Since December 21, 2026 the function names the archive file, and the test follows it: two folders and nothing above them, the length limit, and a reason for each failure ([the archive file's path](SQLiteGameDatabase.md#the-archive-files-path-build-a-step-a2)). Until then: every folder from the drive down, outermost first, and seven failures with nothing but an empty path. |
| `python3 tests/test_sqlite_wrappers.py` | `SQLiteConnection` opened on a UTF-8 name beyond ASCII creates a file of that name (on Linux). `PRAGMA encoding` is UTF-8, and so is the encoding field of the file header. Each of the 255 non-NUL byte values comes back unchanged through `SQLiteStatement`, alone and in one text. Two notes that differ in one byte above 127 stay different. |
| Two deliberate breakages | With the connection forced to UTF-16, the wrappers test fails at the encoding assertion; without that assertion, at the first byte that comes back changed. |
| `python3 tests/test_sqlite_serialize.py` | E5 (save, quit, load, join through `CvDatabaseManager` and `CvSQLCommand`) holds on the database as the connection creates it, with no `PRAGMA` in the schema file. The UTF-16 control still fails. Apart from the reworded lines, the new E8 line and timings, the output equals that of the run before the change. |
| The wrappers, net-command and serialization tests with `SQLITE_TEST_SANITIZE=1`; the wrappers also with the schema fixture and injected authorizer faults | Clean under AddressSanitizer and UBSan. The path test always runs that way. |
| MSVC 7.1: [Buildkite #36](#msvc-71-buildkite-36), Release and Debug | The connection and the path function compile and link with VC++ 2003, 0 warnings and 0 errors under `/W4 /WX`. This says nothing about behaviour on Windows. (The path function of that build is the one from before December 21, 2026; the rewritten one compiles since [Buildkite #47](SQLiteGameDatabase.md#msvc-71-buildkite-47) and ran in the game in the [fourth run](SQLiteGameDatabase.md#fourth-run-in-the-game-reported-december-22-2026).) |
| Windows itself: a profile folder beyond ASCII, and a running game | The profile folder: not done. A game has run since, with the in-memory database of [SQLiteGameDatabase.md](SQLiteGameDatabase.md#first-run-in-the-game-december-18-2026); it opens no file. Since December 21, 2026 a game that ends opens the archive file in the Documents folder ([Build A](SQLiteGameDatabase.md#round-2-stage-2-the-archive-file-build-a-and-build-b)); that code compiles with MSVC 7.1 ([Buildkite #47](SQLiteGameDatabase.md#msvc-71-buildkite-47)) and has written two games into the file on Windows ([fourth run](SQLiteGameDatabase.md#fourth-run-in-the-game-reported-december-22-2026)). |

### MSVC 7.1: Buildkite #36

[Buildkite #36](https://buildkite.com/xana/advciv/builds/36) · December 16,
2026 · checkout `3861841`, feature `de51134` · **Passed**

| Configuration | Windows host | MSBuild time | Warnings | Errors | DLL bytes | DLL SHA-256 |
|---|---|---:|---:|---:|---:|---|
| [Release](https://buildkite.com/xana/advciv/builds/36#01a27dc1-f32a-4c3f-a963-1ee4ad012304) | `CIV4-BUILD-SYS2` | 00:04:23.26 | 0 | 0 | 7,262,208 | `91ec0898e5a5a03919c41ba353d2a4d54bbcac3bf17d62990460cf12878a188f` |
| [Debug](https://buildkite.com/xana/advciv/builds/36#01a27dc1-f330-4ad0-90d8-6f12d51d1a5a) | `CIV4-BUILD-SYS` | 00:03:57.70 | 0 | 0 | 26,476,544 | `a84548fc211ad7a6f5124682396da0403183b844a4977cbe58281b57817d810c` |

Both jobs verified `_MSC_VER == 1310`, compiled `CvDatabaseManager.cpp`,
`SQLiteConnection.cpp` and `CvSQLCommand.cpp`, printed the
`SQLite static check PASS` line, and uploaded empty warning, error and
source-difference logs. The provenance check passed: the checked-out
`CvGameCoreDLL` tree equals base plus feature
(`77c8a1c0aa4aa0fc9c8816c788f61ef45d0c7055`). The eight image lines of E2
again read `SAME-AS-HOST` in the Release log.

The commit as imported (`2068b04`) was not sent to the builders. The host
type check rejects it at eight places, among them the call of
`sqlite3_open_v2` with two arguments.

### Still open for the connection

- **A file from an older DLL stays UTF-16.** The encoding is fixed when the
  first table is created, so opening such a file with the new call does not
  change it. Since the second update of 2026-12-16 the per-game database is
  in memory and no file is opened, and an image is refused unless its header
  says UTF-8. The point has returned with the cross-save file, which a game
  writes since December 21, 2026: its writer reads the encoding from the
  file's first bytes before SQLite reads the file as a database, and leaves
  a file alone that says UTF-16 (the reason `UTF-16` in
  [the archive file](SQLiteGameDatabase.md#every-not-archived-reason-and-what-to-do-about-it)).
- **The game name in the file name** is gone since December 21, 2026: the
  path function names one file, `CvGameArchive.sqlite`, in a fixed folder
  ([the archive file's path](SQLiteGameDatabase.md#the-archive-files-path-build-a-step-a2)).
  Until then the file of a multiplayer game was called
  `CvGameDatabase-MP_<game name>.sqlite`, and what happens with characters
  that Windows does not allow in a file name (`?`, `:`, `"` and others) was
  never examined.
- **The ASCII rule for command text** ended on December 21, 2026: a text
  value is well-formed UTF-8 without a NUL, the limits (127 bytes a value,
  255 a command) count bytes, and a command has at most two text values.
  See [Text and the database encoding](SQLiteNetMessage.md#text-and-the-database-encoding)
  and [UTF-8 text in commands](SQLiteGameDatabase.md#utf-8-text-in-commands-build-a-step-a4).
<!-- XANA: 12-16-2026 UTF-8 database connection (Claude) -->

## Rules for the save hook

<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->
Carried out since 2026-12-16 in `CvDatabaseManager` for single-player games:
rule 1 by `SQLiteConnection::open` and the header check of `loadImage`;
rule 2 in `configureConnection`; rule 3 in `makeLoaded`; rule 4 in
`saveImage` (a load inside a transaction is refused by SQLite itself);
rules 5 and 6 in `saveImage` and `loadImage`; rule 7 in
`isImageHeaderPlausible` and `isImageAcceptable`, with the exact page size,
the schema comparison before `integrity_check`, and `foreign_key_check`
added; rule 8 in `applySizeLimit`; rule 9 beside the image. Rule 10 is for
whoever adds a command. See [SQLiteGameDatabase.md](SQLiteGameDatabase.md).
<!-- XANA: 12-16-2026 Per-game database in the savegame (Claude) -->

1. **UTF-8.** Open the per-game database as UTF-8. Done on 2026-12-16:
   `SQLiteConnection::open` uses `sqlite3_open_v2` (E8). The schema file
   must not ask for another encoding, and an image from a save should be
   checked for it (bytes 56 to 59 of the header hold 1 for UTF-8).
2. **Page size before the transaction.** `PRAGMA page_size = 1024` (or 512)
   before `BEGIN IMMEDIATE`.
3. **Loaded from the start.** After creating the schema, serialize and
   deserialize once, on every machine.
4. **Before a save or a load**, require
   `sqlite3_txn_state(db, "main") == SQLITE_TXN_NONE`. A load at the wrong
   moment is refused by SQLite as well; a save is not.
5. **Saving is read-only.** No `VACUUM`, no clean-up as part of saving.
6. **Never free a buffer that was handed over with `FREEONCLOSE`**, also not
   after a failed load.
7. **Check an image from a save before using it**, on a connection of its
   own, loaded with `SQLITE_DESERIALIZE_READONLY`:
   - before SQLite sees it: size, magic, page size, page count, and bytes 18
     and 19 equal to 1 (a WAL-marked image cannot be opened);
   - the buffer 20 bytes longer than the image, as `sqlite3.h` advises for
     images of uncertain origin;
   - `PRAGMA integrity_check`;
   - `sqlite_schema` and `user_version` against the built-in schema.
8. **After every load, set again** what a load resets: the size limit.
9. **Counter and digest** go into the save beside the image, or into a
   one-row table.
10. **Command SQL** follows the table in
    [Where byte equality ends](#where-byte-equality-ends).

With rule 3 in place, `CvGame::calculateSyncChecksum` can take either the
digest or a hash of the image. The digest is cheaper. The image hash also
notices writes that did not go through `CvSQLCommand`.

## Still open

- **Two machines in a game.** Apart from E2, every "two runs" above is two
  connections in one process. E2 covers one fixed workload on three machines,
  not the game.
- **REAL values** on the DLL's x87 arithmetic.
- **Only a running game can show:** that a joining player's game state comes
  through `CvGame::write` and `CvGame::read`; which thread calls them (SQLite
  is built with `SQLITE_THREADSAFE=0`); the size limit of a net message.
  The [first run](SQLiteGameDatabase.md#first-run-in-the-game-december-18-2026)
  (December 18, 2026) showed one thread for a new game, autosaves, a save by
  hand and a load from the main menu; the
  [second run](SQLiteGameDatabase.md#second-run-in-the-game-reported-december-20-2026)
  for a quick save and a load from inside a running game; the
  [third run](SQLiteGameDatabase.md#third-run-in-the-game-reported-december-21-2026)
  for the 530 saves of a whole game. A joining player has not been seen.
- **A second, different ending of the same game**: decided on 2026-12-16:
  ignored, as in E10. The first ending is final.
- **The game id**: in single player the local machine makes it when the
  game has been set up (`CvGame::registerInDatabase`). In multiplayer it must
  be the same on every machine, so it would be among the rows that the host
  sends. (Done on January 2, 2027:
  [network games](SQLiteMultiplayer.md).)

## Verification

| Evidence | What it establishes |
|---|---|
| `python3 tests/test_sqlite_serialize.py` | E1 to E12 against the bundled 3.55.0. Asserted: byte equality (E1, E5, E12), the save and load round trip, the refusal of the hand-made bad images, the cross-game SQL, and the 3.55.0 features of E12. Printed as `RESULT` and `FACT` lines: sizes, timings, probe outcomes, the damaged-image counts and E11. |
| The same with `SQLITE_TEST_SANITIZE=1` | SQLite built with AddressSanitizer, the test code with ASan and UBSan, and a separate UBSan run of SQLite's own code. Clean, with unmodified sources. |
| Five deliberate breakages of the test | A reloaded run that skips one statement (E1, E12), a load check without the WAL test or without the schema comparison (E7), an upgrade that differs after a load (E12): each made the test fail at the assertion meant for it. |
| A changed value in `check-image.h` | The test fails with "the host values in check-image.h are out of date". |
| The five older host tests | Still pass on this branch. |
| `SQLITE_TEST_SOURCE` with 3.23.1 and 3.51.0, plain and with `SQLITE_TEST_SANITIZE=1` | The comparison table above. |
| [Buildkite #34](https://buildkite.com/xana/advciv/builds/34), Release and Debug | `check-image.h` compiles with MSVC 7.1; E2; the DLL still builds with 0 warnings and 0 errors. The experiments E1 and E3 to E12 did not run on Windows. |
| A running game | Not done for these experiments. The save hook built on them has run: [first run](SQLiteGameDatabase.md#first-run-in-the-game-december-18-2026). |
