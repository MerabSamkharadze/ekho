# ADR-0002: PostgreSQL 18 and the local database

- **Status:** accepted
- **Date:** 2026-12-16

## Context

The brief's default is PostgreSQL 16. In December 2026 the supported majors include 16, 17, 18
(at 18.7) and 19 (just released as 19.0).

The project runs in three places: a Windows laptop without administrator rights (so no installer,
Windows service, WSL or Docker), a Mac with Docker, and Linux in CI. Tests must not depend on the
network.

Georgian text needs the same sorting and case mapping on every OS. libc locales differ in name and in
behavior between Windows, macOS and Linux.

## Decision

1. **PostgreSQL 18 everywhere.** It is mature (18.7), and it brings `uuidv7()` for time-ordered keys,
   should the schema in Phase 2 choose UUIDs.
2. **`compose.yaml` is the reference local database** (`postgres:18`, port published on 127.0.0.1
   only). Any PostgreSQL 18 server works through `EKHO_DATABASE__URL`. On a machine without Docker or
   administrator rights, EnterpriseDB's portable binaries run from the user profile.
3. **Every cluster is initialized with the `builtin` locale provider and `C.UTF-8`**
   (`--encoding=UTF8 --locale=C --locale-provider=builtin --builtin-locale=C.UTF-8`). It is set in
   `compose.yaml`, and given to `initdb` by hand elsewhere. Measured on 18.7:
   - modern Georgian words sort in alphabetical order, because the Mkhedruli code points follow the
     alphabet;
   - `lower()` folds Mtavruli into Mkhedruli (`ᲗᲘᲑᲘᲡᲘ` → `თიბისი`);
   - `upper()` turns Mkhedruli into Mtavruli, so text normalization never uses `upper()`.
4. **Database tests create a throwaway database** on the configured server and drop it afterwards.
   CI runs them against `compose.yaml`.

## Alternatives

- **PostgreSQL 16 (the brief's default).** Supported until 2028, but two majors behind, and without
  `uuidv7()` or the 17 and 18 improvements.
- **PostgreSQL 19.0.** A first release of its major; images, binaries and libraries settle over its
  first minor releases.
- **Supabase (hosted).** Reachable from every machine and familiar, but:
  - it offers PostgreSQL 15 and 17 only;
  - tests against a remote server would break the no-network rule;
  - free projects pause after a week of inactivity.

  The code only needs a URL, so a hosted demo remains possible later.
- **A native installer, WSL or Docker on the Windows laptop.** Each needs administrator rights.
- **libc or ICU collations.** libc names and results differ by OS. ICU is consistent but sorts by
  language rules that this project does not need; the builtin provider is also faster.

## Consequences

- One major version on every machine. Features new in 18 may be used; a hosted database stuck on 17 is
  not an option until it offers 18.
- Collation and case mapping are identical on Windows, macOS and Linux. Language-aware sorting, if
  ever needed, is a per-column ICU collation.
- A developer without Docker manages a local server; `CLAUDE.md` and `.env.example` say how to point
  the project at it.
- `initdb` in PostgreSQL 18 enables data checksums by default; the reference cluster keeps them.
