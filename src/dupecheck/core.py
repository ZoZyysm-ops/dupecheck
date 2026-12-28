"""Read-only duplicate file scanning."""

from __future__ import annotations

import hashlib
import os
import stat
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DuplicateGroup:
    """Files with identical content and size."""

    size_bytes: int
    paths: tuple[str, ...]

    @property
    def reclaimable_bytes(self) -> int:
        return self.size_bytes * (len(self.paths) - 1)


@dataclass(frozen=True)
class ScanError:
    """A path that could not be inspected or read."""

    path: str
    message: str


@dataclass(frozen=True)
class ScanResult:
    """Duplicate groups and non-fatal errors encountered during a scan."""

    groups: tuple[DuplicateGroup, ...]
    errors: tuple[ScanError, ...]


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_duplicates(root: str | os.PathLike[str], *, follow_symlinks: bool = False) -> ScanResult:
    """Find duplicate regular files under *root*, comparing their SHA-256 hashes.

    Files are read in chunks. Symbolic links are skipped unless explicitly enabled,
    and multiple hard links to the same file are counted only once.
    """
    base = Path(root).expanduser().resolve()
    if not base.is_dir():
        raise ValueError(f"not a directory: {root}")

    errors: list[ScanError] = []
    candidates_by_size: dict[int, list[tuple[Path, os.stat_result]]] = defaultdict(list)
    seen_inodes: set[tuple[int, int]] = set()
    seen_directories: set[tuple[int, int]] = set()

    def record_walk_error(error: OSError) -> None:
        errors.append(ScanError(str(error.filename or base), str(error)))

    for current, directories, filenames in os.walk(
        base, followlinks=follow_symlinks, onerror=record_walk_error
    ):
        current_path = Path(current)
        if follow_symlinks:
            try:
                directory_info = current_path.stat()
            except OSError as error:
                errors.append(ScanError(str(current_path), str(error)))
                directories[:] = []
                continue
            directory_inode = (directory_info.st_dev, directory_info.st_ino)
            if directory_info.st_ino and directory_inode in seen_directories:
                directories[:] = []
                continue
            if directory_info.st_ino:
                seen_directories.add(directory_inode)
        else:
            directories[:] = [
                name for name in directories if not (current_path / name).is_symlink()
            ]

        for name in filenames:
            path = current_path / name
            try:
                if path.is_symlink() and not follow_symlinks:
                    continue
                info = path.stat()
            except OSError as error:
                errors.append(ScanError(str(path), str(error)))
                continue

            if not stat.S_ISREG(info.st_mode):
                continue

            inode = (info.st_dev, info.st_ino)
            if info.st_ino and inode in seen_inodes:
                continue
            if info.st_ino:
                seen_inodes.add(inode)
            candidates_by_size[info.st_size].append((path, info))

    groups: list[DuplicateGroup] = []
    for size, candidates in candidates_by_size.items():
        if len(candidates) < 2:
            continue

        paths_by_hash: dict[str, list[str]] = defaultdict(list)
        for path, before in candidates:
            try:
                digest = _hash_file(path)
                after = path.stat()
            except OSError as error:
                errors.append(ScanError(str(path), str(error)))
                continue

            if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (
                after.st_dev,
                after.st_ino,
                after.st_size,
                after.st_mtime_ns,
            ):
                errors.append(ScanError(str(path), "file changed while it was being scanned"))
                continue
            paths_by_hash[digest].append(str(path))

        for paths in paths_by_hash.values():
            if len(paths) > 1:
                groups.append(DuplicateGroup(size, tuple(sorted(paths))))

    groups.sort(key=lambda group: (group.paths[0], group.size_bytes))
    return ScanResult(tuple(groups), tuple(errors))
