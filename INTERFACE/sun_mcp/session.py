"""Bounded session adapter: all life and mission transitions use existing DCL VMs."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
import json

from DCL.life import LifeError, compile_source
from DCL.life.mission import compile_mission, local_approval, run_mission, resume_mission
from DCL.life.cognition import SunVault, ingest_trace
from INTERFACE.sun_dashboard.export import ROOT

MAX_STEPS = 64
SOURCE = 'synthetic_environment'
SENSOR_LIMITS = {'warmth': (0,100), 'food_near': (0,1), 'water_near': (0,1), 'greeting': (0,1)}


class SunSession:
    """One process-local simulation; no clock, external I/O, or permanent identity."""
    def __init__(self, interactive=False):
        self._configure(interactive, "mcp_local_demo")
        examples = ROOT / "DCL/life/examples"
        initial = [] if interactive else json.loads((examples/"recovery.json").read_text(encoding="utf-8"))
        self.temp = TemporaryDirectory(prefix="sun-mcp-")
        self.vault_path = Path(self.temp.name)/"state.sqlite"
        try:
            self.trace = run_mission(self.life, self.mission, self.approval, initial)
            self.entity_id = self._ingest(self.trace)["entity_id"]
        except Exception:
            self.temp.cleanup()
            raise

    def _configure(self, interactive, operator):
        self.interactive = interactive
        self.lock = RLock()
        examples = ROOT / 'DCL/life/examples'
        self.life = compile_source((examples/'sun.dclife').read_text(encoding='utf-8'))
        self.mission = compile_mission((examples/'recovery.dcltask').read_text(encoding='utf-8'), self.life)
        # An explicit launch flag grants local synthetic observation only.
        # This is NOT an authenticated Manager identity or real-world authorization.
        self.approval = local_approval(self.life, self.mission, operator)

    def close(self):
        with self.lock:
            self.temp.cleanup()

    def _ingest(self, trace):
        return ingest_trace(self.vault_path, self.life, self.mission, self.approval, trace, 'mcp_session')

    def status(self):
        with self.lock:
            final = deepcopy(self.trace['final'])
            return {'format':'sun-mcp-status/0.1','source':SOURCE,
                    'mode':'interactive-synthetic' if self.interactive else 'readonly-synthetic-demo',
                    'identity_scope':'one_server_process', 'entity_id':self.entity_id,
                    'trace_sha256': self.trace['sha256'], 'life':final['life'],'task':final['task'],
                    'frames_used':len(self.trace['inputs']), 'max_frames':MAX_STEPS,
                    'authority':'local-demo-only','continuous_background':False}

    def projection(self):
        """The only state exported for an external scenery/shape viewer."""
        with self.lock:
            s=self.trace['final']; life=s['life']
            return {'format':'sun-projection/0.1','source':SOURCE,'entity':life['entity'],
                    'tick':life['tick'],'stopped':life['stopped'],'resting':bool(life['states']['resting']),
                    'reserve':life['resources']['reserve'],'hydration':life['resources']['hydration'],
                    'warmth':life['senses']['warmth'],'task_phase':s['task']['phase'],
                    'trace_sha256':self.trace['sha256']}

    def memory(self):
        with self.lock, SunVault(self.vault_path) as vault:
            rows=vault.recall(self.entity_id)
            ids={r['memory_id']:r['episode']['receipt']['step'] for r in rows}
            return {'source':SOURCE,'entity_id':self.entity_id,
                    'trace_sha256':self.trace['sha256'],'vault_verified':vault.verify(),
                    'records':[{'receipt':r['episode']['receipt'],
                                'memory_state':r['cognition']['memory_state'],
                                'observed_state':r['cognition']['observed_claim']['state'],
                                'replay_state':r['cognition']['verified_replay_claim']['state'],
                                'replay_scope':r['cognition']['verified_replay_claim']['scope'],
                                'abstained_external_fact':r['cognition']['abstained_external_fact'],
                                'recalled_steps':[ids[x] for x in r['cognition']['recalled_memory_ids'] if x in ids]}
                               for r in rows]}

    def _next(self, expected_trace_sha256, frame):
        with self.lock:
            if not self.interactive:
                raise LifeError('Read-only server; start a separate interactive local demo explicitly.')
            if expected_trace_sha256 != self.trace['sha256']:
                raise LifeError('Stale trace hash; inspect Sun status before attempting another signal.')
            if self.trace['final']['life']['stopped']:
                raise LifeError('Sun has stopped; this session cannot resume.')
            if not frame.get('manager_stop') and len(self.trace['inputs']) >= MAX_STEPS:
                raise LifeError('Synthetic frame budget exhausted; only stop is permitted.')
            next_trace=resume_mission(self.life,self.mission,self.approval,self.trace,[frame])
            # Commit only after exact replay and the atomic memory import succeed.
            report=self._ingest(next_trace)
            if report['entity_id'] != self.entity_id:
                raise LifeError('Entity identity changed unexpectedly.')
            self.trace=next_trace
            last=next_trace['frames'][-1]
            return {'status':self.status(),'projection':self.projection(),
                    'life_events':deepcopy(last['life']['events']),
                    'task_events':deepcopy(last['task_events'])}

    def advance(self, expected_trace_sha256, sensors):
        if not isinstance(sensors,dict) or not sensors.keys() <= SENSOR_LIMITS.keys():
            raise LifeError('Unknown synthetic sensor.')
        for sensor,value in sensors.items():
            low,high=SENSOR_LIMITS[sensor]
            if value is not None and (type(value) is not int or not low<=value<=high):
                raise LifeError('Invalid synthetic signal.')
        return self._next(expected_trace_sha256, {'senses':sensors})

    def stop(self, expected_trace_sha256):
        return self._next(expected_trace_sha256, {'manager_stop':True})
