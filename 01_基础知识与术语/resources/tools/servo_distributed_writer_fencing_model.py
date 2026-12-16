"""Protocol model for lease epochs and resource-side fencing."""
from __future__ import annotations
from dataclasses import dataclass
from threading import Lock
from typing import Any

class LeaseBusy(RuntimeError): pass
class StaleFence(RuntimeError): pass
class FenceNotInstalled(RuntimeError): pass
class OperationReplayConflict(RuntimeError): pass

@dataclass(frozen=True)
class LeaseGrant:
    owner: str
    fencing_token: int
    expires_at: float

class LeaseAuthorityModel:
    """Deterministic fake coordinator; not an etcd/Consul implementation."""
    def __init__(self) -> None:
        self._epoch = 0
        self._owner: str | None = None
        self._expires_at = 0.0

    def acquire(self, owner: str, *, now: float, ttl: float) -> LeaseGrant:
        if not owner or ttl <= 0:
            raise ValueError("owner must be non-empty and ttl must be positive")
        if self._owner is not None and now < self._expires_at:
            raise LeaseBusy(f"lease is still held by {self._owner}")
        self._epoch += 1
        self._owner = owner
        self._expires_at = now + ttl
        return LeaseGrant(owner, self._epoch, self._expires_at)

    def is_valid(self, grant: LeaseGrant, *, now: float) -> bool:
        return (
            grant.owner == self._owner
            and grant.fencing_token == self._epoch
            and now < self._expires_at
        )

class UnfencedSideEffectModel:
    """A downstream side effect that deliberately ignores fencing tokens."""
    def __init__(self) -> None:
        self.value = 0
        self.accepted: list[tuple[str, int, str]] = []

    def apply(self, owner: str, token: int, operation_id: str) -> int:
        self.value += 1
        self.accepted.append((owner, token, operation_id))
        return self.value

class FencedResourceModel:
    """Resource-side fence gate; activation and effects share one lock."""
    SCHEMA = 1

    def __init__(self) -> None:
        self.high_water = 0
        self.value = 0
        self._operations: dict[str, tuple[int, int]] = {}
        self._guard = Lock()

    def activate_epoch(self, token: int) -> None:
        if type(token) is not int or token <= 0:
            raise ValueError("fencing token must be a positive integer")
        with self._guard:
            if token < self.high_water:
                raise StaleFence(
                    f"cannot activate old token {token}; high-water is {self.high_water}"
                )
            self.high_water = max(self.high_water, token)

    def apply(self, token: int, operation_id: str) -> tuple[int, bool]:
        if type(token) is not int or token <= 0 or not operation_id:
            raise ValueError("positive token and non-empty operation ID are required")
        with self._guard:
            if token < self.high_water:
                raise StaleFence(
                    f"request token {token} is older than high-water {self.high_water}"
                )
            if token > self.high_water:
                raise FenceNotInstalled(
                    f"token {token} must be activated before side effects"
                )
            previous = self._operations.get(operation_id)
            if previous is not None:
                previous_token, previous_value = previous
                if previous_token != token:
                    raise OperationReplayConflict(
                        "operation ID was previously committed by another epoch"
                    )
                return previous_value, True
            self.value += 1
            self._operations[operation_id] = (token, self.value)
            return self.value, False

    def snapshot(self) -> dict[str, Any]:
        with self._guard:
            return {
                "schema": self.SCHEMA,
                "high_water": self.high_water,
                "value": self.value,
                "operations": [
                    [op_id, token, result]
                    for op_id, (token, result) in sorted(self._operations.items())
                ],
            }

    @classmethod
    def from_snapshot(cls, snapshot: dict[str, Any]) -> "FencedResourceModel":
        if not isinstance(snapshot, dict) or set(snapshot) != {
            "schema", "high_water", "value", "operations"
        }:
            raise ValueError("invalid fenced-resource snapshot fields")
        if snapshot["schema"] != cls.SCHEMA:
            raise ValueError("unsupported snapshot schema")
        high_water, value = snapshot["high_water"], snapshot["value"]
        if type(high_water) is not int or high_water < 0:
            raise ValueError("high_water must be a non-negative integer")
        if type(value) is not int or value < 0:
            raise ValueError("value must be a non-negative integer")
        operations = snapshot["operations"]
        if not isinstance(operations, list):
            raise ValueError("operations must be a list")
        restored = cls()
        restored.high_water, restored.value = high_water, value
        for entry in operations:
            if (
                not isinstance(entry, list) or len(entry) != 3
                or not isinstance(entry[0], str)
                or type(entry[1]) is not int or type(entry[2]) is not int
                or entry[1] <= 0 or entry[2] <= 0
            ):
                raise ValueError("invalid operation snapshot entry")
            if entry[0] in restored._operations:
                raise ValueError("duplicate operation ID")
            restored._operations[entry[0]] = (entry[1], entry[2])
        return restored

class UnconditionalNVIncrementModel:
    """Minimal NV increment surface with no application fencing argument."""
    def __init__(self, initial: int = 0) -> None:
        self.value = initial

    def increment(self) -> int:
        self.value += 1
        return self.value
