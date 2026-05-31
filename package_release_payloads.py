from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


PROJECT_ROOT = Path(__file__).resolve().parent
DIST_DIR = PROJECT_ROOT / "dist"
RELEASE_DIR = PROJECT_ROOT / "release"
MANIFEST_PATH = RELEASE_DIR / "payload-manifest.json"


@dataclass(frozen=True)
class PlatformPayload:
    slug: str
    source_name: str
    archive_name: str

    @property
    def source_path(self) -> Path:
        return DIST_DIR / self.source_name

    @property
    def archive_path(self) -> Path:
        return RELEASE_DIR / self.archive_name


PLATFORM_PAYLOADS = {
    "windows": PlatformPayload("windows", "ChemistrY.exe", "ChemistrY-windows.zip"),
    "linux": PlatformPayload("linux", "ChemistrY", "ChemistrY-linux.zip"),
    "macos": PlatformPayload("macos", "ChemistrY.app", "ChemistrY-macos.zip"),
}


class PackagingError(RuntimeError):
    """Raised when a release payload cannot be created safely."""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Package native ChemistrY dist artifacts into standardized release zip payloads."
    )
    parser.add_argument(
        "--platform",
        choices=(*PLATFORM_PAYLOADS.keys(), "all"),
        default="all",
        help="Platform payload to create. Defaults to packaging every available artifact.",
    )
    return parser.parse_args()


def iter_archive_members(source_path: Path) -> list[tuple[Path, str]]:
    if source_path.is_file():
        return [(source_path, source_path.name)]

    members: list[tuple[Path, str]] = []
    for child in sorted(source_path.rglob("*")):
        if child.is_file():
            members.append((child, child.relative_to(source_path.parent).as_posix()))
    return members


def sha256_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_payload(payload: PlatformPayload) -> dict[str, object]:
    source_path = payload.source_path
    if not source_path.exists():
        raise PackagingError(
            f"Missing native artifact for {payload.slug}: {source_path}. "
            "Run the native build first before packaging release payloads."
        )

    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    if payload.archive_path.exists():
        payload.archive_path.unlink()

    with ZipFile(payload.archive_path, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for member_path, archive_name in iter_archive_members(source_path):
            archive.write(member_path, archive_name)

    return {
        "platform": payload.slug,
        "source": str(source_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "archive": str(payload.archive_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "sha256": sha256_digest(payload.archive_path),
        "file_size": payload.archive_path.stat().st_size,
    }


def write_manifest(entries: list[dict[str, object]]) -> None:
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "payloads": entries,
    }
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def resolve_targets(selected_platform: str) -> list[PlatformPayload]:
    if selected_platform != "all":
        return [PLATFORM_PAYLOADS[selected_platform]]

    return list(PLATFORM_PAYLOADS.values())


def main() -> int:
    args = parse_args()
    targets = resolve_targets(args.platform)
    packaged_entries: list[dict[str, object]] = []
    missing_platforms: list[str] = []

    for payload in targets:
        if not payload.source_path.exists():
            if args.platform == "all":
                missing_platforms.append(payload.slug)
                continue
            raise PackagingError(
                f"Missing native artifact for {payload.slug}: {payload.source_path}. "
                "Run the native build first before packaging release payloads."
            )

        entry = package_payload(payload)
        packaged_entries.append(entry)
        print(
            f"Packaged {payload.slug}: {entry['archive']} "
            f"(sha256={entry['sha256']}, bytes={entry['file_size']})"
        )

    if not packaged_entries:
        raise PackagingError(
            "No dist artifacts were available to package. "
            "Build the native ChemistrY application first."
        )

    write_manifest(packaged_entries)
    print(f"Wrote payload manifest: {MANIFEST_PATH.relative_to(PROJECT_ROOT)}")

    if missing_platforms:
        missing = ", ".join(sorted(missing_platforms))
        print(f"Skipped missing platform artifacts: {missing}")

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PackagingError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

