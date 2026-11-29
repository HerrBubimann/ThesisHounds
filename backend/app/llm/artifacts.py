"""Local integrity inspection only. Never downloads, imports or executes model code."""

import hashlib
from pathlib import Path

from app.llm.model_registry import MagnitudeArtifact, ServingArtifact


def verify_snapshot(
    root: Path, artifact: ServingArtifact | MagnitudeArtifact
) -> dict[str, tuple[int, int, int]]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("ARTIFACT_DIRECTORY_REQUIRED")
    actual = set()
    fingerprints = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("ARTIFACT_SYMLINK_DENIED")
        if not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        actual.add(name)
        if name not in artifact.files:
            raise ValueError("UNMANIFESTED_ARTIFACT_FILE")
        before = path.stat()
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
        after = path.stat()
        fingerprint = (after.st_size, after.st_mtime_ns, after.st_ino)
        if fingerprint != (before.st_size, before.st_mtime_ns, before.st_ino):
            raise ValueError("ARTIFACT_CHANGED_DURING_VERIFICATION")
        if digest.hexdigest() != artifact.files[name]:
            raise ValueError("ARTIFACT_DIGEST_MISMATCH")
        fingerprints[name] = fingerprint
    if actual != artifact.files.keys():
        raise ValueError("ARTIFACT_MANIFEST_INCOMPLETE")
    return fingerprints


def snapshot_unchanged(root: Path, fingerprints: dict) -> bool:
    """Fast recheck of a startup-hashed, read-only snapshot; not remote attestation."""
    if root.is_symlink() or not root.is_dir():
        return False
    actual = set()
    try:
        for path in root.rglob("*"):
            if path.is_symlink():
                return False
            if path.is_file():
                name = path.relative_to(root).as_posix()
                actual.add(name)
                state = path.stat()
                if fingerprints.get(name) != (state.st_size, state.st_mtime_ns, state.st_ino):
                    return False
        return actual == fingerprints.keys()
    except OSError:
        return False
