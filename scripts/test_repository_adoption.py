#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(list(args), cwd=repo, text=True, capture_output=True, check=check)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="adoption-selftest-") as tmp:
        target = Path(tmp) / "existing"
        target.mkdir()
        run(target, "git", "init", "-b", "main")
        run(target, "git", "config", "user.name", "Existing Project")
        run(target, "git", "config", "user.email", "existing@example.invalid")
        original_readme = "# Existing Project\n\nHistorical content must remain byte-for-byte unchanged.\n"
        (target / "README.md").write_text(original_readme, encoding="utf-8")
        (target / "app.txt").write_text("existing-application-data\n", encoding="utf-8")
        run(target, "git", "add", "-A")
        run(target, "git", "commit", "-m", "existing baseline")
        head = run(target, "git", "rev-parse", "HEAD").stdout.strip()

        plan = subprocess.run([
            sys.executable, str(ROOT / "scripts" / "adopt_existing_repository.py"),
            "--target", str(target),
            "--repository", "chainsolutions-wealthtech/existing-selftest",
            "--mode", "plan",
        ], cwd=ROOT, text=True, capture_output=True, check=True)
        payload = json.loads(plan.stdout)
        readme = next(item for item in payload["entries"] if item["path"] == "README.md")
        if readme["action"] != "PRESERVE_EXISTING":
            raise SystemExit("ADOPTION_SELFTEST_FAILED: existing README not preserved")
        if run(target, "git", "status", "--porcelain").stdout.strip():
            raise SystemExit("ADOPTION_SELFTEST_FAILED: plan mode modified target")

        applied = subprocess.run([
            sys.executable, str(ROOT / "scripts" / "adopt_existing_repository.py"),
            "--target", str(target),
            "--repository", "chainsolutions-wealthtech/existing-selftest",
            "--repository-scope", "ORGANIZATION",
            "--mode", "apply",
            "--expected-head", head,
        ], cwd=ROOT, text=True, capture_output=True, check=True)
        result = json.loads(applied.stdout)
        if result.get("existing_files_overwritten") != 0:
            raise SystemExit("ADOPTION_SELFTEST_FAILED: overwrite reported")
        if (target / "README.md").read_text(encoding="utf-8") != original_readme:
            raise SystemExit("ADOPTION_SELFTEST_FAILED: README changed")
        if (target / "app.txt").read_text(encoding="utf-8") != "existing-application-data\n":
            raise SystemExit("ADOPTION_SELFTEST_FAILED: application content changed")
        for relative in ["docs/control-plane", ".governance/control-plane-state", ".governance/control-plane-db"]:
            if (target / relative).exists():
                raise SystemExit("ADOPTION_SELFTEST_FAILED: source-only control-plane memory leaked: " + relative)

        source_policy = json.loads((ROOT / ".governance/control-plane-policy.json").read_text(encoding="utf-8"))
        source_manifest = json.loads((ROOT / ".governance/TEMPLATE_MANIFEST.json").read_text(encoding="utf-8"))
        reserved = set(source_policy.get("source_only_paths", [])) | set(source_manifest.get("categories", {}).get("control_plane_source_only", []))
        for relative in sorted(reserved):
            path = target / relative
            if path.exists() or path.is_symlink():
                raise SystemExit("ADOPTION_SELFTEST_FAILED: source-only path leaked: " + relative)

        profile = json.loads((target / ".governance" / "profile.json").read_text(encoding="utf-8"))
        if profile.get("initialization_mode") != "EXISTING_REPOSITORY_ADOPTION":
            raise SystemExit("ADOPTION_SELFTEST_FAILED: adoption mode missing")
        state = json.loads((target / ".governance" / "adoption" / "state.json").read_text(encoding="utf-8"))
        if state.get("existing_files_overwritten") != 0:
            raise SystemExit("ADOPTION_SELFTEST_FAILED: state reports overwrite")

        subprocess.run([sys.executable, "scripts/validate_governance.py"], cwd=target, check=True)
        # Test the actual adopted client, not the source checkout. These pure
        # runtime components must work without central state or durable GACR.
        for relative in (
            "scripts/gse/__init__.py",
            "scripts/gse/session_state_engine.py",
            "tests/gse/test_session_state_engine.py",
            "scripts/gscc/gse_projection.py",
            "scripts/gscc/admission_access_policy.py",
            "scripts/test_gscc_admission_access_policy.py",
            "tests/test_gscc_core.py",
        ):
            if not (target / relative).is_file():
                raise SystemExit("ADOPTION_SELFTEST_FAILED: portable GSCC/GSE path missing: " + relative)
        for relative in (
            "tests/gse/test_session_state_engine.py",
            "tests/test_gscc_core.py",
            "scripts/test_gscc_admission_access_policy.py",
        ):
            subprocess.run([sys.executable, "-E", "-s", "-B", relative], cwd=target, check=True)
        # Q10 logical state construction must not depend on Q2 durable binding.
        # A projection is never evidence of admission or a mutation grant.
        probe = (
            "from scripts.gscc import apply_session_event; "
            "r=apply_session_event(None, identity_id='fixture-logical', "
            "event_type='SESSION_ATTACH', observed_at='2026-01-01T00:00:00Z', "
            "repository='example/client'); "
            "assert r['gacr_required'] is False; "
            "assert r['authority_granted'] is False; "
            "assert r['session_twin']['identity']['session_identity']=='fixture-logical'; "
            "assert r['session_twin']['identity']['claim'] is None"
        )
        subprocess.run([sys.executable, "-E", "-s", "-B", "-c", probe], cwd=target, check=True)
        print("ADOPTION_CLIENT_GSCC_GSE_PORTABILITY_PASS")
        # The adopted client owns its entry policy; source logins are not grants.
        entry = json.loads((target / ".governance/repository-entry-gates.json").read_text(encoding="utf-8"))
        assert entry["repository"] == "chainsolutions-wealthtech/existing-selftest"
        assert entry["authenticated_owner_logins"] == []
        for relative in ("00_GSCC_ENTRY.md", "00_DIRECT_OWNER_ENTRY.md"):
            assert (target / relative).is_file(), relative
        subprocess.run([sys.executable, "-E", "-s", "-B", "scripts/test_gscc_entry_router.py"], cwd=target, check=True)
        route_doc = json.loads((target / ".governance/gscc-post-q1-router.json").read_text(encoding="utf-8"))
        assert [x["gate"] for x in route_doc["sequence"]] == ["Q1", "Q3", "Q4", "Q5", "Q8", "Q9", "Q10_GSE", "Q2_GACR", "Q6", "Q7", "Q11", "Q12", "F1", "00_START_HERE.md"]
        entry_probe = (
            "import sys; sys.path.insert(0, 'scripts'); "
            "from repository_entry_router import select_entry, DIRECT; "
            "a=select_entry(); assert a['entry']=='GOVERNED' and not a['may_write']; "
            "b=select_entry(DIRECT,'JE VIENS CODER',read_github=lambda p: {'login':'Wealthtechinnovations'}); "
            "assert b['status']=='GITHUB_OWNER_NOT_AUTHORIZED' and not b['may_write']"
        )
        subprocess.run([sys.executable, "-E", "-s", "-B", "-c", entry_probe], cwd=target, check=True)
        # Simulate a stale inherited policy in this disposable fixture only.
        entry_path = target / ".governance/repository-entry-gates.json"
        original_entry_bytes = entry_path.read_bytes()
        entry["repository"] = "chainsolutions-wealthtech/Governed-Repository-Template"
        entry["authenticated_owner_logins"] = ["Wealthtechinnovations"]
        try:
            entry_path.write_text(json.dumps(entry), encoding="utf-8")
            stale_probe = (
                "import sys; sys.path.insert(0, 'scripts'); "
                "from repository_entry_router import select_entry, DIRECT; "
                "d=select_entry(DIRECT,'JE VIENS CODER',read_github=lambda p: (_ for _ in ()).throw(AssertionError('unexpected API call'))); "
                "assert d['status']=='LOCAL_REPOSITORY_BINDING_MISMATCH' and not d['may_write']"
            )
            subprocess.run([sys.executable, "-E", "-s", "-B", "-c", stale_probe], cwd=target, check=True)
        finally:
            entry_path.write_bytes(original_entry_bytes)
        print("ADOPTION_CLIENT_ENTRY_AUTHORITY_ISOLATION_PASS")

        # Exercise the positive direct path using a locally authorized synthetic
        # owner only inside this disposable client. Never create an actual grant.
        local_policy = json.loads(original_entry_bytes)
        local_policy["authenticated_owner_logins"] = ["fixture-client-owner"]
        try:
            entry_path.write_text(json.dumps(local_policy), encoding="utf-8")
            direct_probe = """
import sys
sys.path.insert(0, 'scripts')
from repository_entry_router import select_entry, DIRECT
repo = 'chainsolutions-wealthtech/existing-selftest'
head = 'a' * 40
def proof(path):
    if path == '/user':
        return {'login': 'fixture-client-owner'}
    if path == '/repos/' + repo:
        return {'full_name': repo, 'default_branch': 'main', 'permissions': {'pull': True, 'push': True}}
    if path == '/repos/' + repo + '/commits/main':
        return {'sha': head}
    raise AssertionError(path)
d = select_entry(DIRECT, 'JE VIENS CODER', read_github=proof, expected_head=head)
assert d['status'] == 'DIRECT_OWNER_VERIFIED' and d['may_attempt_git_write']
assert d['repository'] == repo and d['observed_head'] == head
assert not any(d[k] for k in ('requires_gscc', 'requires_gse', 'requires_gacr', 'requires_f1', 'grants_gacr_claim', 'creates_gscc_receipt', 'branch_protection_bypass_granted'))
stale = select_entry(DIRECT, 'JE VIENS CODER', read_github=proof, expected_head='b' * 40)
assert stale['status'] == 'GITHUB_HEAD_MOVED' and not stale['may_write']
assert select_entry()['entry'] == 'GOVERNED'
"""
            subprocess.run([sys.executable, "-E", "-s", "-B", "-c", direct_probe], cwd=target, check=True)
        finally:
            entry_path.write_bytes(original_entry_bytes)
        print("ADOPTION_CLIENT_EXPLICIT_DIRECT_ENTRY_PASS")


        # Reuse the canonical control/projection package in the actual client.
        # These tests use isolated in-memory endpoints; no central state or
        # implicit admission, mutation grant, or live transport is created.
        for relative in (
            "scripts/gscc_gacr/__init__.py",
            "scripts/gscc_gacr/contract.py",
            "scripts/gscc_gacr/control_adapter.py",
            "scripts/gscc_gacr/fake_session_endpoint.py",
            "scripts/gscc_gacr/real_session_endpoint_adapter.py",
            "scripts/gscc_gacr/gse_projection.py",
            "scripts/gscc_gacr/admission_gse_projection.py",
            "scripts/test_gscc_gacr_contract_authority.py",
            "scripts/test_gscc_gacr_gse_projection.py",
            "scripts/test_gscc_gse_gacr_e2e.py",
            "scripts/test_gscc_admission_gse_projection.py",
        ):
            if not (target / relative).is_file():
                raise SystemExit("ADOPTION_SELFTEST_FAILED: portable GSCC/GACR component missing: " + relative)
        for relative in (
            "scripts/test_gscc_gacr_contract_authority.py",
            "scripts/test_gscc_gacr_gse_projection.py",
            "scripts/test_gscc_gse_gacr_e2e.py",
            "scripts/test_gscc_admission_gse_projection.py",
        ):
            subprocess.run([sys.executable, "-E", "-s", "-B", relative], cwd=target, check=True)
        print("ADOPTION_CLIENT_GSCC_GSE_GACR_CONTRACT_PASS")

        # Reuse capture, transport extraction and handoff from the actual client.
        # Existing tests inject synthetic GitHub responses or use local SQLite
        # fixtures; no real dispatch, credential or admission is requested.
        for relative in (
            "scripts/first_touch_exhaustive_collector.py",
            "scripts/test_first_touch_capture_basic.py",
            "scripts/first_touch_agent_transport_extractor.py",
            "scripts/test_first_touch_agent_transport_extractor.py",
            "scripts/provider_first_tool_hook.py",
            "scripts/gscc/first_touch_handoff.py",
            "scripts/test_gscc_first_touch_handoff.py",
        ):
            if not (target / relative).is_file():
                raise SystemExit("ADOPTION_SELFTEST_FAILED: portable First Touch component missing: " + relative)
        for relative in (
            "scripts/test_first_touch_capture_basic.py",
            "scripts/test_first_touch_agent_transport_extractor.py",
            "scripts/test_gscc_first_touch_handoff.py",
        ):
            subprocess.run([sys.executable, "-E", "-s", "-B", relative], cwd=target, check=True)
        print("ADOPTION_CLIENT_FIRST_TOUCH_CAPTURE_HANDOFF_PASS")

        # Exercise DDL/catalogue projection, not central runtime state.
        for relative in (
            ".governance/gscc/entry-assets/007_first_touch_field_block_gate.sql",
            ".governance/gscc/entry-assets/first-touch-field-block-gate-catalog.json",
        ):
            assert (target / relative).is_file(), relative
        subprocess.run([sys.executable, "-E", "-s", "-B", "scripts/test_first_touch_field_block_gate.py"], cwd=target, check=True)
        print("ADOPTION_CLIENT_FIRST_TOUCH_SCHEMA_PASS")

        # Qualify the distributed coordination/control family in the adopted client.
        for relative in (
            "scripts/gacr_continuity_coordination.py",
            "scripts/gacr_continuity_bus.py",
            "scripts/gacr_e2e_takeover_harness.py",
            "scripts/test_gacr_liveness_progress_context.py",
            "scripts/test_gacr_correlator_dispatcher_takeover_integration.py",
            "scripts/test_gacr_continuity_coordination.py",
            "scripts/gscc_gacr/issue_control_bridge.py",
            "scripts/test_gscc_gacr_bidirectional_control.py",
            "scripts/test_gscc_pre_entry_contract.py",
        ):
            assert (target / relative).is_file(), relative
        for relative in (
            "scripts/gacr_owner_alias.py",
            "scripts/gacr_owner_role.py",
            "scripts/test_gacr_owner_alias.py",
            "scripts/test_gacr_owner_role.py",
        ):
            assert not (target / relative).exists(), relative
        for relative in (
            "scripts/test_gacr_liveness_progress_context.py",
            "scripts/test_gacr_correlator_dispatcher_takeover_integration.py",
            "scripts/test_gacr_continuity_coordination.py",
            "scripts/test_gscc_gacr_bidirectional_control.py",
            "scripts/test_gscc_pre_entry_contract.py",
        ):
            subprocess.run([sys.executable, "-E", "-s", "-B", relative], cwd=target, check=True)
        owner_boundary_probe = """
import sys
from unittest.mock import patch
sys.path.insert(0, 'scripts')
import gacr_host_issue_ingress as host
for kind, expected in (
    ('owner_alias_assign', 'OWNER_ALIAS_SOURCE_REPOSITORY_ONLY'),
    ('owner_role_assign', 'OWNER_ROLE_SOURCE_REPOSITORY_ONLY'),
):
    with patch.object(host, 'evidence_processed', return_value=False):
        try:
            host.process({'event': kind, '_evidence_ref': 'github-issue-comment:1'}, 'fixture/client')
        except ValueError as exc:
            assert str(exc) == expected, str(exc)
        else:
            raise AssertionError('source owner operation accepted in client')
assert 'gacr_owner_alias' not in sys.modules
assert 'gacr_owner_role' not in sys.modules
"""
        subprocess.run([sys.executable, "-E", "-s", "-B", "-c", owner_boundary_probe], cwd=target, check=True)
        print("ADOPTION_CLIENT_GACR_COORDINATION_BOUNDARY_PASS")

        # Qualify the actual persisted client pipeline with local temporary SQLite.
        for relative in (
            "scripts/first_touch_expected_field_registry.py",
            "scripts/first_touch_connection_completeness.py",
            "scripts/test_first_touch_connection_completeness.py",
            "scripts/first_touch_entry_contract.py",
            "scripts/test_first_touch_entry_contract.py",
            "scripts/gscc_persisted_entry_pipeline.py",
            "scripts/test_gscc_persisted_entry_pipeline.py",
            "scripts/gscc_post_q1_gate_router.py",
            "scripts/test_gscc_post_q1_gate_router.py",
            "scripts/first_touch_state_artifact.py",
            "scripts/test_first_touch_state_artifact_persistence.py",
            "scripts/gscc_arrival_identity.py",
            "scripts/gscc/first_touch_store.py",
            ".governance/gscc/entry-assets/008_gscc_observable_entry_pipeline.sql",
            ".governance/gscc/entry-assets/009_gscc_post_q1_gate_route.sql",
            ".governance/gscc/entry-assets/010_gscc_arrival_session_identity.sql",
            ".governance/gscc/entry-assets/first-touch-entry-contract.json",
        ):
            assert (target / relative).is_file(), relative
        assert not (target / "scripts/test_first_touch_expected_field_registry.py").exists()
        registry_result = subprocess.run([sys.executable, "-E", "-s", "-B", "scripts/first_touch_expected_field_registry.py"], cwd=target, check=True, capture_output=True, text=True)
        registry_status = json.loads(registry_result.stdout)
        assert registry_status["status"] == "HISTORICAL_REGISTRY_SOURCE_ONLY"
        assert registry_status["authority_granted"] is False
        assert registry_status["output"] is None
        assert not (target / ".governance/control-plane-state").exists()
        for relative in (
            "scripts/test_first_touch_connection_completeness.py",
            "scripts/test_first_touch_entry_contract.py",
            "scripts/test_gscc_persisted_entry_pipeline.py",
            "scripts/test_gscc_post_q1_gate_router.py",
            "scripts/test_first_touch_state_artifact_persistence.py",
        ):
            subprocess.run([sys.executable, "-E", "-s", "-B", relative], cwd=target, check=True)
        print("ADOPTION_CLIENT_PERSISTED_ENTRY_PIPELINE_PASS")

        # Complete closure of the distributed CI references. The source-only
        # policy, not the current absence of a file, decides applicability.
        import re
        workflow = (ROOT / ".github/workflows/governance-ci.yml").read_text(encoding="utf-8")
        references = set(re.findall(r"(?:scripts|tests)/[A-Za-z0-9_./-]+\.py", workflow))
        assert len(references) >= 160, "CI reference scan unexpectedly empty or incomplete"
        for relative in sorted(references):
            if any(relative == parent or relative.startswith(parent.rstrip("/") + "/") for parent in reserved):
                continue
            assert (target / relative).is_file(), "portable CI dependency missing: " + relative
        print("ADOPTION_CLIENT_CI_REFERENCE_CLOSURE_PASS", len(references))

        # Verify the exact static payloads and exercise the real distributed
        # session/control code, with isolated fixtures and no live admission.
        import hashlib
        assets = json.loads((target / ".governance/gscc/entry-assets/PROVENANCE.json").read_text(encoding="utf-8"))
        assert assets["role"] == "STATIC_RUNTIME_CONTRACTS_ONLY"
        assert len(assets["assets"]) == 9
        for item in assets["assets"]:
            data = (target / item["path"]).read_bytes()
            assert hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == item["source_blob"], item
            if (ROOT / ".template-source").is_file():
                assert (ROOT / item["source_path"]).read_bytes() == data, "portable asset drift: " + item["path"]
        projection = json.loads((target / ".governance/agent-reconstruction-skeleton.json").read_text(encoding="utf-8"))
        assert projection["canonical_sources"]["sessions"] == ".governance/sessions/sessions.json"
        assert projection["canonical_sources"]["claims"] == ".governance/work/claims.json"
        assert projection["canonical_sources"]["checkpoint"] is None
        assert projection["grants_mutation_authority"] is False
        for relative in (
            "scripts/test_gscc_issue_control_bridge.py",
            "scripts/test_gscc_per_arrival_identity_session_runtime.py",
            "scripts/test_gscc_new_candidate_alias.py",
            "scripts/test_gscc_owner_f1.py",
            "scripts/test_gscc_q12_renewal.py",
            "scripts/test_gscc_admission_harvester.py",
            "scripts/test_gscc_admission_harvester_import_parity.py",
            "scripts/test_gscc_full_admission_qualification.py",
            "scripts/test_gacr_agent_reconstruction.py",
            "scripts/test_provider_first_touch_ingress.py",
            "scripts/test_provider_first_touch_repository_enrichment.py",
            "scripts/test_provider_first_tool_hook.py",
            "scripts/test_governed_github_read_connector.py",
            "scripts/test_chatgpt_github_surface_instrumentation.py",
            "scripts/test_upgrade_session_head_migration.py",
        ):
            subprocess.run([sys.executable, "-E", "-s", "-B", relative], cwd=target, check=True)
        assert not (target / ".governance/control-plane-state").exists()
        assert not (target / ".governance/control-plane-db").exists()
        print("ADOPTION_CLIENT_GSCC_FULL_RUNTIME_PORTABILITY_PASS")

        # Preserve provider autodiscovery and reject historic central transitions.
        for relative in (
            "scripts/governed_hold_review.py",
            "scripts/test_governed_hold_review.py",
            "scripts/governed_plan_reconciliation.py",
            "scripts/test_governed_plan_reconciliation.py",
        ):
            assert not (target / relative).exists(), relative
        subprocess.run([sys.executable, "-E", "-s", "-B", "scripts/test_agent_entry_autodiscovery.py"], cwd=target, check=True)
        historical_boundary_probe = """
import sys
from unittest.mock import patch
sys.path.insert(0, 'scripts')
import control_plane_issue_bridge as bridge
for kind in ('reconcile_plan', 'review_hold'):
    with patch.object(bridge, 'parse_command', return_value=(kind, {})), patch.object(bridge, 'api', side_effect=AssertionError('unexpected API call')):
        try:
            bridge.handle_comment({'issue': {'title': '[Governed Request] fixture'}, 'comment': {'body': 'fixture'}})
        except ValueError as exc:
            assert str(exc) == 'CONTROL_PLANE_HISTORICAL_OPERATION_SOURCE_ONLY', str(exc)
        else:
            raise AssertionError('central historical transition accepted in client')
assert 'governed_hold_review' not in sys.modules
assert 'governed_plan_reconciliation' not in sys.modules
"""
        subprocess.run([sys.executable, "-E", "-s", "-B", "-c", historical_boundary_probe], cwd=target, check=True)
        print("ADOPTION_CLIENT_AUTODISCOVERY_HISTORICAL_BOUNDARY_PASS")

        print("REPOSITORY_ADOPTION_SELFTEST_PASS")


