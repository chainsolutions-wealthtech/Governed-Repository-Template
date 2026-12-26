#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import shutil
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from gscc.capability_projection import build_portable_capability_projection

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {
    ROOT / "scripts" / "initialize_governance.py",
}

TEXT_SUFFIXES = {".md", ".json", ".yml", ".yaml", ".txt"}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Initialize a governed repository created from the Chainsolutions template.")
    p.add_argument("--repository", required=True, help="owner/name")
    p.add_argument("--project-name", required=True)
    p.add_argument("--project-type", required=True)
    p.add_argument("--project-profile", choices=["generic","application","chainsolutions-fullstack-web","data-platform"])
    p.add_argument("--repository-scope", choices=["ORGANIZATION","PERSONAL_ACCOUNT","OTHER_AUTHORIZED_OWNER","OWNER_AGNOSTIC"], default="OWNER_AGNOSTIC")
    p.add_argument("--owner", required=True)
    p.add_argument("--canonical-branch", default="main")
    return p.parse_args()


def replace_in_file(path: Path, mapping: dict[str, str]) -> None:
    if path in EXCLUDED or path.suffix not in TEXT_SUFFIXES:
        return
    text = path.read_text(encoding="utf-8")
    new = text
    for key, value in mapping.items():
        new = new.replace(key, value)
    if new != text:
        path.write_text(new, encoding="utf-8")


