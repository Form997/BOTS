"""HAI DAT DOTS — GOVERNANCE & SECURITY 0.2 Implementation (GOVERNANCE_SECURITY_SPEC_0.2).

Zero-dependency Python 3.11 stdlib reference implementation of:
- RFC 6238 TOTP MFA with per-window replay protection
- Internal Node PKI with signed certificates and instant CRL revocation
- Artifact SHA-256 + HMAC-SHA256 signing and tamper verification
- MFA-gated Human Manager Approval Board with immutable payload binding (CNS-AC-06)
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import struct
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set, Tuple

from CORE.dots_foundation import AuditLog, RiskClass, generate_canonical_id


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _canonical_hash(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class TotpMfaProvider:
    """RFC 6238 6-digit TOTP MFA provider with replay protection."""

    def __init__(self, *, step_seconds: int = 30, digits: int = 6) -> None:
        self.step_seconds = step_seconds
        self.digits = digits
        self._secrets: Dict[str, bytes] = {}
        self._used_windows: Set[Tuple[str, int]] = set()

    def enroll_manager(self, manager_id: str, *, secret_bytes: Optional[bytes] = None) -> bytes:
        sec = secret_bytes or secrets.token_bytes(20)
        self._secrets[manager_id] = sec
        return sec

    def _hotp(self, secret: bytes, counter: int) -> str:
        msg = struct.pack(">Q", counter)
        digest = hmac.new(secret, msg, hashlib.sha1).digest()
        offset = digest[-1] & 0x0F
        code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**self.digits)
        return f"{code_int:0{self.digits}d}"

    def generate_code(self, manager_id: str, *, timestamp: Optional[float] = None) -> str:
        if manager_id not in self._secrets:
            raise KeyError(f"Manager '{manager_id}' is not enrolled in TOTP MFA.")
        ts = time.time() if timestamp is None else timestamp
        counter = int(ts // self.step_seconds)
        return self._hotp(self._secrets[manager_id], counter)

    def verify_code(
        self,
        manager_id: str,
        code: str,
        *,
        timestamp: Optional[float] = None,
        drift_windows: int = 1,
    ) -> bool:
        secret = self._secrets.get(manager_id)
        if secret is None or not code:
            return False
        ts = time.time() if timestamp is None else timestamp
        base_counter = int(ts // self.step_seconds)
        for delta in range(-drift_windows, drift_windows + 1):
            window = base_counter + delta
            if (manager_id, window) in self._used_windows:
                continue
            expected = self._hotp(secret, window)
            if hmac.compare_digest(expected, code.strip()):
                self._used_windows.add((manager_id, window))
                return True
        return False


@dataclass(frozen=True)
class NodeCertificate:
    cert_id: str
    subject_id: str
    issuer_id: str
    issued_at_epoch: float
    expires_at_epoch: float
    signature_hex: str


class InternalPkiAuthority:
    """Internal PKI Certificate Authority with CRL revocation for Development/Edge nodes."""

    def __init__(
        self,
        *,
        issuer_id: str = "hd-dots:pki:root-dev",
        root_key: Optional[bytes] = None,
        audit_log: Optional[AuditLog] = None,
        policy_version: str = "0.2.0",
    ) -> None:
        self.issuer_id = issuer_id
        self._root_key = root_key or secrets.token_bytes(32)
        self.audit = audit_log
        self.policy_version = policy_version
        self._certs: Dict[str, NodeCertificate] = {}
        self._revoked_cert_ids: Set[str] = set()

    def _sign_fields(self, cert_id: str, subject_id: str, issued: float, expires: float) -> str:
        body = f"{cert_id}|{subject_id}|{self.issuer_id}|{int(issued)}|{int(expires)}".encode("utf-8")
        return hmac.new(self._root_key, body, hashlib.sha256).hexdigest()

    def issue_certificate(
        self,
        subject_id: str,
        *,
        ttl_seconds: int = 86400,
        now_epoch: Optional[float] = None,
    ) -> NodeCertificate:
        now = time.time() if now_epoch is None else now_epoch
        expires = now + ttl_seconds
        cert_id = generate_canonical_id("cert")
        sig = self._sign_fields(cert_id, subject_id, now, expires)
        cert = NodeCertificate(
            cert_id=cert_id,
            subject_id=subject_id,
            issuer_id=self.issuer_id,
            issued_at_epoch=now,
            expires_at_epoch=expires,
            signature_hex=sig,
        )
        self._certs[cert_id] = cert
        if self.audit and self.audit.available:
            self.audit.append(
                event_type="security.pki.cert_issued",
                actor_id=self.issuer_id,
                correlation_id=generate_canonical_id("corr"),
                target_id=cert_id,
                outcome="ISSUED",
                policy_version=self.policy_version,
                details={"subject_id": subject_id},
            )
        return cert

    def revoke_certificate(self, cert_id: str, *, manager_id: str, reason: str) -> None:
        self._revoked_cert_ids.add(cert_id)
        if self.audit and self.audit.available:
            self.audit.append(
                event_type="security.pki.cert_revoked",
                actor_id=manager_id,
                correlation_id=generate_canonical_id("corr"),
                target_id=cert_id,
                outcome="REVOKED",
                policy_version=self.policy_version,
                details={"reason": reason},
            )

    def verify_certificate(self, cert: NodeCertificate, *, now_epoch: Optional[float] = None) -> bool:
        now = time.time() if now_epoch is None else now_epoch
        if cert.cert_id in self._revoked_cert_ids:
            return False
        if now < cert.issued_at_epoch or now > cert.expires_at_epoch:
            return False
        expected = self._sign_fields(cert.cert_id, cert.subject_id, cert.issued_at_epoch, cert.expires_at_epoch)
        return hmac.compare_digest(expected, cert.signature_hex)


@dataclass(frozen=True)
class ArtifactSignature:
    artifact_name: str
    artifact_sha256: str
    signer_id: str
    signed_at: str
    signature_hex: str


class ArtifactSigner:
    """Signs and verifies .dcb / .dcogm / snapshot artifacts against tampering."""

    def __init__(self, *, signer_id: str = "hd-dots:signer:dev-edge", signing_key: Optional[bytes] = None) -> None:
        self.signer_id = signer_id
        self._key = signing_key or secrets.token_bytes(32)

    def sign_bytes(self, artifact_name: str, data: bytes) -> ArtifactSignature:
        digest = hashlib.sha256(data).hexdigest()
        signed_at = _now_iso()
        msg = f"{artifact_name}|{digest}|{self.signer_id}|{signed_at}".encode("utf-8")
        sig = hmac.new(self._key, msg, hashlib.sha256).hexdigest()
        return ArtifactSignature(
            artifact_name=artifact_name,
            artifact_sha256=digest,
            signer_id=self.signer_id,
            signed_at=signed_at,
            signature_hex=sig,
        )

    def verify_bytes(self, data: bytes, signature: ArtifactSignature) -> bool:
        actual_digest = hashlib.sha256(data).hexdigest()
        if not hmac.compare_digest(actual_digest, signature.artifact_sha256):
            return False
        msg = f"{signature.artifact_name}|{signature.artifact_sha256}|{signature.signer_id}|{signature.signed_at}".encode("utf-8")
        expected_sig = hmac.new(self._key, msg, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected_sig, signature.signature_hex)


@dataclass
class StagedBoardCommand:
    command_id: str
    action: str
    target: str
    risk_class: RiskClass
    payload: Dict[str, Any]
    payload_sha256: str
    status: str = "PENDING"
    approval_id: Optional[str] = None
    approved_by: Optional[str] = None
    approved_payload_sha256: Optional[str] = None


class GovernedApprovalBoard:
    """Human Manager command approval board enforcing TOTP MFA for R3 and payload binding."""

    def __init__(
        self,
        *,
        manager_ids: Set[str],
        mfa: TotpMfaProvider,
        audit_log: AuditLog,
        policy_version: str = "0.2.0",
    ) -> None:
        self.manager_ids = set(manager_ids)
        self.mfa = mfa
        self.audit = audit_log
        self.policy_version = policy_version
        self._commands: Dict[str, StagedBoardCommand] = {}

    def stage_command(
        self,
        *,
        action: str,
        target: str,
        risk_class: RiskClass,
        payload: Dict[str, Any],
    ) -> StagedBoardCommand:
        cmd_id = generate_canonical_id("cmd")
        cmd = StagedBoardCommand(
            command_id=cmd_id,
            action=action,
            target=target,
            risk_class=risk_class,
            payload=dict(payload),
            payload_sha256=_canonical_hash(payload),
        )
        self._commands[cmd_id] = cmd
        return cmd

    def approve_command(
        self,
        command_id: str,
        *,
        manager_id: str,
        mfa_code: Optional[str] = None,
        timestamp: Optional[float] = None,
    ) -> StagedBoardCommand:
        if manager_id not in self.manager_ids:
            raise PermissionError(f"Actor '{manager_id}' lacks Human Manager authority.")
        cmd = self._commands[command_id]
        if cmd.risk_class == RiskClass.R3:
            if not mfa_code or not self.mfa.verify_code(manager_id, mfa_code, timestamp=timestamp):
                self.audit.append(
                    event_type="security.approval.mfa_denied",
                    actor_id=manager_id,
                    correlation_id=generate_canonical_id("corr"),
                    target_id=command_id,
                    outcome="DENIED_MFA",
                    policy_version=self.policy_version,
                    details={"risk_class": cmd.risk_class.value},
                )
                raise PermissionError("R3 command approval denied: valid TOTP MFA code required.")
        cmd.status = "APPROVED"
        cmd.approval_id = generate_canonical_id("approval")
        cmd.approved_by = manager_id
        cmd.approved_payload_sha256 = _canonical_hash(cmd.payload)
        self.audit.append(
            event_type="security.approval.granted",
            actor_id=manager_id,
            correlation_id=generate_canonical_id("corr"),
            target_id=command_id,
            outcome="APPROVED",
            policy_version=self.policy_version,
            details={"approval_id": cmd.approval_id, "risk_class": cmd.risk_class.value},
        )
        return cmd

    def can_execute(self, command_id: str) -> Tuple[bool, str]:
        cmd = self._commands.get(command_id)
        if cmd is None:
            return False, "UNKNOWN_COMMAND"
        if cmd.status != "APPROVED" or not cmd.approval_id:
            return False, "NOT_APPROVED"
        current_hash = _canonical_hash(cmd.payload)
        if current_hash != cmd.approved_payload_sha256:
            cmd.status = "BINDING_INVALIDATED"
            return False, "APPROVAL_BINDING_MUTATED"
        return True, "ALLOW"
