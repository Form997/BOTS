"""Export deterministic, synthetic-only demo results; all rules execute in DCL."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from DCL.life import compile_source
from DCL.life.mission import compile_mission, local_approval, run_mission, replay_mission
from DCL.life.cognition import SunVault, ingest_trace

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'INTERFACE/sun_dashboard/fixture.json'
SCENARIOS = ('recovery', 'unknown', 'stop')


def run_scenario(name):
    if name not in SCENARIOS:
        raise ValueError('Unknown synthetic scenario')
    examples = ROOT / 'DCL/life/examples'
    life = compile_source((examples / 'sun.dclife').read_text(encoding='utf-8'))
    mission = compile_mission((examples / 'recovery.dcltask').read_text(encoding='utf-8'), life)
    approval = local_approval(life, mission, 'dashboard_demo')
    inputs = json.loads((examples / 'recovery.json').read_text(encoding='utf-8'))
    if name == 'unknown':
        inputs = [{} for _ in inputs]
    elif name == 'stop':
        inputs = inputs[:7] + [{'manager_stop': True}]
    trace = run_mission(life, mission, approval, inputs)
    replay_mission(life, mission, approval, trace)
    with TemporaryDirectory() as work:
        path = Path(work) / 'demo.sqlite'
        report = ingest_trace(path, life, mission, approval, trace, 'dashboard')
        with SunVault(path) as vault:
            if not vault.verify():
                raise RuntimeError('Demo vault verification failed')
            records = vault.recall(report['entity_id'])
        # IDs are instance-specific. Preserve the stable receipt and evidence scopes,
        # and refer to earlier memories by step rather than inventing persistent IDs.
        step_by_id = {r['memory_id']: r['episode']['receipt']['step'] for r in records}
        memories = []
        for row in records:
            c = row['cognition']
            memories.append({'receipt': row['episode']['receipt'],
                             'observed_state': c['observed_claim']['state'],
                             'replay_state': c['verified_replay_claim']['state'],
                             'replay_scope': c['verified_replay_claim']['scope'],
                             'memory_state': c['memory_state'],
                             'recalled_steps': [step_by_id[x] for x in c['recalled_memory_ids']],
                             'abstained_external_fact': c['abstained_external_fact']})
    frames = [{'life': trace['initial']['life'], 'task': trace['initial']['task'],
               'events': [], 'fired': [], 'task_events': []}]
    for frame in trace['frames']:
        frames.append({'life': frame['life']['snapshot'], 'task': frame['task'],
                       'events': frame['life']['events'], 'fired': frame['life']['fired'],
                       'task_events': frame['task_events']})
    return {'scenario': name, 'trace_sha256': trace['sha256'], 'replay_verified': True,
            'vault_verified': True, 'proposal': trace['proposal'], 'frames': frames,
            'memories': memories}


def build_fixture():
    return {'format': 'sun-dashboard/0.1', 'source': 'synthetic_environment',
            'scenarios': {name: run_scenario(name) for name in SCENARIOS}}


def encoded_fixture():
    return json.dumps(build_fixture(), ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n'


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify checked-in fixture exactly')
    args = parser.parse_args()
    result = encoded_fixture()
    if args.check:
        if DATA.read_text(encoding='utf-8') != result:
            raise SystemExit('Dashboard fixture is stale: run export without --check')
        print('Dashboard fixture verified against DCL VM and temporary vault')
    else:
        DATA.write_text(result, encoding='utf-8')
        print('Wrote synthetic scenario fixture')
