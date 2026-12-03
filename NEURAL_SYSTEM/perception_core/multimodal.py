"""HAI DAT DOTS — PERCEPTION 0.1 Multimodal Adapters (Text, Image, Audio, Video, Sensor).

Enforces PERCEPTION_SPEC_0.1:
- Mandatory canonical provenance (`hd-dots:...`) and SHA-256 content digest on every percept.
- Every raw percept enters EvidenceRegistry as EpistemicState.OBSERVED (never auto-verified).
- Supports explicit verification (`verify_percept`) and contradiction preservation (`mark_disputed`).
- Pure Python 3.11 stdlib (zero external dependencies).
"""

from __future__ import annotations

import hashlib
import json
import struct
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from CORE.dots_foundation import (
    AuditLog,
    DataClassification,
    EpistemicState,
    EvidenceClaim,
    EvidenceRegistry,
    generate_canonical_id,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class Modality(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    SENSOR = "sensor"


@dataclass
class PerceptRecord:
    percept_id: str
    modality: Modality
    source_id: str
    content_sha256: str
    byte_length: int
    classification: DataClassification
    epistemic_state: EpistemicState
    claim_id: str
    summary: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    occurred_at: str = field(default_factory=_now_iso)


def _detect_image_meta(raw: bytes) -> Dict[str, Any]:
    meta: Dict[str, Any] = {"format": "RAW", "byte_length": len(raw)}
    if raw.startswith(b"\x89PNG\r\n\x1a\n") and len(raw) >= 24:
        w, h = struct.unpack(">II", raw[16:24])
        meta.update({"format": "PNG", "width": w, "height": h})
    elif raw.startswith(b"\xff\xd8\xff"):
        meta["format"] = "JPEG"
    elif raw.startswith(b"RIFF") and raw[8:12] == b"WEBP":
        meta["format"] = "WEBP"
    return meta


def _detect_audio_meta(raw: bytes, *, sample_rate_hz: Optional[int], duration_ms: Optional[int]) -> Dict[str, Any]:
    meta: Dict[str, Any] = {"format": "PCM", "byte_length": len(raw)}
    if raw.startswith(b"RIFF") and raw[8:12] == b"WAVE" and len(raw) >= 28:
        sr = struct.unpack("<I", raw[24:28])[0]
        meta.update({"format": "WAV", "sample_rate_hz": sr})
    elif raw.startswith(b"OggS"):
        meta["format"] = "OGG"
    elif raw.startswith(b"ID3") or (len(raw) >= 2 and raw[0] == 0xFF and (raw[1] & 0xE0) == 0xE0):
        meta["format"] = "MP3"
    if sample_rate_hz is not None:
        meta["sample_rate_hz"] = sample_rate_hz
    if duration_ms is not None:
        meta["duration_ms"] = duration_ms
    return meta


def _detect_video_meta(raw: bytes, *, fps: Optional[float], duration_ms: Optional[int]) -> Dict[str, Any]:
    meta: Dict[str, Any] = {"format": "RAW_VIDEO", "byte_length": len(raw)}
    if len(raw) >= 12 and raw[4:8] == b"ftyp":
        meta["format"] = "MP4"
    elif raw.startswith(b"\x1a\x45\xdf\xa3"):
        meta["format"] = "WEBM"
    if fps is not None:
        meta["fps"] = fps
    if duration_ms is not None:
        meta["duration_ms"] = duration_ms
    return meta


class MultimodalPerceptionPipeline:
    """Ingests text, image, audio, video, and sensor percepts with provenance and epistemic rigor."""

    def __init__(
        self,
        *,
        evidence: EvidenceRegistry,
        audit_log: AuditLog,
        policy_version: str = "0.1.0",
    ) -> None:
        self.evidence = evidence
        self.audit = audit_log
        self.policy_version = policy_version
        self._percepts: Dict[str, PerceptRecord] = {}

    def _validate_provenance(self, source_id: str, raw_bytes: bytes) -> str:
        if not source_id or not source_id.startswith("hd-dots:"):
            raise ValueError(f"Invalid provenance source_id '{source_id}': must start with 'hd-dots:'.")
        if not raw_bytes:
            raise ValueError("Empty perception payload rejected fail-closed.")
        return hashlib.sha256(raw_bytes).hexdigest()

    def _register_percept(
        self,
        *,
        modality: Modality,
        source_id: str,
        raw_bytes: bytes,
        summary: str,
        metadata: Dict[str, Any],
        classification: DataClassification,
    ) -> PerceptRecord:
        if not self.audit.available:
            raise RuntimeError("Audit subsystem unavailable — Perception fail-closed.")
        digest = self._validate_provenance(source_id, raw_bytes)
        percept_id = generate_canonical_id("percept")
        claim = EvidenceClaim(
            claim_id=generate_canonical_id("claim"),
            proposition=f"[{modality.value}] {summary}",
            epistemic_state=EpistemicState.OBSERVED,
            source_ids=[source_id],
            recorded_at=_now_iso(),
            confidence=1.0,
        )
        self.evidence.register(claim)
        rec = PerceptRecord(
            percept_id=percept_id,
            modality=modality,
            source_id=source_id,
            content_sha256=digest,
            byte_length=len(raw_bytes),
            classification=classification,
            epistemic_state=EpistemicState.OBSERVED,
            claim_id=claim.claim_id,
            summary=summary,
            metadata=metadata,
        )
        self._percepts[percept_id] = rec
        self.audit.append(
            event_type="perception.ingested",
            actor_id=source_id,
            correlation_id=generate_canonical_id("corr"),
            target_id=percept_id,
            outcome="OBSERVED",
            policy_version=self.policy_version,
            details={
                "modality": modality.value,
                "content_sha256": digest,
                "claim_id": claim.claim_id,
                "classification": classification.value,
            },
        )
        return rec

    def ingest_text(
        self,
        text: str,
        *,
        source_id: str,
        language_hint: str = "vi-VN",
        classification: DataClassification = DataClassification.INTERNAL,
    ) -> PerceptRecord:
        clean = text.strip()
        raw = clean.encode("utf-8")
        meta = {
            "char_count": len(clean),
            "word_count": len(clean.split()),
            "language_hint": language_hint,
        }
        return self._register_percept(
            modality=Modality.TEXT,
            source_id=source_id,
            raw_bytes=raw,
            summary=clean[:140],
            metadata=meta,
            classification=classification,
        )

    def ingest_image(
        self,
        image_bytes: bytes,
        *,
        source_id: str,
        caption_hint: str = "image frame",
        classification: DataClassification = DataClassification.INTERNAL,
    ) -> PerceptRecord:
        meta = _detect_image_meta(image_bytes)
        return self._register_percept(
            modality=Modality.IMAGE,
            source_id=source_id,
            raw_bytes=image_bytes,
            summary=f"{caption_hint} ({meta['format']}, {len(image_bytes)}B)",
            metadata=meta,
            classification=classification,
        )

    def ingest_audio(
        self,
        audio_bytes: bytes,
        *,
        source_id: str,
        sample_rate_hz: Optional[int] = None,
        duration_ms: Optional[int] = None,
        classification: DataClassification = DataClassification.INTERNAL,
    ) -> PerceptRecord:
        meta = _detect_audio_meta(audio_bytes, sample_rate_hz=sample_rate_hz, duration_ms=duration_ms)
        return self._register_percept(
            modality=Modality.AUDIO,
            source_id=source_id,
            raw_bytes=audio_bytes,
            summary=f"audio segment ({meta['format']}, {len(audio_bytes)}B)",
            metadata=meta,
            classification=classification,
        )

    def ingest_video(
        self,
        video_bytes: bytes,
        *,
        source_id: str,
        fps: Optional[float] = None,
        duration_ms: Optional[int] = None,
        classification: DataClassification = DataClassification.INTERNAL,
    ) -> PerceptRecord:
        meta = _detect_video_meta(video_bytes, fps=fps, duration_ms=duration_ms)
        return self._register_percept(
            modality=Modality.VIDEO,
            source_id=source_id,
            raw_bytes=video_bytes,
            summary=f"video clip ({meta['format']}, {len(video_bytes)}B)",
            metadata=meta,
            classification=classification,
        )

    def ingest_sensor(
        self,
        *,
        metric: str,
        value: float,
        unit: str,
        source_id: str,
        classification: DataClassification = DataClassification.INTERNAL,
    ) -> PerceptRecord:
        payload = {"metric": metric, "value": value, "unit": unit}
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return self._register_percept(
            modality=Modality.SENSOR,
            source_id=source_id,
            raw_bytes=raw,
            summary=f"{metric}={value} {unit}",
            metadata=payload,
            classification=classification,
        )

    def verify_percept(
        self,
        percept_id: str,
        *,
        verifier_id: str,
        supporting_evidence_ids: List[str],
        verification_method: str,
    ) -> PerceptRecord:
        if not supporting_evidence_ids:
            raise ValueError("Verification requires at least one supporting evidence ID.")
        rec = self._percepts[percept_id]
        claim = self.evidence.get(rec.claim_id)
        if claim is None:
            raise KeyError(rec.claim_id)
        claim.transition(
            to_state=EpistemicState.INFERRED,
            initiated_by=verifier_id,
            reason=f"pre-verify staging ({verification_method})",
            evidence_ids=supporting_evidence_ids,
            policy_version=self.policy_version,
        )
        claim.transition(
            to_state=EpistemicState.VERIFIED,
            initiated_by=verifier_id,
            reason=verification_method,
            evidence_ids=supporting_evidence_ids,
            policy_version=self.policy_version,
            verification_procedure=verification_method,
        )
        rec.epistemic_state = EpistemicState.VERIFIED
        self.audit.append(
            event_type="perception.verified",
            actor_id=verifier_id,
            correlation_id=generate_canonical_id("corr"),
            target_id=percept_id,
            outcome="VERIFIED",
            policy_version=self.policy_version,
            details={"method": verification_method, "supporting_count": len(supporting_evidence_ids)},
        )
        return rec

    def mark_disputed(self, percept_a_id: str, percept_b_id: str, *, actor_id: str) -> None:
        pa = self._percepts[percept_a_id]
        pb = self._percepts[percept_b_id]
        self.evidence.mark_contradiction(
            pa.claim_id,
            pb.claim_id,
            initiated_by=actor_id,
            policy_version=self.policy_version,
        )
        pa.epistemic_state = EpistemicState.DISPUTED
        pb.epistemic_state = EpistemicState.DISPUTED
        self.audit.append(
            event_type="perception.disputed",
            actor_id=actor_id,
            correlation_id=generate_canonical_id("corr"),
            target_id=f"{percept_a_id}|{percept_b_id}",
            outcome="DISPUTED",
            policy_version=self.policy_version,
            details={"claim_a": pa.claim_id, "claim_b": pb.claim_id},
        )

    def get(self, percept_id: str) -> Optional[PerceptRecord]:
        return self._percepts.get(percept_id)