def main() -> None:
    args = parse_args()
    initialized_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    mapping = {
        "{{REPOSITORY}}": args.repository,
        "{{PROJECT_NAME}}": args.project_name,
        "{{PROJECT_TYPE}}": args.project_type,
        "{{OWNER}}": args.owner,
        "{{CANONICAL_BRANCH}}": args.canonical_branch,
        "{{INITIALIZED_AT}}": initialized_at,
    }

    for path in ROOT.rglob("*"):
        if path.is_file():
            replace_in_file(path, mapping)

    # A generated client must not inherit the source's privileged login list.
    entry_policy_path = ROOT / ".governance" / "repository-entry-gates.json"
    if (ROOT / ".template-source").is_file() and entry_policy_path.is_file():
        from repository_entry_router import prepare_client_entry_policy
        entry_policy = prepare_client_entry_policy(
            json.loads(entry_policy_path.read_text(encoding="utf-8")), args.repository
        )
        entry_policy_path.write_text(json.dumps(entry_policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    reconstruction_path = ROOT / ".governance/agent-reconstruction-skeleton.json"
    if (ROOT / ".template-source").is_file() and reconstruction_path.is_file():
        from gacr_agent_reconstruction import project_client_manifest
        reconstruction = project_client_manifest(json.loads(reconstruction_path.read_text(encoding="utf-8")))
        reconstruction_path.write_text(json.dumps(reconstruction, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    profile_path = ROOT / ".governance" / "profile.json"
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    profile.update({
        "template_source": False,
        "initialized": True,
        "repository": args.repository,
        "project_name": args.project_name,
        "project_type": args.project_type,
        "owner": args.owner,
        "canonical_branch": args.canonical_branch,
        "initialized_at": initialized_at,
        "initialization_mode": "TEMPLATE_BOOTSTRAP",
    })
    profile_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    project_profile_path = ROOT / ".governance" / "project-profile.json"
    project_profile = json.loads(project_profile_path.read_text(encoding="utf-8"))
    project_profile["repository"] = args.repository
    if args.project_profile:
        project_profile["selected_profile"] = args.project_profile
        project_profile["selection_status"] = "SELECTED"
    project_profile_path.write_text(
        json.dumps(project_profile, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    infrastructure_path = ROOT / ".governance" / "infrastructure-intent.json"
    infrastructure = json.loads(infrastructure_path.read_text(encoding="utf-8"))
    infrastructure["repository"] = args.repository
    infrastructure.setdefault("github_binding", {})["repository"] = args.repository
    infrastructure_path.write_text(
        json.dumps(infrastructure, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    scope_path = ROOT / ".governance" / "repository-scope-policy.json"
    scope = json.loads(scope_path.read_text(encoding="utf-8"))
    repository_owner = args.repository.split("/", 1)[0]
    scope["current_repository_scope"] = args.repository_scope
    scope["target_owner"] = repository_owner
    scope["target_scope"] = args.repository_scope
    scope_path.write_text(
        json.dumps(scope, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    control_plane_path = ROOT / ".governance" / "control-plane-policy.json"
    control_plane = json.loads(control_plane_path.read_text(encoding="utf-8"))
    control_plane["current_role"] = control_plane["client_role_after_instantiation"]
    control_plane["client_repository"] = args.repository
    control_plane_path.write_text(
        json.dumps(control_plane, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    def _read_json(path: Path) -> dict:
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_json(path: Path, value: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def _head() -> str:
        value = os.getenv("GITHUB_SHA")
        if value:
            return value
        cp = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=False)
        return cp.stdout.strip() if cp.returncode == 0 else "UNKNOWN"

    input_head = _head()

    bootstrap_state_path = ROOT / ".governance" / "bootstrap-state.json"
    bootstrap_state = _read_json(bootstrap_state_path)
    bootstrap_state.update({
        "status": "INITIALIZED_PENDING_ATTESTATION",
        "initialized": True,
        "repository": args.repository,
        "canonical_branch": args.canonical_branch,
        "bootstrap_revision": int(bootstrap_state.get("bootstrap_revision", 0)) + 1,
        "last_receipt": ".governance/bootstrap-receipt.json",
    })
    _write_json(bootstrap_state_path, bootstrap_state)

    receipt = {
        "schema_version": "1.0.0",
        "repository": args.repository,
        "project_name": args.project_name,
        "project_type": args.project_type,
        "owner": args.owner,
        "canonical_branch": args.canonical_branch,
        "bootstrap_revision": bootstrap_state["bootstrap_revision"],
        "initialized": True,
        "validation": "PENDING_ATTESTATION",
        "input_head_sha": input_head,
        "initialization_commit_sha": None,
        "template_repository": "chainsolutions-wealthtech/Governed-Repository-Template",
        "template_revision": None,
        "generated_at": initialized_at,
        "next_action": "DISCOVER_PROJECT_BASELINE",
    }
    _write_json(ROOT / ".governance" / "bootstrap-receipt.json", receipt)

    memory_path = ROOT / ".governance" / "canonical-memory" / "current.json"
    memory = _read_json(memory_path)
    memory.update({
        "repository": args.repository,
        "canonical_branch": args.canonical_branch,
        "canonical_revision": max(1, int(memory.get("canonical_revision", 0))),
        "work_revision": max(1, int(memory.get("work_revision", 0))),
        "observed_head_sha": input_head,
        "next_action": "DISCOVER_PROJECT_BASELINE",
        "freshness": "INITIALIZED_PENDING_ATTESTATION",
        "blockers": [],
    })
    _write_json(memory_path, memory)

    work_path = ROOT / ".governance" / "work" / "work-items.json"
    work = _read_json(work_path)
    items = list(work.get("items", []))
    for item in items:
        if item.get("work_item_id") == "WORK-INIT-001":
            item["status"] = "DONE"
    if not any(item.get("work_item_id") == "WORK-DISCOVER-001" for item in items):
        items.append({
            "work_item_id": "WORK-DISCOVER-001",
            "title": "Discover and capture the project baseline",
            "status": "READY",
            "priority": 900,
            "sequence": 2,
            "dependencies": ["WORK-INIT-001"],
            "collision_domains": ["governance-state"],
            "next_action": "DISCOVER_PROJECT_BASELINE",
        })
    work["revision"] = int(work.get("revision", 0)) + 1
    work["items"] = items
    _write_json(work_path, work)

    relay_config_path = ROOT / ".governance" / "agent-relay" / "config.json"
    if relay_config_path.exists():
        relay_config = _read_json(relay_config_path)
        host_bridge = relay_config.setdefault("host_issue_bridge", {})
        host_bridge["issue_number"] = None
        host_bridge["source_issue_number_distributed"] = False
        host_bridge["client_issue_strategy"] = "TITLE_FALLBACK_UNTIL_LOCAL_NUMBER_BOUND"
        function_gate = relay_config.setdefault("gscc_function_exposure_gate", {})
        function_gate["issue_number"] = None
        function_gate["source_issue_number_distributed"] = False
        function_gate["client_issue_strategy"] = "DISABLED_UNTIL_LOCAL_NUMBER_BOUND"
        _write_json(relay_config_path, relay_config)

    source_snapshot_path = ROOT / ".governance" / "control-plane-state" / "mcp-capability-snapshot.json"
    if source_snapshot_path.exists():
        portable_snapshot = build_portable_capability_projection(_read_json(source_snapshot_path))
        _write_json(ROOT / ".governance" / "gscc" / "mcp-capability-snapshot.json", portable_snapshot)

    marker = ROOT / ".template-source"
    if marker.exists():
        marker.unlink()

    for relative in control_plane.get("source_only_paths", []):
        source_only = ROOT / relative
        if source_only.is_file() or source_only.is_symlink():
            source_only.unlink()
        elif source_only.is_dir():
            shutil.rmtree(source_only)

    unresolved = []
    pattern = re.compile(r"\{\{[A-Z0-9_]+\}\}")
    for path in ROOT.rglob("*"):
        if not path.is_file() or path in EXCLUDED or path.suffix not in TEXT_SUFFIXES:
            continue
        hits = sorted(set(pattern.findall(path.read_text(encoding="utf-8"))))
        if hits:
            unresolved.append((str(path.relative_to(ROOT)), hits))

    if unresolved:
        print("Initialization completed with unresolved placeholders:")
        for path, hits in unresolved:
            print(f"- {path}: {', '.join(hits)}")
        raise SystemExit(2)

    print(f"Governance initialized for {args.repository}")
    print("Next: complete PROJECT_CONTEXT.md, docs/ARCHITECTURE.md, ACCEPTANCE_CRITERIA.md and NEXT_ACTION.md")


if __name__ == "__main__":
    main()
