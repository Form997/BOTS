"""DCL 0.4 Sealed Mesh Bundle (.dcogm — DOTS Cognitive Mesh Archive).

Binary layout (big-endian):
  [0..4)    Magic bytes: b"DCLM"
  [4..6)    Bundle version: uint8 major (0), uint8 minor (1)
  [6..8)    Unit count: uint16
  [...]     Repeated `unit_count` times in topological link order:
              uint32 dcb_len + raw `.dcb` bytes
  [last 32] Raw SHA-256 digest over all preceding bytes
"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from typing import List, Tuple

from .linker import resolve_link_order

MAX_BUNDLE_BYTES = 128 * 1024 * 1024

DCM_MAGIC = b"DCLM"
DCM_VERSION_MAJOR = 0
DCM_VERSION_MINOR = 1


class DclBundleError(ValueError):
    """Raised when a .dcm bundle is malformed or fails SHA-256 integrity verification."""


@dataclass(frozen=True)
class DecodedDcm:
    version: Tuple[int, int]
    unit_names: Tuple[str, ...]
    dcb_blobs: Tuple[bytes, ...]
    sha256_hex: str


def pack_mesh_bundle(dcb_blobs: List[bytes]) -> bytes:
    """Link `.dcb` units in topological order and pack them into a sealed `.dcm` binary."""
    if not dcb_blobs or len(dcb_blobs) > 65535:
        raise DclBundleError("Mesh must contain 1..65535 units.")
    if sum(len(b) + 4 for b in dcb_blobs) + 40 > MAX_BUNDLE_BYTES:
        raise DclBundleError("Bundle exceeds the development profile size limit.")
    ordered = resolve_link_order(dcb_blobs)
    body = bytearray()
    body.extend(DCM_MAGIC)
    body.extend(struct.pack(">BBH", DCM_VERSION_MAJOR, DCM_VERSION_MINOR, len(ordered)))
    for _name, blob, _decoded in ordered:
        body.extend(struct.pack(">I", len(blob)))
        body.extend(blob)
    digest = hashlib.sha256(bytes(body)).digest()
    body.extend(digest)
    return bytes(body)


def unpack_mesh_bundle(bundle: bytes) -> DecodedDcm:
    """Verify `.dcm` magic header and SHA-256 trailer, then extract linked `.dcb` units."""
    if len(bundle) > MAX_BUNDLE_BYTES:
        raise DclBundleError("Bundle exceeds the development profile size limit.")
    if len(bundle) < 4 + 2 + 2 + 32:
        raise DclBundleError("Mesh bundle is too short to be valid .dcm.")
    if bundle[:4] != DCM_MAGIC:
        raise DclBundleError("Invalid .dcm magic header (expected 'DCLM').")

    payload = bundle[:-32]
    claimed = bundle[-32:]
    actual = hashlib.sha256(payload).digest()
    if actual != claimed:
        raise DclBundleError("Mesh bundle SHA-256 integrity check failed (tampered .dcm).")

    ver_major, ver_minor, unit_count = struct.unpack_from(">BBH", payload, 4)
    if (ver_major, ver_minor) != (DCM_VERSION_MAJOR, DCM_VERSION_MINOR):
        raise DclBundleError("Unsupported DCLM version; rebuild .dcogm to DCLM/0.1.")
    if not unit_count:
        raise DclBundleError("Mesh bundle must contain at least one unit.")
    offset = 8
    blobs: List[bytes] = []
    for _ in range(unit_count):
        if offset + 4 > len(payload):
            raise DclBundleError("Truncated .dcm unit length header.")
        (dcb_len,) = struct.unpack_from(">I", payload, offset)
        offset += 4
        if offset + dcb_len > len(payload):
            raise DclBundleError("Truncated .dcm unit payload.")
        blobs.append(payload[offset : offset + dcb_len])
        offset += dcb_len

    if offset != len(payload):
        raise DclBundleError("Unexpected trailing bytes in .dcm payload.")

    ordered = resolve_link_order(blobs)
    if blobs != [blob for _, blob, _ in ordered]:
        raise DclBundleError("Mesh bundle units are not in canonical link order.")
    return DecodedDcm(
        version=(ver_major, ver_minor),
        unit_names=tuple(name for name, _, _ in ordered),
        dcb_blobs=tuple(blob for _, blob, _ in ordered),
        sha256_hex=actual.hex(),
    )
