"""Adapters between the legacy timeline widget state and the domain project model.

The bridge keeps legacy UI state lossless while the UI is migrated to domain
commands. Existing project metadata is reused whenever the corresponding media
or track still exists.
"""
from __future__ import annotations

import os
from dataclasses import replace
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from uuid import uuid4

from app.domain.media import AssetKind, MediaAsset
from app.domain.project import Project, ProjectProfile
from app.domain.timebase import Timebase
from app.domain.timeline import Clip, Track, TrackKind

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
_TRACKS = (
    ("V1", TrackKind.VIDEO),
    ("OVERLAY", TrackKind.OVERLAY),
    ("SFX", TrackKind.AUDIO),
    ("SUBTITLES", TrackKind.SUBTITLE),
    ("MUSIC", TrackKind.AUDIO),
)


def _asset_kind(path: str) -> AssetKind:
    suffix = Path(path).suffix.lower()
    if suffix in VIDEO_EXTENSIONS:
        return AssetKind.VIDEO
    if suffix in AUDIO_EXTENSIONS:
        return AssetKind.AUDIO
    if suffix in IMAGE_EXTENSIONS:
        return AssetKind.IMAGE
    raise ValueError(f"Unsupported media file type: {suffix or '(no extension)'}")


def _path_key(path: str) -> str:
    """Normalize path identity according to the host operating system."""
    return os.path.normcase(os.path.normpath(str(Path(path).expanduser().resolve())))


def project_from_timeline_state(
    *,
    name: str,
    media_paths: list[str],
    clips: list[dict],
    project_id: str | None = None,
    existing_project: Project | None = None,
    profile: ProjectProfile | None = None,
    timebase: Timebase | None = None,
) -> Project:
    """Build a validated immutable Project without discarding existing metadata."""
    if existing_project is not None and not isinstance(existing_project, Project):
        raise TypeError("existing_project must be a Project or None")
    if profile is not None and not isinstance(profile, ProjectProfile):
        raise TypeError("profile must be a ProjectProfile or None")
    if timebase is not None and not isinstance(timebase, Timebase):
        raise TypeError("timebase must be a Timebase or None")

    selected_timebase = timebase or (existing_project.timebase if existing_project else Timebase())
    selected_profile = profile or (
        existing_project.profile if existing_project else ProjectProfile(
            frame_rate_num=selected_timebase.frame_rate_num,
            frame_rate_den=selected_timebase.frame_rate_den,
        )
    )
    if (selected_profile.frame_rate_num, selected_profile.frame_rate_den) != (
        selected_timebase.frame_rate_num, selected_timebase.frame_rate_den
    ):
        raise ValueError("Project profile frame rate must match the selected timebase")

    normalized_paths = list(dict.fromkeys(
        str(Path(path).expanduser().resolve()) for path in media_paths
    ))
    existing_assets = {
        _path_key(asset.uri): asset
        for asset in existing_project.media_assets
    } if existing_project else {}
    assets_by_path: dict[str, MediaAsset] = {}
    for path in normalized_paths:
        previous = existing_assets.get(_path_key(path))
        if previous is not None:
            if previous.kind is not _asset_kind(path):
                raise ValueError(f"Existing media metadata conflicts with file type: {path}")
            assets_by_path[path] = replace(previous, uri=path)
        else:
            assets_by_path[path] = MediaAsset(
                id=str(uuid4()), uri=path, kind=_asset_kind(path)
            )

    clips_by_track: list[list[Clip]] = [[] for _ in _TRACKS]
    for item in clips:
        if not isinstance(item, dict):
            raise ValueError("Timeline clip state must be an object")
        try:
            source_path = str(Path(item["asset_path"]).expanduser().resolve())
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Timeline clip must contain a valid asset_path") from exc
        asset = assets_by_path.get(source_path)
        if asset is None:
            raise ValueError(f"Timeline clip references unimported media: {source_path}")

        track_index = item.get("track", 0)
        if isinstance(track_index, bool) or not isinstance(track_index, int) or not 0 <= track_index < len(_TRACKS):
            raise ValueError("Timeline clip has an invalid track index")

        if "start_frame" in item:
            start_frame = item["start_frame"]
        else:
            start_frame = selected_timebase.seconds_to_frame(
                Fraction(str(item.get("start", 0))), rounding="nearest"
            )
        if "duration_frames" in item:
            duration_frames = item["duration_frames"]
        else:
            duration_frames = selected_timebase.seconds_to_frame(
                Fraction(str(item.get("duration", 0))), rounding="nearest"
            )
        if isinstance(start_frame, bool) or not isinstance(start_frame, int) or start_frame < 0:
            raise ValueError("Timeline clip start_frame must be a non-negative integer")
        if isinstance(duration_frames, bool) or not isinstance(duration_frames, int) or duration_frames <= 0:
            raise ValueError("Timeline clip duration must be a positive integer")

        source_in_frame = item.get("source_in_frame")
        if source_in_frame is None:
            source_in_frame = selected_timebase.seconds_to_frame(
                Fraction(str(item.get("source_in", 0))), rounding="nearest"
            )
        if isinstance(source_in_frame, bool) or not isinstance(source_in_frame, int) or source_in_frame < 0:
            raise ValueError("Timeline clip source_in_frame must be a non-negative integer")

        clips_by_track[track_index].append(Clip(
            id=item.get("id") or str(uuid4()),
            asset_id=asset.id,
            start_frame=start_frame,
            duration_frames=duration_frames,
            source_in_frame=source_in_frame,
        ))

    previous_tracks = {
        (track.order, track.kind): track
        for track in existing_project.tracks
    } if existing_project else {}
    tracks: list[Track] = []
    for index, (track_name, track_kind) in enumerate(_TRACKS):
        previous = previous_tracks.get((index, track_kind))
        tracks.append(Track(
            id=previous.id if previous else str(uuid4()),
            name=previous.name if previous else track_name,
            kind=track_kind,
            order=index,
            clips=tuple(sorted(clips_by_track[index], key=lambda clip: (clip.start_frame, clip.id))),
            muted=previous.muted if previous else False,
            hidden=previous.hidden if previous else False,
            locked=previous.locked if previous else False,
        ))

    now = datetime.now(timezone.utc).isoformat()
    return Project(
        id=project_id or (existing_project.id if existing_project else str(uuid4())),
        name=name,
        profile=selected_profile,
        timebase=selected_timebase,
        media_assets=tuple(assets_by_path[path] for path in normalized_paths),
        tracks=tuple(tracks),
        schema_version=existing_project.schema_version if existing_project else 1,
        created_at=existing_project.created_at if existing_project else now,
        updated_at=now,
    )


def timeline_state_from_project(project: Project) -> tuple[list[str], list[dict]]:
    """Convert a domain Project into display state while retaining exact frame data."""
    asset_paths = {asset.id: asset.uri for asset in project.media_assets}
    media_paths = list(asset_paths.values())
    clips: list[dict] = []
    for track in project.tracks:
        for clip in track.clips:
            path = asset_paths[clip.asset_id]
            clips.append({
                "id": clip.id,
                "name": Path(path).stem[:20],
                "asset_path": path,
                "track": track.order,
                "start": float(project.timebase.frame_to_seconds(clip.start_frame)),
                "duration": float(project.timebase.frame_to_seconds(clip.duration_frames)),
                "source_in": float(project.timebase.frame_to_seconds(clip.source_in_frame)),
                "start_frame": clip.start_frame,
                "duration_frames": clip.duration_frames,
                "source_in_frame": clip.source_in_frame,
            })
    return media_paths, clips
