"""HAI DAT DOTS V3 Phase 1 — Autonomous Thinking, Persistent Memory & Governed Dialogue Engine.

Enforces:
- DCL-G-04: Affect (V,R,I,N,S) shapes tone and expression only; never alters E_BANK truth.
- Foundation §7: Autonomous R0/R1 conversation & memory consolidation; R3 remains Manager-gated.
- Zero external dependencies (pure Python 3.11 stdlib). Optional local/remote OpenAI-compatible
  LLM routing when DOTS_LLM_URL is explicitly configured by the Human Manager.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from CORE.dots_foundation import (
    DataClassification,
    EpistemicState,
    generate_canonical_id,
)
from CORE.manager_console import ManagerGovernanceConsole
from MEMORY.dots_memory import MemoryClass, MemoryRecord

DIALOGUE_SCOPE = "scope:dialogue:v3"


@dataclass
class CognitiveTurnResult:
    thought: str
    reply: str
    affect: Dict[str, float]
    gesture: str
    memories_recalled: List[Dict[str, Any]]
    memory_saved_id: str
    fact_saved_id: Optional[str]
    source_engine: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "thought": self.thought,
            "reply": self.reply,
            "affect": self.affect,
            "gesture": self.gesture,
            "memories_recalled": self.memories_recalled,
            "memory_saved_id": self.memory_saved_id,
            "fact_saved_id": self.fact_saved_id,
            "source_engine": self.source_engine,
        }


def _tokenize(text: str) -> set[str]:
    return {w for w in re.findall(r"[0-9a-zA-ZÀ-ỹ]+", text.lower()) if len(w) >= 2}


def _extract_explicit_fact(message: str) -> Optional[str]:
    """Detect user statements meant to be remembered long-term as semantic memory."""
    patterns = (
        r"(?:tên\s+(?:tôi|mình|anh|em)\s+là|gọi\s+(?:tôi|mình)\s+là)\s+([^\.!?\n]+)",
        r"(?:my\s+name\s+is|call\s+me)\s+([^\.!?\n]+)",
        r"(?:hãy\s+nhớ|nhớ\s+rằng|ghi\s+nhớ|remember\s+that|remember)\s*:?\s+([^\n]+)",
        r"(?:tôi\s+thích|mình\s+thích|i\s+like)\s+([^\.!?\n]+)",
    )
    for pat in patterns:
        m = re.search(pat, message, flags=re.IGNORECASE)
        if m:
            return message.strip()
    return None


def _compute_affect(message: str, *, emergency_stopped: bool) -> Dict[str, float]:
    if emergency_stopped:
        return {"V": -0.60, "R": 0.85, "I": 0.90, "N": 0.20, "S": 0.95}
    low = message.lower()
    if any(k in low for k in ("cảm ơn", "tuyệt", "đẹp", "vip", "hay", "chào", "hello", "great", "love")):
        return {"V": 0.82, "R": 0.58, "I": 0.72, "N": 0.55, "S": 0.65}
    if any(k in low for k in ("lỗi", "xấu", "chậm", "nguy", "cảnh báo", "bug", "error", "stop")):
        return {"V": -0.25, "R": 0.72, "I": 0.85, "N": 0.45, "S": 0.80}
    if any(k in low for k in ("nhớ", "ký ức", "suy nghĩ", "tên", "remember", "memory", "think")):
        return {"V": 0.65, "R": 0.48, "I": 0.82, "N": 0.68, "S": 0.74}
    return {"V": 0.58, "R": 0.46, "I": 0.70, "N": 0.50, "S": 0.62}


def _try_optional_llm(
    *,
    message: str,
    lang: str,
    recalled: List[str],
    state_summary: str,
) -> Optional[str]:
    """Optional governed gateway call when DOTS_LLM_URL is explicitly configured."""
    llm_url = os.environ.get("DOTS_LLM_URL", "").strip()
    if not llm_url:
        return None
    model = os.environ.get("DOTS_LLM_MODEL", "llama3.2").strip()
    api_key = os.environ.get("DOTS_LLM_API_KEY", "").strip()
    sys_prompt = (
        "You are HAI DAT DOTS V3, a governed cognitive AI assistant. "
        "Reply concisely (1-3 sentences) in language "
        f"'{lang}'. Never claim to execute R3 actions without Manager approval. "
        f"Verified system state: {state_summary}. "
        f"Recalled memories: {'; '.join(recalled) if recalled else 'none'}."
    )
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": message},
        ],
        "temperature": 0.4,
        "max_tokens": 180,
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        req = urllib.request.Request(
            llm_url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        choices = data.get("choices") or []
        if choices and "message" in choices[0]:
            text = str(choices[0]["message"].get("content", "")).strip()
            if text:
                return text
    except Exception:  # noqa: BLE001
        return None
    return None


class CognitiveChatEngine:
    """Persistent autonomous thinking & memory engine backed by SqliteMemoryStore."""

    def __init__(self, console: ManagerGovernanceConsole) -> None:
        self.console = console

    def list_dialogue_memories(self, limit: int = 20) -> List[Dict[str, Any]]:
        recs = self.console.memory.retrieve(requester_scope=DIALOGUE_SCOPE)
        recs.sort(key=lambda r: r.created_at, reverse=True)
        return [
            {
                "memory_id": r.memory_id,
                "memory_class": r.memory_class.value,
                "content": r.content,
                "important": r.important,
                "epistemic_state": r.epistemic_state.value,
                "created_at": r.created_at,
            }
            for r in recs[:limit]
        ]

    def _recall_relevant(self, message: str, limit: int = 4) -> List[MemoryRecord]:
        all_recs = self.console.memory.retrieve(requester_scope=DIALOGUE_SCOPE)
        q_tokens = _tokenize(message)
        scored: List[tuple[float, MemoryRecord]] = []
        for rec in all_recs:
            r_tokens = _tokenize(rec.content)
            overlap = len(q_tokens & r_tokens)
            score = overlap * 2.0 + (1.5 if rec.important else 0.0) + (1.0 if rec.memory_class == MemoryClass.SEMANTIC else 0.0)
            scored.append((score, rec))
        scored.sort(key=lambda pair: (pair[0], pair[1].created_at), reverse=True)
        return [rec for score, rec in scored[:limit] if score > 0 or len(scored) <= limit]

    def process_message(self, message: str, *, lang: str = "vi-VN") -> CognitiveTurnResult:
        clean_msg = message.strip()
        corr_id = generate_canonical_id("corr")

        if self.console.emergency_stopped:
            return CognitiveTurnResult(
                thought="EMERGENCY_STOP active -> fail-closed (Foundation §7.4).",
                reply="Hệ thống đang ở trạng thái EMERGENCY STOP (fail-closed). Cần Manager khởi động lại mesh.",
                affect=_compute_affect(clean_msg, emergency_stopped=True),
                gesture="idle",
                memories_recalled=[],
                memory_saved_id="",
                fact_saved_id=None,
                source_engine="FAIL_CLOSED",
            )

        recalled_recs = self._recall_relevant(clean_msg, limit=4)
        recalled_summary = [
            {
                "memory_id": r.memory_id,
                "memory_class": r.memory_class.value,
                "content": r.content,
                "important": r.important,
            }
            for r in recalled_recs
        ]

        # 1. Persist semantic fact if the user shared something to remember
        fact_saved_id: Optional[str] = None
        extracted_fact = _extract_explicit_fact(clean_msg)
        if extracted_fact:
            fact_rec = MemoryRecord(
                memory_id=generate_canonical_id("mem"),
                memory_class=MemoryClass.SEMANTIC,
                content=extracted_fact,
                source_id="hd-dots:interface:avatar-studio",
                owner_scope=DIALOGUE_SCOPE,
                allowed_scopes={DIALOGUE_SCOPE, "scope:cns"},
                classification=DataClassification.INTERNAL,
                epistemic_state=EpistemicState.OBSERVED,
                important=True,
                confidence=0.95,
            )
            self.console.memory.ingest(fact_rec, correlation_id=corr_id)
            fact_saved_id = fact_rec.memory_id

        # 2. Compute bounded affect trajectory (Affect != Truth)
        affect = _compute_affect(clean_msg, emergency_stopped=False)

        # 3. Synthesize thought trace + governed R0/R1 reply
        rep = self.console.last_mesh_report
        unit_count = len(rep.execution_order) if rep else 0
        proposals_count = len(self.console.list_proposals())
        audit_ok = self.console.verify_audit_integrity()
        state_summary = f"units={unit_count}, proposals={proposals_count}, audit_sha256_ok={audit_ok}"

        low = clean_msg.lower()
        gesture = "nod"
        source_engine = "DCL_V3_LOCAL_COGNITIVE"

        llm_reply = _try_optional_llm(
            message=clean_msg,
            lang=lang,
            recalled=[r.content for r in recalled_recs],
            state_summary=state_summary,
        )

        if llm_reply:
            reply = llm_reply
            source_engine = "MODEL_GATEWAY_LLM"
            thought = f"Recalled {len(recalled_recs)} SQLite memories; routed through MODEL_GATEWAY LLM under R0/R1 bounds."
        elif fact_saved_id is not None:
            gesture = "wave"
            thought = f"Extracted persistent semantic fact ({fact_saved_id}) -> stored in SQLite WAL; updating A_BANK."
            if lang.startswith("en"):
                reply = f"Got it! I have saved that to my durable SQLite memory: \"{extracted_fact}\". I will remember it across sessions."
            else:
                reply = f"Tôi đã ghi nhớ bền vững vào bộ nhớ SQLite: \"{extracted_fact}\". Kể cả khi khởi động lại, tôi vẫn sẽ nhớ thông tin này."
        elif any(k in low for k in ("nhớ gì", "đã nhớ", "ký ức", "bộ nhớ", "tên tôi", "what do you remember", "my name")):
            thought = f"Queried SqliteMemoryStore ({len(recalled_recs)} relevant records) for user recall request."
            if recalled_recs:
                joined = "; ".join(r.content for r in recalled_recs[:3])
                reply = (
                    f"From my durable SQLite memory, I recall: {joined}."
                    if lang.startswith("en")
                    else f"Trong bộ nhớ SQLite bền vững, tôi đang nhớ: {joined}."
                )
            else:
                reply = (
                    "My dialogue memory is currently empty. Tell me your name or something to remember!"
                    if lang.startswith("en")
                    else "Hiện bộ nhớ hội thoại chưa có ghi chú nào. Bạn hãy nói \"hãy nhớ ...\" hoặc giới thiệu tên để tôi lưu lại nhé!"
                )
        elif any(k in low for k in ("đi bộ", "walk", "bước")):
            gesture = "walk"
            thought = "User requested locomotion demonstration -> toggling 3D human walk cycle (R1 safe)."
            reply = (
                "Activating natural 3D walking stride."
                if lang.startswith("en")
                else "Tôi đang kích hoạt dáng đi tự nhiên trên sân khấu 3D cho bạn xem."
            )
        elif any(k in low for k in ("chào", "hello", "hi", "xin chào")):
            gesture = "wave"
            thought = f"Greeting detected -> warm affect (V={affect['V']:.2f}), recalled {len(recalled_recs)} memories."
            mem_hint = f" Tôi vẫn nhớ: {recalled_recs[0].content}." if recalled_recs and recalled_recs[0].important else ""
            reply = (
                f"Hello Manager HAI DAT! All {unit_count} DCL modules and durable memory are online."
                if lang.startswith("en")
                else f"Xin chào Manager HAI ĐẤT! Toàn bộ {unit_count} module DCL V3 và bộ nhớ bền vững đang hoạt động.{mem_hint}"
            )
        elif any(k in low for k in ("trạng thái", "status", "hệ thống", "dcvm", "audit")):
            thought = f"Inspected live DCVM & SQLite AuditLog: {state_summary}."
            reply = (
                f"Live DCVM report: {unit_count} DCL modules active, {proposals_count} proposals in queue, SHA-256 audit chain {'verified' if audit_ok else 'WARNING'}."
                if lang.startswith("en")
                else f"Báo cáo trực tiếp từ DCVM: {unit_count} module .dcog đang chạy, có {proposals_count} đề xuất chờ quản trị, chuỗi Audit SHA-256 {'nguyên vẹn' if audit_ok else 'cảnh báo'}."
            )
        else:
            thought = (
                f"Autonomous R0/R1 reflection: matched {len(recalled_recs)} SQLite memories, "
                f"affect=(V={affect['V']:.2f}, R={affect['R']:.2f}), R3 actions kept locked."
            )
            mem_clause = (
                f" (Liên kết ký ức gần nhất: \"{recalled_recs[0].content}\")"
                if recalled_recs
                else ""
            )
            reply = (
                f"I reflected on \"{clean_msg}\" across {unit_count} DCL modules.{mem_clause}"
                if lang.startswith("en")
                else f"Tôi đã tự suy nghĩ về \"{clean_msg}\" dựa trên {unit_count} module DCL và lưu vào ký ức hội thoại.{mem_clause}"
            )

        # 4. Store episodic memory of this turn in SQLite
        ep_rec = MemoryRecord(
            memory_id=generate_canonical_id("mem"),
            memory_class=MemoryClass.EPISODIC,
            content=f"User: {clean_msg} | DOTS: {reply[:140]}",
            source_id="hd-dots:unit:autonomous-dialogue",
            owner_scope=DIALOGUE_SCOPE,
            allowed_scopes={DIALOGUE_SCOPE, "scope:cns"},
            classification=DataClassification.INTERNAL,
            epistemic_state=EpistemicState.OBSERVED,
            important=False,
            confidence=0.9,
        )
        self.console.memory.ingest(ep_rec, correlation_id=corr_id)

        self.console.audit.append(
            event_type="v3.cognitive.dialogue_turn",
            actor_id="hd-dots:unit:autonomous-dialogue",
            correlation_id=corr_id,
            target_id=ep_rec.memory_id,
            outcome="REPLIED_R1",
            policy_version="3.0.0-alpha1",
            details={"source_engine": source_engine, "recalled_count": len(recalled_recs)},
        )

        return CognitiveTurnResult(
            thought=thought,
            reply=reply,
            affect=affect,
            gesture=gesture,
            memories_recalled=recalled_summary,
            memory_saved_id=ep_rec.memory_id,
            fact_saved_id=fact_saved_id,
            source_engine=source_engine,
        )
