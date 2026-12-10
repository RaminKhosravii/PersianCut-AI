"""Adapters between the legacy timeline widget state and the domain project model.

This module is deliberately Qt-free so the conversion can be tested without a GUI.
"""
from __future__ import annotations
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


def project_from_timeline_state(
    *, name: str, media_paths: list[str], clips: list[dict], project_id: str | None = None,
) -> Project:
    """Build a validated immutable Project from the current UI state."""
    timebase = Timebase(30, 1)
    normalized_paths = list(dict.fromkeys(str(Path(p).expanduser().resolve()) for p in media_paths))
    asset_ids = {path: str(uuid4()) for path in normalized_paths}
    assets = tuple(
        MediaAsset(id=asset_ids[path], uri=path, kind=_asset_kind(path))
        for path in normalized_paths
    )
    tracks: list[Track] = []
    clips_by_track: list[list[Clip]] = [[] for _ in _TRACKS]
    for item in clips:
        if not isinstance(item, dict):
            raise ValueError("Timeline clip state must be an object")
        source_path = str(Path(item["asset_path"]).expanduser().resolve())
        if source_path not in asset_ids:
            raise ValueError(f"Timeline clip references unimported media: {source_path}")
        track_index = item.get("track", 0)
        if isinstance(track_index, bool) or not isinstance(track_index, int) or not 0 <= track_index < len(_TRACKS):
            raise ValueError("Timeline clip has an invalid track index")
        start = Fraction(str(item.get("start", 0)))
        duration = Fraction(str(item.get("duration", 0)))
        start_frame = timebase.seconds_to_frame(start, rounding="nearest")
        duration_frames = timebase.seconds_to_frame(duration, rounding="nearest")
        if duration_frames <= 0:
            raise ValueError("Timeline clip duration must be at least one frame")
        clips_by_track[track_index].append(Clip(
            id=item.get("id") or str(uuid4()), asset_id=asset_ids[source_path],
            start_frame=start_frame, duration_frames=duration_frames,
        ))
    for index, (track_name, track_kind) in enumerate(_TRACKS):
        tracks.append(Track(
            id=str(uuid4()), name=track_name, kind=track_kind, order=index,
            clips=tuple(sorted(clips_by_track[index], key=lambda c: (c.start_frame, c.id))),
        ))
    return Project(
        id=project_id or str(uuid4()), name=name, profile=ProjectProfile(),
        timebase=timebase, media_assets=assets, tracks=tuple(tracks),
    )


def timeline_state_from_project(project: Project) -> tuple[list[str], list[dict]]:
    """Convert a domain Project into the legacy widget's display state."""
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
            })
    return media_paths, clips
