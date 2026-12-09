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
