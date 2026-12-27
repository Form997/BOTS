"""End-to-end acceptance: DCL-Life + DCL-Mission + DCVM + durable memory."""
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from DCL.life import LifeError, compile_source
from DCL.life.mission import compile_mission, local_approval, run_mission, resume_mission
from DCL.life.runtime import digest, canonical
from DCL.life.cognition import SunVault, ingest_trace, POLICY, OPS, _execute_receipt
from DCL.dcl_lang import compile_to_dcb, lower_to_ir, parse_dcl, decode_dcb

ROOT=Path(__file__).resolve().parents[1]


class SunCognitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.life_source=(ROOT/"DCL/life/examples/sun.dclife").read_text()
        cls.mission_source=(ROOT/"DCL/life/examples/recovery.dcltask").read_text()
        cls.life=compile_source(cls.life_source)
        cls.mission=compile_mission(cls.mission_source, cls.life)
        cls.approval=local_approval(cls.life,cls.mission,"test_operator")
        cls.inputs=json.loads((ROOT/"DCL/life/examples/recovery.json").read_text())
        cls.trace=run_mission(cls.life,cls.mission,cls.approval,cls.inputs)

    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.path=Path(self.directory.name)/"sun.sqlite"
        self.addCleanup(self.directory.cleanup)

    def ingest(self, trace=None, label="trial"):
        return ingest_trace(self.path,self.life,self.mission,self.approval,self.trace if trace is None else trace,label)

    def test_registered_dcl_policy_has_only_expected_opcodes(self):
        cfg=json.loads((ROOT/"dots.dcog.json").read_text())
        self.assertEqual(cfg["modules"].count("NEURAL_SYSTEM/sun_cognition_bridge.dcog"),1)
        dcb=compile_to_dcb(lower_to_ir(parse_dcl(POLICY.read_text())))
        self.assertEqual([op.name for op,_ in decode_dcb(dcb).instructions],OPS)

    def test_real_vm_verified_replay_only_and_durable_observations(self):
        first=self.ingest()
        with SunVault(self.path) as vault:
            self.assertTrue(vault.verify())
            self.assertEqual(vault.status()["memories"]["active"],2)
            rows=vault.recall(first["entity_id"])
        self.assertEqual([x["memory_id"] for x in rows],first["created"])
        self.assertEqual([x["episode"]["receipt"]["tick"] for x in rows],[1,17])
        self.assertEqual([x["episode"]["receipt"]["value"] for x in rows],[90,50])
        for row in rows:
            c=row["cognition"]
            self.assertEqual(c["observed_claim"]["state"],"observed")
            self.assertIsNone(c["observed_claim"]["confidence"])
            self.assertEqual(c["verified_replay_claim"]["state"],"verified")
            self.assertEqual(c["verified_replay_claim"]["scope"],"computational_replay_only")
            self.assertEqual(c["verified_replay_claim"]["parent_claim_ids"],[c["observed_claim"]["id"]])
            self.assertEqual(c["observed_claim"]["source_ids"],[row["source_id"]])
            self.assertTrue(c["abstained_external_fact"])
            self.assertTrue(c["memory_important"])
            self.assertEqual(c["memory_state"],"observed")
        self.assertEqual(rows[0]["cognition"]["recalled_memory_ids"],[])
        self.assertEqual(rows[1]["cognition"]["recalled_memory_ids"],[rows[0]["memory_id"]])

    def test_forged_trace_rejected_before_creation(self):
        fake=deepcopy(self.trace)
        fake["final"]["task"]["receipts"][0]["value"]=999
        fake.pop("sha256")
        fake["sha256"]=digest(fake)
        with self.assertRaises(LifeError):
            self.ingest(fake)
        self.assertFalse(self.path.exists())

    def test_no_approval_no_vault(self):
        with self.assertRaises(LifeError):
            ingest_trace(self.path,self.life,self.mission,{},self.trace,"trial")
        self.assertFalse(self.path.exists())

    def test_reopen_resume_preserves_identity_and_dcl_recalls_old_memory(self):
        prefix=run_mission(self.life,self.mission,self.approval,self.inputs[:10])
        initial=self.ingest(prefix)
        self.assertEqual(len(initial["created"]),1)
        with SunVault(self.path) as vault:
            self.assertEqual(vault.status()["memories"]["active"],1)
        continued=resume_mission(self.life,self.mission,self.approval,prefix,self.inputs[10:])
        later=self.ingest(continued)
        self.assertEqual(later["entity_id"],initial["entity_id"])
        self.assertEqual(later["run_id"],initial["run_id"])
        self.assertEqual(len(later["created"]),1)
        with SunVault(self.path) as vault:
            rows=vault.recall(initial["entity_id"])
        self.assertEqual(rows[0]["memory_id"],initial["created"][0])
        self.assertEqual(rows[1]["cognition"]["recalled_memory_ids"],initial["created"])
        self.assertNotEqual(rows[0]["episode"]["trace_sha256"],rows[1]["episode"]["trace_sha256"])

    def test_repeat_import_idempotent_no_duplicate_journal(self):
        initial=self.ingest()
        with SunVault(self.path) as vault:
            history=vault.history()
        duplicate=self.ingest()
        self.assertTrue(duplicate["unchanged"])
        self.assertEqual(duplicate["created"],[])
        self.assertEqual(initial["entity_id"],duplicate["entity_id"])
        with SunVault(self.path) as vault:
            self.assertEqual(vault.history(),history)

    def test_distinct_runs_keep_distinct_ids_same_entity(self):
        a=self.ingest(label="trial1")
        b=self.ingest(label="trial2")
        self.assertEqual(a["entity_id"],b["entity_id"])
        self.assertNotEqual(a["run_id"],b["run_id"])
        self.assertFalse(set(a["created"]) & set(b["created"]))
        with SunVault(self.path) as vault:
            self.assertEqual(vault.status()["memories"]["active"],4)

    def test_fork_and_rewind_rejected_without_writes(self):
        self.ingest()
        different=deepcopy(self.inputs)
        different[0]["senses"]["warmth"]=91
        fork=run_mission(self.life,self.mission,self.approval,different)
        prefix=run_mission(self.life,self.mission,self.approval,self.inputs[:10])
        with SunVault(self.path) as v:
            history=v.history()
        for trace in (fork,prefix):
            with self.assertRaises(LifeError):
                self.ingest(trace)
        with SunVault(self.path) as v:
            self.assertEqual(v.history(),history)

    def test_run_approval_bound(self):
        self.ingest()
        approval=local_approval(self.life,self.mission,"operator_other")
        trace=run_mission(self.life,self.mission,approval,self.inputs)
        with self.assertRaises(LifeError):
            ingest_trace(self.path,self.life,self.mission,approval,trace,"trial")

    def test_entity_program_binding_no_silent_migration(self):
        self.ingest()
        life=compile_source(self.life_source+"\n# different artifact\n")
        mission=compile_mission(self.mission_source,life)
        approval=local_approval(life,mission,"test_operator")
        trace=run_mission(life,mission,approval,self.inputs)
        with self.assertRaises(LifeError):
            ingest_trace(self.path,life,mission,approval,trace,"other")

    def test_archive_restore_revoke_explicit_and_no_resurrection(self):
        a=self.ingest()
        mid=a["created"][0]
        with SunVault(self.path) as v:
            with self.assertRaises(LifeError):
                v.transition(mid,"archived",operator="test",reason="maintenance",confirm=False)
            v.transition(mid,"archived",operator="test",reason="maintenance",confirm=True)
            self.assertNotIn(mid,[x["memory_id"] for x in v.recall(a["entity_id"])])
            v.transition(mid,"active",operator="test",reason="restore",confirm=True)
            self.assertIn(mid,[x["memory_id"] for x in v.recall(a["entity_id"])])
            v.transition(mid,"revoked",operator="test",reason="withdraw",confirm=True)
            with self.assertRaises(LifeError):
                v.transition(mid,"active",operator="test",reason="bad",confirm=True)
            self.assertNotIn(mid,[x["memory_id"] for x in v.recall(a["entity_id"])])
            self.assertEqual([h["data"]["revision"] for h in v.history() if h["kind"]=="lifecycle"],[2,3,4])
        self.ingest()
        with SunVault(self.path) as v:
            self.assertEqual(v.status()["memories"],{"active":1,"archived":0,"revoked":1})

    def test_archived_not_passed_to_dcl_recall(self):
        prefix=run_mission(self.life,self.mission,self.approval,self.inputs[:10])
        a=self.ingest(prefix)
        with SunVault(self.path) as v:
            v.transition(a["created"][0],"archived",operator="demo",reason="archive",confirm=True)
        self.ingest(self.trace)
        with SunVault(self.path) as v:
            rows=v.recall(a["entity_id"])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["cognition"]["recalled_memory_ids"],[])

    def test_scope_mismatch_refused(self):
        self.ingest()
        with SunVault(self.path) as v:
            with self.assertRaises(LifeError):
                v.recall("hd-dots:entity:other")

    def test_unknown_and_stop_have_no_fabricated_memory(self):
        for label, inputs in (("unknown",[{}]*20),("stop",[{"manager_stop":True}])):
            trace=run_mission(self.life,self.mission,self.approval,inputs)
            result=self.ingest(trace,label)
            self.assertEqual(result["created"],[])
        with SunVault(self.path) as v:
            self.assertEqual(v.status()["memories"]["active"],0)

    def test_memory_and_journal_tampering_detected(self):
        self.ingest()
        db=sqlite3.connect(self.path)
        row=db.execute("SELECT memory_id,payload FROM memories LIMIT 1").fetchone()
        payload=json.loads(row[1])
        payload["episode"]["receipt"]["value"]=5
        db.execute("UPDATE memories SET payload=?,payload_sha=? WHERE memory_id=?",
                   (canonical(payload).decode(),digest(payload),row[0]))
        db.commit()
        db.close()
        with self.assertRaises(LifeError):
            SunVault(self.path)

    def test_deleted_journal_tail_detected(self):
        self.ingest()
        with sqlite3.connect(self.path) as db:
            db.execute("DELETE FROM journal WHERE seq=(SELECT MAX(seq) FROM journal)")
        with self.assertRaises(LifeError):
            SunVault(self.path)

    def test_unrelated_db_does_not_get_sun_tables(self):
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE unrelated (x INTEGER)")
        with self.assertRaises(LifeError):
            self.ingest()
        with sqlite3.connect(self.path) as db:
            self.assertEqual([r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")],["unrelated"])

    def test_atomic_ingest_failure_rolls_back_run_memory_journal(self):
        calls=0
        def fail_second(*args,**kwargs):
            nonlocal calls
            calls += 1
            if calls==2:
                raise LifeError("synthetic injected failure")
            return _execute_receipt(*args,**kwargs)
        with patch("DCL.life.cognition._execute_receipt",side_effect=fail_second):
            with self.assertRaises(LifeError):
                self.ingest()
        with SunVault(self.path) as v:
            self.assertEqual(v.status()["runs"],0)
            self.assertEqual(v.status()["memories"]["active"],0)
            self.assertEqual([h["kind"] for h in v.history()],["profile"])
        self.assertEqual(len(self.ingest()["created"]),2)

    def test_dcl_recall_window_is_bounded(self):
        a=self.ingest(label="first")
        with patch("DCL.life.cognition.MAX_DCL_RECALL",1):
            b=self.ingest(label="second")
        with SunVault(self.path) as vault:
            rows=vault.recall(a["entity_id"])
        self.assertEqual(rows[2]["cognition"]["recalled_memory_ids"],[a["created"][-1]])
        self.assertEqual(rows[3]["cognition"]["recalled_memory_ids"],[b["created"][0]])

    def test_cli_end_to_end(self):
        d=Path(self.directory.name)
        life,mission,approval,trace=[d/n for n in ("life.dcll","mission.dclt","approval.json","trace.json")]
        life.write_bytes(self.life); mission.write_bytes(self.mission)
        approval.write_bytes(canonical(self.approval)); trace.write_bytes(canonical(self.trace))
        def cli(*args, code=0):
            r=subprocess.run([sys.executable,"-m","DCL.life.cognition",*map(str,args)],cwd=ROOT,
                             capture_output=True,text=True,timeout=30)
            self.assertEqual(r.returncode,code,r.stdout+r.stderr)
            return json.loads(r.stdout) if code==0 else r.stderr
        result=cli("ingest",self.path,life,mission,approval,trace,"--run","demo")
        self.assertTrue(cli("verify",self.path)["verified"])
        self.assertEqual(len(cli("recall",self.path,"--entity",result["entity_id"])),2)
        mid=result["created"][0]
        cli("archive",self.path,mid,"--operator","demo","--reason","test",code=2)
        self.assertEqual(cli("archive",self.path,mid,"--operator","demo","--reason","test","--confirm-local")["state"],"archived")
        self.assertEqual(cli("status",self.path)["memories"]["active"],1)


if __name__=="__main__":
    unittest.main()
