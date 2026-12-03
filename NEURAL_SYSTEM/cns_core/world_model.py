"""Temporal World Model with conflict preservation and reproducible snapshots (CNS Spec 0.1 §7.3)."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from CORE.dots_foundation import (
    DataClassification,
    EpistemicState,
    generate_canonical_id,
    validate_canonical_id,
    validate_rfc3339_timestamp,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class Entity:
    entity_id: str
    entity_type: str
    attributes: Dict[str, Any]
    identity_confidence: float
    source_id: str
    classification: DataClassification = DataClassification.INTERNAL
    access_scope: str = "default"

    def __post_init__(self) -> None:
        validate_canonical_id(self.entity_id)
        if not (0.0 <= self.identity_confidence <= 1.0):
            raise ValueError("identity_confidence must be in [0.0, 1.0].")


@dataclass(frozen=True)
class EntityStateRecord:
    state_id: str
    entity_id: str
    property_name: str
    value: Any
    valid_from: str
    valid_until: Optional[str]
    recorded_at: str
    source_id: str
    epistemic_state: EpistemicState
    superseded_by: Optional[str] = None

    def __post_init__(self) -> None:
        validate_canonical_id(self.state_id)
        validate_canonical_id(self.entity_id)
        validate_rfc3339_timestamp(self.valid_from)
        if self.valid_until is not None:
            validate_rfc3339_timestamp(self.valid_until)
        validate_rfc3339_timestamp(self.recorded_at)


@dataclass(frozen=True)
class StateConflict:
    conflict_id: str
    entity_id: str
    property_name: str
    conflicting_state_ids: Tuple[str, ...]
    detected_at: str
    resolved: bool = False
    resolution_note: Optional[str] = None


@dataclass(frozen=True)
class WorldSnapshot:
    snapshot_id: str
    created_at: str
    entities: Dict[str, Entity]
    states: List[EntityStateRecord]
    conflicts: List[StateConflict]


class WorldModel:
    """Time-aware, provenance-bearing working model preserving conflicts and snapshots."""

    def __init__(self) -> None:
        self._entities: Dict[str, Entity] = {}
        self._states: List[EntityStateRecord] = []
        self._conflicts: List[StateConflict] = []

    def upsert_entity(self, entity: Entity) -> Entity:
        self._entities[entity.entity_id] = entity
        return entity

    def get_entity(self, entity_id: str) -> Optional[Entity]:
        return self._entities.get(entity_id)

    def record_state(
        self,
        *,
        entity_id: str,
        property_name: str,
        value: Any,
        valid_from: str,
        source_id: str,
        epistemic_state: EpistemicState = EpistemicState.OBSERVED,
        valid_until: Optional[str] = None,
    ) -> Tuple[EntityStateRecord, Optional[StateConflict]]:
        """Record a temporal state observation; preserve conflicting observations explicitly."""
        if entity_id not in self._entities:
            raise KeyError(f"Unknown entity_id: {entity_id}")
        if epistemic_state == EpistemicState.VERIFIED:
            raise PermissionError(
                "World Model observations cannot be recorded directly as VERIFIED."
            )

        record = EntityStateRecord(
            state_id=generate_canonical_id("state"),
            entity_id=entity_id,
            property_name=property_name,
            value=value,
            valid_from=valid_from,
            valid_until=valid_until,
            recorded_at=_now_iso(),
            source_id=source_id,
            epistemic_state=epistemic_state,
        )

        # Detect active non-superseded observations for the same entity+property with different values.
        active_same = [
            s
            for s in self._states
            if s.entity_id == entity_id
            and s.property_name == property_name
            and s.superseded_by is None
            and s.value != value
        ]
        self._states.append(record)

        conflict: Optional[StateConflict] = None
        if active_same:
            conflict = StateConflict(
                conflict_id=generate_canonical_id("conflict"),
                entity_id=entity_id,
                property_name=property_name,
                conflicting_state_ids=tuple(
                    [s.state_id for s in active_same] + [record.state_id]
                ),
                detected_at=_now_iso(),
            )
            self._conflicts.append(conflict)
        return record, conflict

    def active_states(self, entity_id: str, property_name: Optional[str] = None) -> List[EntityStateRecord]:
        return [
            s
            for s in self._states
            if s.entity_id == entity_id
            and s.superseded_by is None
            and (property_name is None or s.property_name == property_name)
        ]

    def unresolved_conflicts(self) -> List[StateConflict]:
        return [c for c in self._conflicts if not c.resolved]

    def snapshot(self) -> WorldSnapshot:
        return WorldSnapshot(
            snapshot_id=generate_canonical_id("snapshot"),
            created_at=_now_iso(),
            entities=copy.deepcopy(self._entities),
            states=copy.deepcopy(self._states),
            conflicts=copy.deepcopy(self._conflicts),
        )

    def restore(self, snapshot: WorldSnapshot) -> None:
        """Restore World Model state to a prior approved snapshot."""
        self._entities = copy.deepcopy(snapshot.entities)
        self._states = copy.deepcopy(snapshot.states)
        self._conflicts = copy.deepcopy(snapshot.conflicts)
