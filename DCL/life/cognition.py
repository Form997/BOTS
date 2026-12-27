"""Sun 0.3: admitted synthetic observations -> real DCL 3 VM -> local memory.

The host checks replay/IDs and implements the SQLite driver. The actual
epistemic and memory instructions come from registered DCL source.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import re
import sqlite3
import sys
import uuid
from pathlib import Path

from CORE.dots_foundation import AuditLog, DataClassification, EpistemicState, EvidenceRegistry
from DCL.dcl_lang import DclVirtualMachine, compile_to_dcb, decode_dcb, lower_to_ir, parse_dcl
from MEMORY.dots_memory import MemoryClass, MemoryRecord, MemoryStore

from .mission import replay_mission
from .runtime import LifeError, MAX_BYTECODE, MAX_SOURCE, MAX_TRACE, canonical, digest, strict_json

ROOT = Path(__file__).resolve().parents[2]
POLICY = ROOT / "NEURAL_SYSTEM/sun_cognition_bridge.dcog"
MAX_RUNS = 128
MAX_MEMORY = 2048
MAX_DCL_RECALL = 32
MAX_STORED_TRACE = 4 * 1024 * 1024
MAX_TOTAL_TRACES = 64 * 1024 * 1024
TABLES = {"profile", "runs", "memories", "journal"}
OPS = ["OP_REG_SIG", "OP_REG_SIG", "OP_RECALL", "OP_NEW_CLM", "OP_NEW_CLM",
       "OP_VER_CLM", "OP_ABSTAIN", "OP_GUARD", "OP_ING_MEM", "OP_HALT"]


def _id(kind, value):
    return f"hd-dots:{kind}:{digest(value)}"


def _label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", value):
        raise LifeError("use a short, nonpersonal local label")
    return value


def _payload_text(obj):
    return canonical(obj).decode("ascii")


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _bound_dcb(episode, scope, source_id, replay_id):
    """Bind data literals in the registered, fixed DCL source; never eval input."""
    source = POLICY.read_text(encoding="utf-8")
    observation = ("Synthetic environment observation: " + episode["receipt"]["field"] +
                   "=" + str(episode["receipt"]["value"]) + " at tick " + str(episode["receipt"]["tick"]) +
                   "; not a physical measurement")
    consistency = "Only computational consistency: receipt matched exact deterministic replay " + episode["trace_sha256"]
    slots = [
        ("hd-dots:signal:sun-receipt-fixture", source_id, 1),
        ("hd-dots:signal:sun-replay-fixture", replay_id, 1),
        ("scope:sun:fixture", scope, 2),
        ("SUN_OBSERVATION_FIXTURE: synthetic example, not a physical measurement", observation, 1),
        ("SUN_REPLAY_FIXTURE: declarative compiler test, not a world fact", consistency, 1),
        ("SUN_MEMORY_FIXTURE", _payload_text(episode), 1),
    ]
    for old, new, count in slots:
        marker = json.dumps(old)
        if source.count(marker) != count:
            raise LifeError("DCL bridge template changed unexpectedly")
        source = source.replace(marker, json.dumps(new, ensure_ascii=True))
    dcb = compile_to_dcb(lower_to_ir(parse_dcl(source)))
    actual = [op.name for op, _ in decode_dcb(dcb).instructions]
    if actual != OPS:
        raise LifeError("DCL bridge opcode contract drift")
    return dcb


def _execute_receipt(episode, scope, source_id, replay_id, prior):
    """Real DCVM, E_BANK and M_BANK; no network, command, plan or agent opcodes."""
    audit = AuditLog()
    memory = MemoryStore(manager_ids=set(), audit_log=audit)
    for item in prior:
        memory.ingest(MemoryRecord(
            memory_id=item["memory_id"], memory_class=MemoryClass.EPISODIC,
            content=_payload_text(item["episode"]), source_id=item["source_id"],
            owner_scope=scope, allowed_scopes=set(), classification=DataClassification.INTERNAL,
            epistemic_state=EpistemicState.OBSERVED, important=True,
        ), correlation_id=item["episode"]["run_id"])
    dcb = _bound_dcb(episode, scope, source_id, replay_id)
    report = DclVirtualMachine(evidence=EvidenceRegistry(), memory=memory, audit=audit).execute_dcb(
        dcb, correlation_id=episode["run_id"], trace=True)
    b = report.banks
    observation = b.e_bank_claims["observation"]
    verified = b.e_bank_claims["replay_consistency"]
    rec = b.m_bank_memories["receipt_episode"]
    expected_recall = {x["memory_id"] for x in prior}
    recalled = b.m_bank_recalls["prior_episodes"]
    if (not report.halted_cleanly or not audit.verify_integrity()
            or observation.epistemic_state != EpistemicState.OBSERVED
            or verified.epistemic_state != EpistemicState.VERIFIED
            or observation.source_ids != [source_id]
            or verified.parent_claim_ids != [observation.claim_id]
            or verified.transitions[-1].verification_procedure != "sun_exact_mission_replay_v1"
            or set(verified.transitions[-1].evidence_ids) != {source_id, replay_id}
            or not b.g_bank_guards["no_world_inference"]["triggered"]
            or rec.epistemic_state != EpistemicState.OBSERVED
            or not rec.important or rec.owner_scope != scope
            or rec.content != _payload_text(episode)
            or set(recalled) != expected_recall
            or b.g_bank_commands or b.g_bank_proposals or b.g_bank_agents):
        raise LifeError("DCVM epistemic/memory acceptance contract failed")
    return {
        "unit": report.unit_name,
        "bytecode_sha256": _sha(dcb),
        "instructions": report.instructions_executed,
        "observed_claim": {"id": observation.claim_id, "state": observation.epistemic_state.value,
                           "proposition": observation.proposition, "source_ids": observation.source_ids,
                           "confidence": observation.confidence},
        "verified_replay_claim": {"id": verified.claim_id, "state": verified.epistemic_state.value,
                                  "proposition": verified.proposition,
                                  "parent_claim_ids": verified.parent_claim_ids,
                                  "procedure": verified.transitions[-1].verification_procedure,
                                  "evidence_ids": list(verified.transitions[-1].evidence_ids),
                                  "scope": "computational_replay_only"},
        "abstained_external_fact": True,
        "vm_memory_id": rec.memory_id,
        "memory_state": rec.epistemic_state.value,
        "memory_important": rec.important,
        "recalled_memory_ids": sorted(recalled),
    }


class SunVault:
    """Single-entity, local SQLite storage adapter. No network or real authority.

    Journal, run extension and memories commit in one SQLite transaction.
    Hashes detect structural corruption, not a malicious file owner.
    """
    def __init__(self, path, *, create=None):
        self.path = Path(path)
        if not self.path.is_file() and create is None:
            raise LifeError("Sun vault does not exist")
        if self.path.exists() and not self.path.is_file():
            raise LifeError("vault must be a file")
        self.db = sqlite3.connect(str(self.path), timeout=5)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute("PRAGMA foreign_keys=ON")
            tables = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if not tables and version == 0 and create is not None:
                with self.db:
                    self.db.execute("BEGIN IMMEDIATE")
                    self.db.execute("CREATE TABLE profile (id INTEGER PRIMARY KEY CHECK(id=1), entity_id TEXT NOT NULL, name TEXT NOT NULL, life_sha TEXT NOT NULL)")
                    self.db.execute("CREATE TABLE runs (run_id TEXT PRIMARY KEY, label TEXT UNIQUE NOT NULL, mission_sha TEXT NOT NULL, approval_sha TEXT NOT NULL, trace_sha TEXT NOT NULL, trace_json TEXT NOT NULL)")
                    self.db.execute("CREATE TABLE memories (memory_id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(run_id), step TEXT NOT NULL, payload TEXT NOT NULL, payload_sha TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('active','archived','revoked')), revision INTEGER NOT NULL, UNIQUE(run_id,step))")
                    self.db.execute("CREATE TABLE journal (seq INTEGER PRIMARY KEY, body TEXT NOT NULL, sha TEXT NOT NULL)")
                    profile = {"entity_id": "hd-dots:entity:" + uuid.uuid4().hex,
                               "name": create["name"], "life_sha": create["life_sha"]}
                    self.db.execute("INSERT INTO profile VALUES (1,?,?,?)",
                                    (profile["entity_id"], profile["name"], profile["life_sha"]))
                    self._append("profile", profile)
                    self.db.execute("PRAGMA user_version=1")
            elif tables != TABLES or version != 1:
                raise LifeError("not a supported Sun vault; no other database will be modified")
            self.verify()
        except BaseException:
            self.db.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    def profile(self):
        row = self.db.execute("SELECT entity_id,name,life_sha FROM profile WHERE id=1").fetchone()
        if row is None:
            raise LifeError("missing identity")
        return dict(row)

    def _scope(self):
        return "scope:sun:" + self.profile()["entity_id"].split(":")[-1]

    def _append(self, kind, data):
        last = self.db.execute("SELECT seq,sha FROM journal ORDER BY seq DESC LIMIT 1").fetchone()
        seq, previous = (last[0]+1, last[1]) if last else (1, "0"*64)
        body = {"seq": seq, "previous": previous, "kind": kind, "data": data}
        self.db.execute("INSERT INTO journal VALUES (?,?,?)", (seq, _payload_text(body), digest(body)))

    @contextmanager
    def _read_snapshot(self):
        if self.db.in_transaction:
            yield
        else:
            self.db.execute("BEGIN")
            try:
                yield
            finally:
                self.db.rollback()

    def verify(self):
        """Check hash chain, record digests and journal projection."""
        with self._read_snapshot():
            return self._verify()

    def _verify(self):
        prev = "0"*64
        profile = None
        runs, memories, trace_history = {}, {}, {}
        for expected, row in enumerate(self.db.execute("SELECT * FROM journal ORDER BY seq"), 1):
            body = strict_json(row["body"].encode("ascii"))
            if (not isinstance(body, dict) or body.get("seq") != expected or row["seq"] != expected
                    or body.get("previous") != prev or digest(body) != row["sha"]):
                raise LifeError("Sun journal integrity failure")
            prev = row["sha"]
            data, kind = body["data"], body["kind"]
            if kind == "profile":
                if profile is not None or expected != 1:
                    raise LifeError("duplicate profile journal")
                profile = data
            elif kind == "run":
                if profile is None:
                    raise LifeError("run before identity")
                old = runs.get(data["run_id"])
                if old is not None and any(old[k] != data[k] for k in ("label","mission_sha","approval_sha")):
                    raise LifeError("run identity changed")
                runs[data["run_id"]] = data
                trace_history.setdefault(data["run_id"], set()).add(data["trace_sha"])
            elif kind == "memory":
                mid = data["memory_id"]
                if mid in memories or data["run_id"] not in runs or data["state"] != "active" or data["revision"] != 1:
                    raise LifeError("invalid memory journal")
                memories[mid] = data
            elif kind == "lifecycle":
                mid = data["memory_id"]
                old = memories.get(mid)
                if (old is None or old["revision"]+1 != data["revision"]
                        or old["state"] != data["from"] or not _allowed(old["state"], data["state"])):
                    raise LifeError("invalid lifecycle journal")
                memories[mid] = dict(old, state=data["state"], revision=data["revision"])
            else:
                raise LifeError("unknown journal event")
        if profile != self.profile():
            raise LifeError("identity projection mismatch")
        actual_runs, latest_receipts = {}, {}
        for row in self.db.execute("SELECT * FROM runs"):
            obj = strict_json(row["trace_json"].encode("ascii"))
            if not isinstance(obj, dict):
                raise LifeError("invalid stored trace")
            payload = dict(obj)
            seal = payload.pop("sha256", None)
            if seal != row["trace_sha"] or digest(payload) != seal:
                raise LifeError("stored trace checksum failure")
            if (obj["proposal"]["entity_program_sha256"] != profile["life_sha"]
                    or obj["proposal"]["mission_sha256"] != row["mission_sha"]
                    or digest(obj["approval"]) != row["approval_sha"]
                    or row["run_id"] != _id("run", [profile["entity_id"], row["label"]])):
                raise LifeError("stored run provenance mismatch")
            latest_receipts[row["run_id"]] = {r["step"]: r for r in obj["final"]["task"]["receipts"]}
            actual_runs[row["run_id"]] = {k: row[k] for k in ("run_id","label","mission_sha","approval_sha","trace_sha")}
            actual_runs[row["run_id"]]["trace_blob_sha"] = _sha(row["trace_json"].encode("ascii"))
        if runs != actual_runs:
            raise LifeError("run projection mismatch")
        actual_memories = {}
        for row in self.db.execute("SELECT * FROM memories"):
            payload = strict_json(row["payload"].encode("ascii"))
            if digest(payload) != row["payload_sha"] or payload["memory_id"] != row["memory_id"]:
                raise LifeError("memory digest mismatch")
            ep = payload["episode"]
            receipt = latest_receipts.get(row["run_id"],{}).get(row["step"])
            if (ep["run_id"] != row["run_id"] or ep["entity_id"] != profile["entity_id"]
                    or ep["life_sha256"] != profile["life_sha"]
                    or ep["mission_sha256"] != actual_runs[row["run_id"]]["mission_sha"]
                    or ep["trace_sha256"] not in trace_history[row["run_id"]]
                    or receipt is None or ep["receipt"] != receipt
                    or payload["source_id"] != _id("signal", [row["run_id"],receipt])
                    or ep["source_id"] != payload["source_id"]
                    or ep["replay_id"] != _id("signal", [row["run_id"], ep["trace_sha256"], "exact_replay"])
                    or payload["scope"] != "scope:sun:" + profile["entity_id"].split(":")[-1]
                    or row["memory_id"] != _id("memory", [row["run_id"],row["step"]])):
                raise LifeError("memory receipt provenance mismatch")
            actual_memories[row["memory_id"]] = {k: row[k] for k in ("memory_id","run_id","step","payload_sha","state","revision")}
        if memories != actual_memories:
            raise LifeError("memory projection mismatch")
        return True

    def _active(self, limit=None):
        sql = "SELECT payload FROM memories WHERE state='active' ORDER BY rowid DESC"
        if limit is None:
            rows = self.db.execute(sql)
        else:
            rows = self.db.execute(sql + " LIMIT ?", (limit,))
        return list(reversed([strict_json(r[0].encode("ascii")) for r in rows]))

    def status(self):
        with self._read_snapshot():
            self.verify()
            counts = {state: 0 for state in ("active","archived","revoked")}
            counts.update(dict(self.db.execute("SELECT state,COUNT(*) FROM memories GROUP BY state")))
            return {"profile": self.profile(), "memories": counts,
                    "runs": self.db.execute("SELECT COUNT(*) FROM runs").fetchone()[0],
                    "journal_verified": True}

    def recall(self, entity_id):
        with self._read_snapshot():
            self.verify()
            if entity_id != self.profile()["entity_id"]:
                raise LifeError("scope does not match vault entity")
            return self._active()

    def history(self):
        with self._read_snapshot():
            self.verify()
            return [strict_json(r[0].encode("ascii")) for r in self.db.execute("SELECT body FROM journal ORDER BY seq")]

    def recover_verified(self, life, mission, approval, label):
        """Load the exact persisted run, not a reconstructed fresh identity."""
        label = _label(label)
        with self._read_snapshot():
            self.verify()
            profile = self.profile()
            rows = list(self.db.execute("SELECT * FROM runs"))
            if len(rows) != 1 or rows[0]["label"] != label:
                raise LifeError("expected one dedicated runtime run")
            row = rows[0]
            if (profile["life_sha"] != _sha(life) or row["mission_sha"] != _sha(mission)
                    or row["approval_sha"] != digest(approval)):
                raise LifeError("runtime program or consent changed; migration not supported")
            trace = replay_mission(life, mission, approval,
                                   strict_json(row["trace_json"].encode("ascii")))
            if trace["sha256"] != row["trace_sha"] or trace["unused_frames"]:
                raise LifeError("stored runtime trace is inconsistent")
            return {"entity_id": profile["entity_id"], "trace": trace}

    def import_verified(self, life, mission, approval, trace, label):
        # Replay is mandatory even if the caller claims it already verified.
        validated = replay_mission(life, mission, approval, trace)
        label = _label(label)
        trace_json = _payload_text(validated)
        if len(trace_json) > MAX_STORED_TRACE:
            raise LifeError("trace exceeds local vault storage budget")
        life_sha, mission_sha = _sha(life), _sha(mission)
        approval_sha = digest(approval)
        created = []
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.verify()
            profile = self.profile()
            if (profile["life_sha"] != life_sha or profile["name"] != validated["final"]["life"]["entity"]):
                raise LifeError("entity program differs; migration not supported")
            run_id = _id("run", [profile["entity_id"], label])
            old = self.db.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
            if old:
                if old["mission_sha"] != mission_sha or old["approval_sha"] != approval_sha:
                    raise LifeError("run mission/consent differs")
                prior_trace = strict_json(old["trace_json"].encode("ascii"))
                prior_inputs, inputs = prior_trace["inputs"], validated["inputs"]
                if inputs[:len(prior_inputs)] != prior_inputs or len(inputs) < len(prior_inputs):
                    raise LifeError("run history cannot fork or rewind")
                if old["trace_sha"] == validated["sha256"]:
                    return {"run_id": run_id, "entity_id": profile["entity_id"], "created": [], "unchanged": True}
                if prior_trace["final"]["life"]["stopped"]:
                    raise LifeError("stopped run cannot extend")
            elif self.db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] >= MAX_RUNS:
                raise LifeError("run budget reached")
            total = self.db.execute("SELECT COALESCE(SUM(length(trace_json)),0) FROM runs").fetchone()[0]
            if total - (len(old["trace_json"]) if old else 0) + len(trace_json) > MAX_TOTAL_TRACES:
                raise LifeError("vault trace budget reached")
            row = (run_id, label, mission_sha, approval_sha, validated["sha256"], trace_json)
            if old:
                self.db.execute("UPDATE runs SET trace_sha=?,trace_json=? WHERE run_id=?", (row[4],row[5],run_id))
            else:
                self.db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?)", row)
            self._append("run", {"run_id": run_id, "label": label, "mission_sha": mission_sha,
                                  "approval_sha": approval_sha, "trace_sha": validated["sha256"],
                                  "trace_blob_sha": _sha(trace_json.encode("ascii"))})
            for receipt in validated["final"]["task"]["receipts"]:
                step = receipt["step"]
                memory_id = _id("memory", [run_id, step])
                existing = self.db.execute("SELECT payload FROM memories WHERE memory_id=?", (memory_id,)).fetchone()
                if existing:
                    stored_receipt = strict_json(existing[0].encode("ascii"))["episode"]["receipt"]
                    if stored_receipt != receipt:
                        raise LifeError("receipt changed in an existing memory")
                    continue  # Includes archived/revoked; never resurrect.
                if self.db.execute("SELECT COUNT(*) FROM memories").fetchone()[0] >= MAX_MEMORY:
                    raise LifeError("memory budget reached")
                source_id = _id("signal", [run_id,receipt])
                replay_id = _id("signal", [run_id,validated["sha256"],"exact_replay"])
                episode = {"entity_id": profile["entity_id"], "run_id": run_id,
                           "life_sha256": life_sha, "mission_sha256": mission_sha,
                           "trace_sha256": validated["sha256"], "receipt": receipt,
                           "source_id": source_id, "replay_id": replay_id}
                cognition = _execute_receipt(episode, self._scope(), source_id, replay_id, self._active(MAX_DCL_RECALL))
                payload = {"memory_id": memory_id, "source_id": source_id,
                           "scope": self._scope(), "episode": episode, "cognition": cognition}
                checksum = digest(payload)
                self.db.execute("INSERT INTO memories VALUES (?,?,?,?,?,?,?)",
                                (memory_id,run_id,step,_payload_text(payload),checksum,"active",1))
                self._append("memory", {"memory_id": memory_id, "run_id": run_id, "step": step,
                                        "payload_sha": checksum,"state":"active","revision":1})
                created.append(memory_id)
            self.verify()
        return {"run_id": run_id, "entity_id": profile["entity_id"], "created": created, "unchanged": False}

    def transition(self, memory_id, target, *, operator, reason, confirm):
        if confirm is not True:
            raise LifeError("explicit local maintenance confirmation required")
        operator = _label(operator)
        if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 160:
            raise LifeError("short nonpersonal lifecycle reason required")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.verify()
            row = self.db.execute("SELECT state,revision FROM memories WHERE memory_id=?", (memory_id,)).fetchone()
            if row is None or not _allowed(row["state"], target):
                raise LifeError("invalid lifecycle transition")
            revision = row["revision"] + 1
            self.db.execute("UPDATE memories SET state=?,revision=? WHERE memory_id=?", (target,revision,memory_id))
            self._append("lifecycle", {"memory_id": memory_id, "from":row["state"],"state":target,
                                       "revision":revision,"operator":operator,"reason":reason.strip(),
                                       "authority":"local-maintenance-only"})
            self.verify()
        return {"memory_id": memory_id, "state": target, "revision": revision}


def _allowed(old, new):
    return new in {"active":{"archived","revoked"}, "archived":{"active","revoked"}, "revoked":set()}.get(old,set())


def ingest_trace(path, life, mission, approval, trace, label):
    # Before creating even a new identity, reject forged or unapproved traces.
    validated = replay_mission(life, mission, approval, trace)
    _label(label)
    if len(canonical(validated)) > MAX_STORED_TRACE:
        raise LifeError("trace exceeds local vault storage budget")
    create = {"name": validated["final"]["life"]["entity"], "life_sha": _sha(life)}
    with SunVault(path, create=create) as vault:
        return vault.import_verified(life, mission, approval, validated, label)


def _read(path, maximum):
    with open(path,"rb") as f:
        raw=f.read(maximum+1)
    if len(raw)>maximum:
        raise LifeError("input file exceeds budget")
    return raw


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    commands=p.add_subparsers(dest="command",required=True)
    imp=commands.add_parser("ingest")
    for name in ("db","life","mission","approval","trace"):
        imp.add_argument(name)
    imp.add_argument("--run",required=True,help="nonpersonal local run label; reuse for continuation")
    for name in ("status","verify","history","recall","archive","restore","revoke"):
        sub=commands.add_parser(name)
        sub.add_argument("db")
        if name=="recall":
            sub.add_argument("--entity",required=True)
        if name in ("archive","restore","revoke"):
            sub.add_argument("memory_id")
            sub.add_argument("--operator",required=True)
            sub.add_argument("--reason",required=True)
            sub.add_argument("--confirm-local",action="store_true")
    args=p.parse_args(argv)
    try:
        if args.command=="ingest":
            result=ingest_trace(args.db,_read(args.life,MAX_BYTECODE+128),_read(args.mission,MAX_BYTECODE+128),
                                strict_json(_read(args.approval,MAX_SOURCE)),strict_json(_read(args.trace,MAX_TRACE+1)),args.run)
        else:
            with SunVault(args.db) as vault:
                if args.command=="status":
                    result=vault.status()
                elif args.command=="verify":
                    result={"verified":vault.verify()}
                elif args.command=="history":
                    result=vault.history()
                elif args.command=="recall":
                    result=vault.recall(args.entity)
                else:
                    target={"archive":"archived","restore":"active","revoke":"revoked"}[args.command]
                    result=vault.transition(args.memory_id,target,operator=args.operator,reason=args.reason,confirm=args.confirm_local)
        print(_payload_text(result))
        return 0
    except (LifeError, sqlite3.Error, OSError, UnicodeError, ValueError, TypeError, KeyError, RecursionError) as exc:
        print(f"Sun cognition: {exc}",file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