# Focused fixtures exercise the production adoption helper, never live state.
import unittest
import shutil


class AdoptionIntegrityRegression(unittest.TestCase):
    MACHINE = {
        ".governance/profile.json": {},
        ".governance/project-profile.json": {},
        ".governance/infrastructure-intent.json": {},
        ".governance/repository-scope-policy.json": {},
        ".governance/control-plane-policy.json": {"client_role_after_instantiation": "GOVERNED_TARGET_CLIENT", "source_only_paths": ["central-only.txt"]},
        ".governance/local-entry/state.json": {},
        ".governance/mcp-binding.json": {},
        ".governance/access-plan.json": {},
        ".governance/workflow-model.json": {},
        ".governance/bootstrap-state.json": {},
        ".governance/canonical-memory/current.json": {},
        ".governance/work/work-items.json": {"items": [{"work_item_id": "WORK-INIT-001"}, {"work_item_id": "WORK-DISCOVER-001"}]},
    }
    PARTIAL = {
        ".governance/control-plane-policy.json": {"current_role": "GOVERNED_TARGET_CLIENT", "client_repository": "example/existing", "client_role_after_instantiation": "GOVERNED_TARGET_CLIENT", "source_only_paths": [], "historical": "keep"},
        ".governance/local-entry/state.json": {"status": "COMPLETED", "first_agent_completed": True, "historical": "keep"},
        ".governance/mcp-binding.json": {"linked": True, "status": "CONFIGURED", "historical": "keep"},
        ".governance/access-plan.json": {"status": "COMPLETE", "historical": "keep"},
        ".governance/workflow-model.json": {"selected_model": "EXISTING", "historical": "keep"},
    }
    OUTPUTS = (".governance/adoption/state.json", ".governance/adoption-receipt.json", ".governance/adoption/plan.json")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="adoption-integrity-")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.source = self.base / "template"
        self.target = self.base / "target"
        self.source.mkdir(); self.target.mkdir()
        for path, obj in self.MACHINE.items():
            self.write(self.source, path, json.dumps(obj) + "\n")
        self.write(self.source, ".governance/TEMPLATE_MANIFEST.json", json.dumps({"categories": {"fixture": [*self.MACHINE, "README.md", "new.txt", "central-only.txt"]}}))
        self.write(self.source, "README.md", "# Template\n")
        self.write(self.source, "new.txt", "new content\n")
        self.write(self.source, "central-only.txt", "central only\n")
        script = self.source / "scripts/adopt_existing_repository.py"
        script.parent.mkdir()
        shutil.copyfile(ROOT / "scripts/adopt_existing_repository.py", script)
        self.script = script
        run(self.target, "git", "init", "-b", "main")
        run(self.target, "git", "config", "user.name", "Integrity Test")
        run(self.target, "git", "config", "user.email", "integrity@example.invalid")
        self.write(self.target, "README.md", "# Existing\nHistorical content\n")
        self.write(self.target, "app.txt", "application\n")
        self.commit()

    @staticmethod
    def write(root, path, data):
        p = root / path; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(data, encoding="utf-8")

    def commit(self):
        run(self.target, "git", "add", "-A")
        run(self.target, "git", "commit", "-m", "test fixture")
        return self.head()

    def head(self):
        return run(self.target, "git", "rev-parse", "HEAD").stdout.strip()

    def snapshot(self):
        return {str(p.relative_to(self.target)): ("symlink", os.readlink(p)) if p.is_symlink() else ("file", p.read_bytes()) for p in self.target.rglob("*") if ".git" not in p.relative_to(self.target).parts and (p.is_file() or p.is_symlink())}

    def invoke(self, mode="apply", head=None):
        argv = [sys.executable, str(self.script), "--target", str(self.target), "--repository", "example/existing", "--mode", mode]
        if mode == "apply": argv += ["--expected-head", head or self.head()]
        return subprocess.run(argv, cwd=self.source, text=True, capture_output=True)

    def apply_ok(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def assert_preserved(self, before):
        after = self.snapshot()
        for path, value in before.items():
            self.assertEqual(after.get(path), value, path)

    def test_plan_is_read_only(self):
        before = self.snapshot(); result = self.invoke("plan")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_fresh_adoption_preserves_project(self):
        before = self.snapshot(); report = self.apply_ok()
        self.assert_preserved(before)
        self.assertEqual(report["existing_files_overwritten"], 0)
        self.assertEqual(json.loads((self.target / ".governance/profile.json").read_text())["initialization_mode"], "EXISTING_REPOSITORY_ADOPTION")
        self.assertFalse((self.target / "central-only.txt").exists())

    def test_partial_adoption_preserves_five_machine_states(self):
        for path, value in self.PARTIAL.items():
            self.write(self.target, path, json.dumps(value, separators=(",", ":")) + "\n")
        self.commit(); before = self.snapshot(); report = self.apply_ok()
        self.assertEqual(report["existing_files_overwritten"], 0)
        self.assert_preserved(before)

    def test_reuse_identical_critical_file_is_not_initialized(self):
        path = ".governance/project-profile.json"
        self.write(self.target, path, (self.source / path).read_text()); self.commit()
        before = self.snapshot(); self.apply_ok(); self.assert_preserved(before)

    def test_critical_collision_holds_without_mutation(self):
        self.write(self.target, ".governance/profile.json", '{"historical":true}\n'); self.commit()
        before = self.snapshot(); result = self.invoke()
        self.assertNotEqual(result.returncode, 0); self.assertEqual(self.snapshot(), before)

    def test_existing_receipt_holds(self):
        self._existing_output(self.OUTPUTS[1])

    def test_existing_state_holds(self):
        self._existing_output(self.OUTPUTS[0])

    def test_existing_plan_holds(self):
        self._existing_output(self.OUTPUTS[2])

    def _existing_output(self, path):
        self.write(self.target, path, '{"historical":true}\n'); self.commit()
        before = self.snapshot(); result = self.invoke()
        self.assertNotEqual(result.returncode, 0); self.assertEqual(self.snapshot(), before)

    def test_replay_holds_and_preserves_receipts(self):
        self.apply_ok(); self.commit(); before = self.snapshot()
        result = self.invoke(); self.assertNotEqual(result.returncode, 0); self.assertEqual(self.snapshot(), before)

    def test_stale_head_holds(self):
        old = self.head(); self.write(self.target, "advance.txt", "next\n"); self.commit(); before = self.snapshot()
        result = self.invoke(head=old); self.assertNotEqual(result.returncode, 0); self.assertEqual(self.snapshot(), before)

    def test_dirty_worktree_holds(self):
        self.write(self.target, "app.txt", "dirty\n"); before = self.snapshot()
        result = self.invoke(); self.assertNotEqual(result.returncode, 0); self.assertEqual(self.snapshot(), before)

    def test_malformed_new_state_fails_before_target_write(self):
        self.write(self.source, ".governance/project-profile.json", "not JSON\n"); before = self.snapshot()
        result = self.invoke(); self.assertNotEqual(result.returncode, 0); self.assertEqual(self.snapshot(), before)

    def test_symlink_parent_fails_before_target_write(self):
        outside = self.base / "outside"; outside.mkdir()
        (self.target / ".governance").symlink_to(outside, target_is_directory=True); self.commit(); before = self.snapshot()
        result = self.invoke(); self.assertNotEqual(result.returncode, 0); self.assertEqual(self.snapshot(), before); self.assertEqual(list(outside.iterdir()), [])

    def test_ignored_existing_candidate_preserved(self):
        self.write(self.target, ".gitignore", "/new.txt\n"); self.commit()
        self.write(self.target, "new.txt", "ignored existing content\n"); before = self.snapshot()
        self.apply_ok(); self.assert_preserved(before)

    def test_apply_requires_expected_head(self):
        before = self.snapshot()
        result = subprocess.run([sys.executable, str(self.script), "--target", str(self.target), "--repository", "example/existing", "--mode", "apply"], cwd=self.source, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_existing_receipt_symlink_holds(self):
        outside = self.base / "outside-receipt.json"
        outside.write_text('{"historical": true}\n', encoding="utf-8")
        path = self.target / self.OUTPUTS[1]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(outside)
        self.commit(); before = self.snapshot()
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(outside.read_text(), '{"historical": true}\n')

    def test_non_directory_parent_holds(self):
        self.write(self.target, ".governance", "existing non-directory\n")
        self.commit(); before = self.snapshot()
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_untracked_output_holds_without_overwrite(self):
        self.write(self.target, ".gitignore", "/.governance/adoption-receipt.json\n")
        self.commit()
        self.write(self.target, self.OUTPUTS[1], '{"historical": true}\n')
        before = self.snapshot()
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_plan_reports_output_collision_read_only(self):
        self.write(self.target, self.OUTPUTS[2], '{"historical": true}\n')
        self.commit(); before = self.snapshot()
        result = self.invoke("plan")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(self.OUTPUTS[2], json.loads(result.stdout)["blocking_conflicts"])
        self.assertEqual(self.snapshot(), before)

    def test_manifest_policy_conflict_holds_before_target_write(self):
        manifest_path = self.source / ".governance/TEMPLATE_MANIFEST.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["categories"]["control_plane_source_only"] = ["reserved.txt"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        self.write(self.source, "reserved.txt", "central data\n")
        before = self.snapshot()
        for mode in ("plan", "apply"):
            result = self.invoke(mode)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("source-only manifest/policy conflict", result.stderr)
            self.assertEqual(self.snapshot(), before)

    def test_source_only_boundary_filters_schemas_and_fallback_paths(self):
        policy_path = self.source / ".governance/control-plane-policy.json"
        policy = json.loads(policy_path.read_text())
        policy["source_only_paths"].extend(["schemas/source-only.schema.json", "PROJECT_CONTEXT.md", "central"])
        policy_path.write_text(json.dumps(policy), encoding="utf-8")
        manifest_path = self.source / ".governance/TEMPLATE_MANIFEST.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["categories"]["control_plane_source_only"] = ["schemas/source-only.schema.json", "PROJECT_CONTEXT.md", "central/private.txt"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        for path in manifest["categories"]["control_plane_source_only"]:
            self.write(self.source, path, "reserved\n")
        self.write(self.source, "schemas/portable.schema.json", "{}\n")
        self.apply_ok()
        for path in manifest["categories"]["control_plane_source_only"]:
            self.assertFalse((self.target / path).exists(), path)
        self.assertTrue((self.target / "schemas/portable.schema.json").is_file())

    def test_success_reports_measured_preservation(self):
        report = self.apply_ok()
        self.assertIs(report.get("preservation_verified"), True)
        self.assertEqual(report.get("preservation_verification"), "PREEXISTING_CANDIDATE_SHA256_AND_TRACKED_HEAD_DIFF")


def run_integrity_regressions():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(AdoptionIntegrityRegression)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)
    print("ADOPTION_INTEGRITY_REGRESSIONS_PASS")


if __name__ == "__main__":
    run_integrity_regressions()
    if "--integrity-only" not in sys.argv:
        main()
