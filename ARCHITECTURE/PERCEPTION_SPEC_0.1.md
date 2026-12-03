# HAI ĐẤT DOTS — Multimodal Perception Specification (`PERCEPTION_SPEC_0.1`)

- **Version:** `0.1.0`
- **Status:** `SPECIFIED` + `IMPLEMENTED` (Development / Local-First Edge reference)
- **Depends On:** `FOUNDATION_SPEC_0.1.md`, `CNS_SPEC_0.1.md`, `PNS_SPEC_0.1.md`, `DCL 3.0.0`
- **DCL Reference Module:** `NEURAL_SYSTEM/perception_multimodal_0_1.dcog`

---

## 1. Purpose & Invariants

`PERCEPTION 0.1` normalizes five input modalities into a unified, provenance-tracked, epistemically governed `PerceptRecord`:

| Modality | Adapter | Extracted Structural Metadata |
|---|---|---|
| `TEXT` | `ingest_text` | `char_count`, `word_count`, `language_hint`, `content_sha256` |
| `IMAGE` | `ingest_image` | `format` (PNG/JPEG/WEBP/RAW), `byte_length`, `width`, `height`, `content_sha256` |
| `AUDIO` | `ingest_audio` | `format` (WAV/OGG/MP3/PCM), `byte_length`, `sample_rate_hz`, `duration_ms`, `content_sha256` |
| `VIDEO` | `ingest_video` | `format` (MP4/WEBM/RAW), `byte_length`, `fps`, `duration_ms`, `content_sha256` |
| `SENSOR` | `ingest_sensor` | `metric`, `value`, `unit`, `content_sha256` |

### Non-Negotiable Governance Rules
1. **Mandatory Provenance:** Every percept MUST carry a canonical `source_id` (`hd-dots:...`), `occurred_at`, `classification`, and `content_sha256`. Missing provenance is rejected fail-closed.
2. **No Auto-Verification (`CNS-AC-02 / 03`):** Raw ingested percepts ALWAYS enter `EvidenceRegistry` as `EpistemicState.OBSERVED` — never directly `VERIFIED`.
3. **Explicit Verification & Contradiction Preservation:** Verification requires an explicit verification procedure and supporting evidence; conflicting percepts are marked `DISPUTED` rather than silently discarded.
4. **Full Auditability:** Every ingestion, rejection, verification, and dispute appends a SHA-256 hash-chained record to `AuditLog`.
