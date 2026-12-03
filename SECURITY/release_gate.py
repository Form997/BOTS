"""HAI DAT DOTS Automated Security Scanner & Release Candidate Gate (Foundation Spec §16-17)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from DCL.dcl_build import build_workspace

# High-confidence secret/private-key patterns forbidden in source control (Foundation §5, §14.3).
_SECRET_PATTERNS = [
    ("PRIVATE_KEY_HEADER", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("GITHUB_PAT", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GENERIC_BEARER_JWT", re.compile(r"\bBearer\s+eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
]

_SKIP_DIRS = {".git", "build", "target", "__pycache__", ".venv", "venv"}
_SCAN_EXTS = {".dcog", ".py", ".rs", ".json", ".md", ".yml", ".yaml", ".toml"}


def scan_text_for_secrets(text: str, *, source_label: str) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        for rule_name, pattern in _SECRET_PATTERNS:
            if pattern.search(line):
                findings.append(
                    {
                        "rule": rule_name,
                        "source": source_label,
                        "line": line_no,
                    }
                )
    return findings


def scan_repository_secrets(repo_root: Path = _REPO_ROOT) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    for path in sorted(repo_root.rglob("*")):
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.suffix.lower() not in _SCAN_EXTS:
            continue
        rel = path.relative_to(repo_root).as_posix()
        # Do not flag the regex definition itself inside this scanner file.
        if rel == "SECURITY/release_gate.py":
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        findings.extend(scan_text_for_secrets(content, source_label=rel))
    return findings


def _git_head_commit(repo_root: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(repo_root), text=True
        ).strip()
        return out
    except Exception:  # noqa: BLE001
        return "UNKNOWN"


def generate_release_candidate(
    repo_root: Path = _REPO_ROOT,
    *,
    rc_version: str = "3.0.0-rc1",
    out_dir: Path | None = None,
) -> Dict[str, Any]:
    secret_findings = scan_repository_secrets(repo_root)
    target_build = out_dir or (repo_root / "build")
    dcl_manifest = build_workspace(
        repo_root=repo_root,
        out_dir=target_build / "dcb",
        verify_on_vm=True,
    )

    gate_passed = (
        len(secret_findings) == 0
        and all(a["vm_verified"] for a in dcl_manifest["artifacts"])
    )

    rc_report = {
        "rc_version": rc_version,
        "source_commit": _git_head_commit(repo_root),
        "profile": "development",
        "dcl_version": dcl_manifest["dcl_version"],
        "bytecode_format": dcl_manifest["bytecode_format"],
        "vm": dcl_manifest["vm"],
        "module_count": dcl_manifest["module_count"],
        "secret_scan": {
            "status": "CLEAN" if not secret_findings else "BLOCKED",
            "findings": secret_findings,
        },
        "dcl_sbom": dcl_manifest["artifacts"],
        "automated_gate_passed": gate_passed,
        # Foundation §16 / ADR-004: Automated gates NEVER self-approve a release.
        "manager_approval": "PENDING",
    }

    rc_file = target_build / f"release_candidate_{rc_version}.json"
    rc_file.parent.mkdir(parents=True, exist_ok=True)
    rc_file.write_text(json.dumps(rc_report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return rc_report


def main() -> int:
    report = generate_release_candidate()
    if not report["automated_gate_passed"]:
        print(
            f"RELEASE GATE BLOCKED: secret_findings={len(report['secret_scan']['findings'])}",
            file=sys.stderr,
        )
        return 1
    print(
        f"Release Candidate {report['rc_version']} ready (commit={report['source_commit'][:8]}, "
        f"modules={report['module_count']}, secrets=CLEAN, manager_approval={report['manager_approval']})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
