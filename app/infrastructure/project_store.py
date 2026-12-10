"""Versioned, atomic JSON persistence for PersianCut projects.

The store contains no Qt or FFmpeg dependencies. It writes to a sibling
temporary file and atomically replaces the destination only after the full
payload has been flushed successfully.
"""
from __future__ import annotations

from dataclasses import asdict
from fractions import Fraction
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from app.domain.errors import DomainError
from app.domain.media import AssetAvailability, AssetKind, MediaAsset
from app.domain.project import Project, ProjectProfile
from app.domain.timebase import Timebase
from app.domain.timeline import Clip, Track, TrackKind

CURRENT_FILE_VERSION = 1
DEFAULT_MAX_FILE_BYTES = 64 * 1024 * 1024


class ProjectFileError(ValueError):
    """Raised when a project file is invalid, unsupported, or cannot be saved."""


def _mapping(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProjectFileError(f"{field} must be a JSON object")
    return value


def _integer(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ProjectFileError(f"{field} must be an integer")
    return value


class ProjectSerializer:
    """Convert domain objects to and from the stable JSON project format."""

    @staticmethod
    def to_dict(project: Project) -> dict[str, Any]:
        if not isinstance(project, Project):
            raise TypeError("project must be a Project instance")
        return {
            "file_version": CURRENT_FILE_VERSION,
            "project": {
                "id": project.id,
                "name": project.name,
                "schema_version": project.schema_version,
                "created_at": project.created_at,
                "updated_at": project.updated_at,
                "profile": asdict(project.profile),
                "timebase": {
                    "frame_rate_num": project.timebase.frame_rate_num,
                    "frame_rate_den": project.timebase.frame_rate_den,
                },
                "media_assets": [
                    {
                        "id": asset.id,
                        "uri": asset.uri,
                        "kind": asset.kind.value,
                        "availability": asset.availability.value,
                        "duration_frames": asset.duration_frames,
                        "frame_rate_num": asset.frame_rate_num,
                        "frame_rate_den": asset.frame_rate_den,
                        "width": asset.width,
                        "height": asset.height,
                        "video_codec": asset.video_codec,
                        "audio_codec": asset.audio_codec,
                        "size_bytes": asset.size_bytes,
                    }
                    for asset in project.media_assets
                ],
                "tracks": [
                    {
                        "id": track.id,
                        "name": track.name,
                        "kind": track.kind.value,
                        "order": track.order,
                        "muted": track.muted,
                        "hidden": track.hidden,
                        "locked": track.locked,
                        "clips": [
                            {
                                "id": clip.id,
                                "asset_id": clip.asset_id,
                                "start_frame": clip.start_frame,
                                "duration_frames": clip.duration_frames,
                                "source_in_frame": clip.source_in_frame,
                                "enabled": clip.enabled,
                                "playback_rate": [clip.playback_rate.numerator, clip.playback_rate.denominator],
                            }
                            for clip in track.clips
                        ],
                    }
                    for track in project.tracks
                ],
            },
        }


    @staticmethod
    def _migrate_legacy_ui_project(root: dict[str, Any]) -> Project:
        """Migrate the previous UI's 0.2.0 JSON layout into the domain model."""
        from app.application.ui_project_bridge import project_from_timeline_state

        media = root.get("media")
        clips = root.get("clips")
        if not isinstance(media, list) or any(not isinstance(path, str) for path in media):
            raise ProjectFileError("Legacy project media must be a list of paths")
        if not isinstance(clips, list):
            raise ProjectFileError("Legacy project clips must be a list")
        names: dict[str, list[str]] = {}
        for path in media:
            key = Path(path).stem[:20]
            names.setdefault(key, []).append(path)
        migrated_clips: list[dict[str, Any]] = []
        for raw in clips:
            item = _mapping(raw, "legacy clip")
            source_path = item.get("asset_path")
            if source_path is None:
                matches = names.get(item.get("name"), [])
                if len(matches) != 1:
                    raise ProjectFileError(
                        "Cannot safely relink a legacy clip because its media name is missing or ambiguous"
                    )
                source_path = matches[0]
            migrated_clips.append({
                "id": item.get("id"),
                "asset_path": source_path,
                "track": item.get("track", 0),
                "start": item.get("start", 0),
                "duration": item.get("duration", 0),
            })
        try:
            return project_from_timeline_state(
                name=str(root.get("name") or "Imported Project"),
                media_paths=media,
                clips=migrated_clips,
                project_id=root.get("project_id"),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ProjectFileError(f"Could not migrate legacy project: {exc}") from exc

    @staticmethod
    def from_dict(payload: Any) -> Project:
        root = _mapping(payload, "root")
        if "file_version" not in root:
            if root.get("version") == "0.2.0":
                return ProjectSerializer._migrate_legacy_ui_project(root)
            raise ProjectFileError("Missing or unsupported project file version")
        version = _integer(root.get("file_version"), "file_version")
        if version != CURRENT_FILE_VERSION:
            raise ProjectFileError(f"Unsupported project file version: {version}")
        data = _mapping(root.get("project"), "project")
        try:
            profile_data = _mapping(data["profile"], "project.profile")
            timebase_data = _mapping(data["timebase"], "project.timebase")
            profile = ProjectProfile(**profile_data)
            timebase = Timebase(
                _integer(timebase_data["frame_rate_num"], "timebase.frame_rate_num"),
                _integer(timebase_data["frame_rate_den"], "timebase.frame_rate_den"),
            )
            assets = tuple(
                MediaAsset(
                    id=item["id"], uri=item["uri"], kind=AssetKind(item["kind"]),
                    availability=AssetAvailability(item.get("availability", "unknown")),
                    duration_frames=item.get("duration_frames"),
                    frame_rate_num=item.get("frame_rate_num"), frame_rate_den=item.get("frame_rate_den"),
                    width=item.get("width"), height=item.get("height"),
                    video_codec=item.get("video_codec"), audio_codec=item.get("audio_codec"),
                    size_bytes=item.get("size_bytes"),
                )
                for item in (_mapping(x, "media_asset") for x in data["media_assets"])
            )
            tracks_list: list[Track] = []
            for raw_track in data["tracks"]:
                item = _mapping(raw_track, "track")
                clips: list[Clip] = []
                for raw_clip in item["clips"]:
                    clip_data = _mapping(raw_clip, "clip")
                    rate = clip_data.get("playback_rate", [1, 1])
                    if not isinstance(rate, list) or len(rate) != 2:
                        raise ProjectFileError("clip.playback_rate must be [numerator, denominator]")
                    clips.append(Clip(
                        id=clip_data["id"], asset_id=clip_data["asset_id"],
                        start_frame=clip_data["start_frame"], duration_frames=clip_data["duration_frames"],
                        source_in_frame=clip_data.get("source_in_frame", 0),
                        enabled=clip_data.get("enabled", True),
                        playback_rate=Fraction(
                            _integer(rate[0], "playback_rate numerator"),
                            _integer(rate[1], "playback_rate denominator"),
                        ),
                    ))
                tracks_list.append(Track(
                    id=item["id"], name=item["name"], kind=TrackKind(item["kind"]),
                    order=item["order"], clips=tuple(clips), muted=item.get("muted", False),
                    hidden=item.get("hidden", False), locked=item.get("locked", False),
                ))
            return Project(
                id=data["id"], name=data["name"], profile=profile, timebase=timebase,
                media_assets=assets, tracks=tuple(tracks_list),
                schema_version=data["schema_version"],
                created_at=data["created_at"], updated_at=data["updated_at"],
            )
        except ProjectFileError:
            raise
        except (KeyError, TypeError, ValueError, ZeroDivisionError, DomainError) as exc:
            raise ProjectFileError(f"Invalid project data: {exc}") from exc


class ProjectFileStore:
    """Read and atomically write .pcut JSON project files."""

    def __init__(self, *, max_file_bytes: int = DEFAULT_MAX_FILE_BYTES) -> None:
        if isinstance(max_file_bytes, bool) or not isinstance(max_file_bytes, int) or max_file_bytes <= 0:
            raise ValueError("max_file_bytes must be a positive integer")
        self._max_file_bytes = max_file_bytes

    def save(self, project: Project, path: str | Path) -> Path:
        destination = Path(path).expanduser().resolve()
        if destination.suffix.lower() not in {".pcut", ".json"}:
            raise ProjectFileError("Project file extension must be .pcut or .json")
        destination.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(
            ProjectSerializer.to_dict(project), ensure_ascii=False, indent=2,
            sort_keys=True, allow_nan=False,
        ).encode("utf-8")
        if len(encoded) > self._max_file_bytes:
            raise ProjectFileError("Serialized project exceeds configured size limit")

        temp_name: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=f".{destination.name}.", suffix=".tmp",
                dir=destination.parent, delete=False,
            ) as temporary:
                temp_name = temporary.name
                temporary.write(encoded)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temp_name, destination)
            temp_name = None
        except OSError as exc:
            raise ProjectFileError(f"Could not save project: {exc}") from exc
        finally:
            if temp_name is not None:
                try:
                    os.unlink(temp_name)
                except FileNotFoundError:
                    pass
        return destination

    def load(self, path: str | Path) -> Project:
        source = Path(path).expanduser().resolve()
        try:
            size = source.stat().st_size
            if size > self._max_file_bytes:
                raise ProjectFileError("Project file exceeds configured size limit")
            raw = source.read_text(encoding="utf-8")
        except OSError as exc:
            raise ProjectFileError(f"Could not read project file: {exc}") from exc
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ProjectFileError(f"Project file contains invalid JSON at line {exc.lineno}") from exc
        return ProjectSerializer.from_dict(payload)
