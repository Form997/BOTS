"""A durable, single-owner Sun execution with an optional monotonic clock.

The clock supplies explicit synthetic observations; all state, needs and mission
logic remains in DCL. No external access, background service, or invented sensor.
"""
from pathlib import Path
import os
from threading import Event, Thread, current_thread

from DCL.life import LifeError
from DCL.life.cognition import SunVault, ingest_trace
from DCL.life.mission import run_mission
from INTERFACE.sun_mcp.session import SunSession, MAX_STEPS
from .environment import FEEDS, observation, describe

LABEL = 'sun_runtime_04'
MIN_INTERVAL = 1
MAX_INTERVAL = 3600


class OwnerLock:
    """Advisory OS lock, released even if the process crashes. Never unlink it."""
    def __init__(self, path):
        self.fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(self.fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            os.close(self.fd)
            raise LifeError('Runtime already owned or lock unavailable.') from exc

    def close(self):
        if self.fd is not None:
            # Closing a descriptor releases the OS lock; retaining the file
            # avoids an inode race against another opener.
            os.close(self.fd)
            self.fd = None


class PersistentSun(SunSession):
    """One dedicated local vault; no reset, replayed continuation only."""
    def __init__(self, db, interval=60, environment="unknown"):
        if environment not in FEEDS:
            raise LifeError("Unrecognized synthetic environment.")
        self.environment = environment
        if type(interval) is not int or not MIN_INTERVAL <= interval <= MAX_INTERVAL:
            raise LifeError('Clock interval must be 1..3600 seconds.')
        self._configure(True, 'sun_runtime_local')
        self.vault_path = Path(db).expanduser().resolve()
        if not self.vault_path.parent.is_dir():
            raise LifeError('Create the private parent directory first.')
        self.owner = OwnerLock(self.vault_path.with_name(self.vault_path.name + '.lock'))
        self.interval = interval
        self.halt_clock = Event()
        self.worker = None
        self.fault = False
        self.closed = False
        try:
            if self.vault_path.exists():
                with SunVault(self.vault_path) as vault:
                    loaded = vault.recover_verified(self.life, self.mission, self.approval, LABEL)
                self.trace, self.entity_id = loaded['trace'], loaded['entity_id']
                if len(self.trace['inputs']) > MAX_STEPS + 1:
                    raise LifeError('Stored runtime budget exceeded.')
                if len(self.trace['inputs']) == MAX_STEPS + 1 and not self.trace['inputs'][-1].get('manager_stop'):
                    raise LifeError('Stored runtime budget exceeded.')
            else:
                # Restrict POSIX permissions before SQLite writes state.
                fd = os.open(self.vault_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
                self.trace = run_mission(self.life, self.mission, self.approval, [])
                self.entity_id = self._ingest(self.trace)['entity_id']
        except BaseException:
            self.owner.close()
            raise

    def _ingest(self, trace):
        return ingest_trace(self.vault_path, self.life, self.mission, self.approval, trace, LABEL)

    def _next(self, expected_trace_sha256, frame):
        with self.lock:
            if self.closed or (self.fault and not frame.get('manager_stop')):
                raise LifeError('Runtime closed or clock fault; no new signals admitted.')
            result = super()._next(expected_trace_sha256, frame)
            if self.trace['final']['life']['stopped'] or len(self.trace['inputs']) >= MAX_STEPS:
                self.halt_clock.set()
            return result

    def status(self):
        with self.lock:
            s = super().status()
            if self.closed:
                clock = 'closed'
            elif self.fault:
                clock = 'fault'
            elif s['life']['stopped']:
                clock = 'stopped'
            elif s['frames_used'] >= MAX_STEPS:
                clock = 'budget_exhausted'
            elif self.worker is not None and self.worker.is_alive() and not self.halt_clock.is_set():
                clock = 'running'
            else:
                clock = 'idle'
            s.update(mode='persistent-local-synthetic', identity_scope='dedicated_local_vault',
                     continuous_background=(clock == 'running'),
                     clock={'state': clock, 'interval_seconds': self.interval,
                            'observation_policy': describe(self.environment)['clock_observations'],
                            'offline_catchup': False}, environment=describe(self.environment))
            return s

    def snapshot(self):
        """One atomic read of status, projection and verified memory at a revision."""
        with self.lock:
            return {'format':'sun-runtime-snapshot/0.1','status':self.status(),
                    'projection':self.projection(),'memory':self.memory()}

    def start_clock(self):
        with self.lock:
            if self.closed or self.fault:
                raise LifeError('Cannot start a closed or faulted clock.')
            if self.worker is not None:
                raise LifeError('Clock already started.')
            if self.trace['final']['life']['stopped'] or len(self.trace['inputs']) >= MAX_STEPS:
                return  # Readable, no resurrection.
            self.worker = Thread(target=self._clock, name='sun-local-clock', daemon=True)
            self.worker.start()

    def _clock(self):
        # Event.wait uses monotonic waiting. No catchup ticks while offline.
        while not self.halt_clock.wait(self.interval):
            with self.lock:
                if self.halt_clock.is_set() or self.closed:
                    return
                try:
                    tick = self.trace['final']['life']['tick'] + 1
                    self.advance(self.trace['sha256'], observation(self.environment, tick))
                except Exception:
                    # Fail closed: the last committed state is retained. User
                    # must inspect/restart deliberately; never fabricate a tick.
                    self.fault = True
                    self.halt_clock.set()
                    return

    def close(self):
        with self.lock:
            if self.closed:
                return
            self.closed = True
            self.halt_clock.set()
        if self.worker is not None and self.worker is not current_thread():
            self.worker.join()
        self.owner.close()
