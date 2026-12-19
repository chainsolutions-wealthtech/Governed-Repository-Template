# EXISTING REPOSITORY ADOPTION

## Contract

Adoption follows:

```text
OBSERVE
→ INVENTORY
→ BASELINE
→ COMPATIBILITY MAP
→ COLLISION ANALYSIS
→ ADOPTION PLAN
→ EXPLICIT ACCEPTANCE
→ ADD COMPATIBLE MISSING BRICKS
→ VALIDATE
→ ATTEST
```

It does not copy the template over the project.

Each candidate governance brick is classified as `ADD`, `REUSE`, `PRESERVE_EXISTING`, `CONFLICT_HOLD_FOR_REVIEW`, or `SKIP_NOT_APPLICABLE`.

Existing project content remains authoritative where it already occupies the same role. The default is additive integration only: no replacement of existing files, no branch creation without project authority, and conflicts are held for review.

The adoption helper starts in planning mode. Apply mode requires the observed HEAD to still match the approved plan.

## Candidate preservation strengthening

The apply operation stages rendered additions before touching the target. It initializes only files classified ADD, never reused or preserved files. Existing adoption state, receipt or plan files hold for review rather than being replaced. Unsafe destination paths and symlink parents are rejected. Target additions are created exclusively, and pre-existing candidate SHA-256 digests and tracked HEAD content are compared before and after apply. An unsuccessful preservation check cannot produce a successful apply report. The generated receipt is still subject to the existing review, validate and commit sequence; local apply is not full governance admission or final qualification. Partial existing state must be reconciled with the native validator. Concurrent mutation remains prohibited by the existing single-writer rules; an interrupted apply must be reviewed before retry and never treated as successful.

## Distribution boundary

The existing `control_plane_source_only` manifest category and `source_only_paths` policy must agree before planning or application. Directory exclusions cover descendants. Source-only files are excluded even when reached by automatic schema discovery or fallback template paths. The validator retains all historical minimum exclusions and derives the additional boundary from the versioned manifest. The native integration selftest checks every declared exclusion. Existing clients containing formerly distributed source-only files must be reconciled under an explicitly authorized migration; adoption does not delete their files.

This closes the manifest/policy classification mismatch only. A complete client CI closure, target-bound entry policy and route dependencies still require a separately qualified portability review. Do not copy the source owner allowlist or source runtime state into a client as if it were the client's admission authority.

### Portable GSCC/GSE core (C02 tranche)

The manifest distributes the existing pure GSE engine, GSCC projection, access-policy evaluator and their local tests. The adoption integration selftest exercises them from an isolated adopted client without importing the source checkout or distributing central state. Logical session projection precedes durable GACR binding and must not require it or grant authority. The historical realignment matrix remains a source-only test because it reads the central catalogue and the preserved historical inversion; its target-order assertions and source CI execution are retained. The canonical route remains Q1, Q3, Q4, Q5, Q8, Q9, Q10_GSE, Q2_GACR, Q6, Q7, Q11, Q12, F1, then release to normal governance. This tranche neither supplies a live admission nor certifies the entire client entry pipeline. Explicit Door B remains independent of the GSCC/GSE/GACR/F1 path.

### Target-bound entry-policy projection (C02 tranche)

The existing entry contract and routers are distributed, but adoption renders the target repository and an empty authenticated-owner list before calculating the plan hash. A conflicting pre-existing entry policy is a critical hold, never overwritten. Template bootstrap also clears inherited source-owner authorization. Direct entry on an initialized client checks its profile binding before any API call; an unconfigured client is denied. Door A remains the default; source owner acceptance tests retain their source execution and client isolation tests run in the actual adoption fixture. The remaining persisted entry pipeline, SQL and source dependencies are not certified by this tranche. No owner authorization, live F1 or new door is created.

### Portable GSCC/GSE/GACR control contract (C02 tranche)

Reuse the existing control adapter, endpoint adapters, canonical protocol contract and projections, with their four isolated contract/projection/end-to-end test scripts executed in the actual adopted temporary client. The pre-GACR admission projection must not require durable GACR state; projection and control messages never grant mutation authority. Central persistence, live admission, the historical source-owner policy and the two entry doors retain their existing boundaries. The full persisted entry pipeline and all remaining dependencies still require qualification.

### Portable First Touch capture and handoff (C02 tranche)

Reuse the existing capture collector, transport extractor, provider envelope hook and handoff with the original fixture-based tests. The adopted temporary client executes these tests using synthetic observations and isolated local SQLite data, never a live dispatch or admission. A handoff is not an authorization; Q1, Q10 before Q2, subsequent access gates and F1 remain required for Door A. No central state or migration is distributed by this tranche. Persisted entry, field/block catalogues, schema migrations and complete admission remain separate qualification requirements.

### Reviewed First Touch schema projection and direct-entry qualification

Migration 007 and the field/block/gate catalogue have portable byte-identical projections under `.governance/gscc/entry-assets/`. The source files remain the canonical authorities; source CI compares every projected byte against them. Clients resolve only the projected definitions, initialize an empty local SQLite database, and never receive the excluded central directories. Adoption treats differing pre-existing projected definitions as critical conflicts rather than overwriting them. Both adoption and template-bootstrap fixtures execute the existing field/block/gate regression. The adopted-client fixture also qualifies an explicitly authorized synthetic local owner through Door B, refuses a stale HEAD, and verifies that no GSCC, GACR, F1 receipt or protection bypass is created. The fixture restores its original policy and grants no actual authority. This is not a full pipeline/admission release.

### Portable GACR coordination and control, source-owner boundary

Distribute the existing coordination, continuity bus, takeover specification, control bridge and regression scripts required by the client host ingress and notifier. The source-specific owner alias and CHAINFLOW role-assignment code and tests remain excluded from clients; host ingress imports them only after the existing source-marker and exact repository checks. Source CI retains both historical tests. The adopted-client fixture executes coordination, liveness/progress, correlator/takeover, bidirectional-control and pre-entry contract tests and explicitly verifies rejection of both source owner operations. The takeover specification is not a live takeover proof. No source owner policy or live admission is granted.

### Portable persisted pre-entry and post-Q1 routing

Migrations 008–010 and the pre-Q1 entry contract are reviewed byte-identical projections in `.governance/gscc/entry-assets/`, with source parity and additive conflict checks. The existing completeness evaluator consumes canonical field definitions and current capture values, not the historical exhaustive inventory. Historical probe compilation and its coverage test remain source-only; the client registry command explicitly reports that the historical inventory was not evaluated and produces no state or authority. The live overlay regression still runs on source, while the generic capture, entry contract, persisted pipeline, gate router and artifact recovery tests execute in the adopted-client fixture. The central directories and historical observation are excluded. This qualifies the persisted pre-entry and routing building blocks, not the entire session-runtime/F1 live admission or provider workflow on clients.

### Provider autodiscovery and historical central request transitions

Include the three existing provider instruction files and the autodiscovery regression. The historical HOLD review and GR-000284 LAB supersession helpers and their tests remain source-only. The central issue bridge imports those helpers only inside the corresponding operations and rejects their use from a client before any API access. Source tests retain their original evidence and owner checks. The adopted-client fixture exercises provider entry pointers and denial of the two historical central transitions, without advancing any live request or conferring authority.
