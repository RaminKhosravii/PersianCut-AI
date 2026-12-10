"""Pure timeline editing operations; all operations return new immutable objects."""
from dataclasses import replace
from uuid import uuid4
from .errors import EntityNotFoundError, LockedTrackError, ValidationError
from .media import AssetKind
from .project import Project
from .timeline import Clip, Track

def _locate(project: Project, clip_id: str) -> tuple[int, int, Clip]:
    for ti, track in enumerate(project.tracks):
        for ci, clip in enumerate(track.clips):
            if clip.id == clip_id: return ti, ci, clip
    raise EntityNotFoundError(f"Clip not found: {clip_id}")

def add_clip(project: Project, track_id: str, asset_id: str, start_frame: int, source_in_frame: int, duration_frames: int) -> Project:
    track_index = next((i for i, t in enumerate(project.tracks) if t.id == track_id), None)
    if track_index is None: raise EntityNotFoundError(f"Track not found: {track_id}")
    if not any(a.id == asset_id for a in project.media_assets): raise EntityNotFoundError(f"Asset not found: {asset_id}")
    track = project.tracks[track_index]
    asset = next(a for a in project.media_assets if a.id == asset_id)
    if (asset.kind is AssetKind.AUDIO) != (track.kind.value == "audio"):
        raise ValidationError("Audio media must use audio tracks; video/image media must use non-audio tracks")
    if track.locked: raise LockedTrackError(f"Track is locked: {track_id}")
    clip = Clip(str(uuid4()), asset_id, start_frame, duration_frames, source_in_frame)
    updated_track = replace(track, clips=tuple(sorted((*track.clips, clip), key=lambda c: (c.start_frame, c.id))))
    tracks = list(project.tracks); tracks[track_index] = updated_track
    return replace(project, tracks=tuple(tracks))

def move_clip(project: Project, clip_id: str, target_track_id: str, new_start_frame: int) -> Project:
    source_index, clip_index, clip = _locate(project, clip_id)
    target_index = next((i for i, t in enumerate(project.tracks) if t.id == target_track_id), None)
    if target_index is None: raise EntityNotFoundError(f"Track not found: {target_track_id}")
    source, target = project.tracks[source_index], project.tracks[target_index]
    asset = next(a for a in project.media_assets if a.id == clip.asset_id)
    if (asset.kind is AssetKind.AUDIO) != (target.kind.value == "audio"):
        raise ValidationError("Cannot move media to an incompatible track kind")
    if source.locked or target.locked: raise LockedTrackError("Source or destination track is locked")
    if isinstance(new_start_frame, bool) or not isinstance(new_start_frame, int) or new_start_frame < 0:
        raise ValidationError("new_start_frame must be a non-negative integer")
    moved = replace(clip, start_frame=new_start_frame)
    tracks = list(project.tracks)
    if source_index == target_index:
        clips = list(source.clips); clips[clip_index] = moved
        tracks[source_index] = replace(source, clips=tuple(sorted(clips, key=lambda c: (c.start_frame, c.id))))
    else:
        source_clips = tuple(c for c in source.clips if c.id != clip_id)
        target_clips = tuple(sorted((*target.clips, moved), key=lambda c: (c.start_frame, c.id)))
        tracks[source_index] = replace(source, clips=source_clips)
        tracks[target_index] = replace(target, clips=target_clips)
    return replace(project, tracks=tuple(tracks))

def trim_clip_end(project: Project, clip_id: str, new_duration_frames: int) -> Project:
    ti, ci, clip = _locate(project, clip_id)
    track = project.tracks[ti]
    if track.locked: raise LockedTrackError(f"Track is locked: {track.id}")
    updated = replace(clip, duration_frames=new_duration_frames)
    asset = next(a for a in project.media_assets if a.id == clip.asset_id)
    if asset.duration_frames is not None and updated.source_end_frame > asset.duration_frames:
        raise ValidationError("Trim exceeds source media duration")
    clips = list(track.clips); clips[ci] = updated
    tracks = list(project.tracks); tracks[ti] = replace(track, clips=tuple(clips))
    return replace(project, tracks=tuple(tracks))

def split_clip(project: Project, clip_id: str, split_at_timeline_frame: int) -> Project:
    ti, ci, clip = _locate(project, clip_id)
    track = project.tracks[ti]
    if track.locked: raise LockedTrackError(f"Track is locked: {track.id}")
    if isinstance(split_at_timeline_frame, bool) or not isinstance(split_at_timeline_frame, int) or not clip.start_frame < split_at_timeline_frame < clip.end_frame:
        raise ValidationError("Split point must be strictly inside the clip")
    left_duration = split_at_timeline_frame - clip.start_frame
    right_duration = clip.duration_frames - left_duration
    left = replace(clip, duration_frames=left_duration)
    right = replace(clip, id=str(uuid4()), start_frame=split_at_timeline_frame, source_in_frame=clip.source_in_frame + left_duration, duration_frames=right_duration)
    clips = list(track.clips); clips[ci:ci+1] = [left, right]
    tracks = list(project.tracks); tracks[ti] = replace(track, clips=tuple(clips))
    return replace(project, tracks=tuple(tracks))
