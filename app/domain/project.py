"""Project aggregate with cross-entity validation."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from .errors import ValidationError
from .media import MediaAsset
from .timebase import Timebase
from .timeline import Track, TrackKind

@dataclass(frozen=True, slots=True)
class ProjectProfile:
    width: int = 1920
    height: int = 1080
    frame_rate_num: int = 30
    frame_rate_den: int = 1
    video_codec: str = "libx264"
    video_preset: str = "veryfast"
    video_crf: int = 20
    audio_codec: str = "aac"
    audio_sample_rate: int = 48000
    audio_channels: int = 2
    pixel_format: str = "yuv420p"

    def __post_init__(self) -> None:
        for name in ("width", "height", "frame_rate_num", "frame_rate_den", "audio_sample_rate", "audio_channels"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0: raise ValidationError(f"{name} must be positive")
        if isinstance(self.video_crf, bool) or not isinstance(self.video_crf, int) or not 0 <= self.video_crf <= 51: raise ValidationError("video_crf must be 0..51")
        if not self.video_codec or not self.audio_codec or not self.video_preset or not self.pixel_format: raise ValidationError("Codec, preset, and pixel format cannot be empty")

@dataclass(frozen=True, slots=True)
class Project:
    id: str
    name: str
    profile: ProjectProfile = field(default_factory=ProjectProfile)
    timebase: Timebase = field(default_factory=Timebase)
    media_assets: tuple[MediaAsset, ...] = field(default_factory=tuple)
    tracks: tuple[Track, ...] = field(default_factory=tuple)
    schema_version: int = 1
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self) -> None:
        from .media import validate_uuid
        validate_uuid(self.id, "project.id")
        if not isinstance(self.name, str) or not self.name.strip(): raise ValidationError("project.name cannot be empty")
        if isinstance(self.schema_version, bool) or not isinstance(self.schema_version, int) or self.schema_version < 1: raise ValidationError("schema_version must be positive")
        if not isinstance(self.profile, ProjectProfile) or not isinstance(self.timebase, Timebase): raise ValidationError("Invalid project profile or timebase")
        if (self.profile.frame_rate_num, self.profile.frame_rate_den) != (self.timebase.frame_rate_num, self.timebase.frame_rate_den):
            raise ValidationError("Project profile frame rate must match project timebase")
        if not isinstance(self.media_assets, tuple) or any(not isinstance(a, MediaAsset) for a in self.media_assets): raise ValidationError("media_assets must be a tuple of MediaAsset")
        if not isinstance(self.tracks, tuple) or any(not isinstance(t, Track) for t in self.tracks): raise ValidationError("tracks must be a tuple of Track")
        asset_ids = [a.id for a in self.media_assets]
        track_ids = [t.id for t in self.tracks]
        if len(asset_ids) != len(set(asset_ids)): raise ValidationError("Duplicate media asset IDs")
        if len(track_ids) != len(set(track_ids)): raise ValidationError("Duplicate track IDs")
        if len({t.order for t in self.tracks}) != len(self.tracks): raise ValidationError("Track order values must be unique")
        known_assets = set(asset_ids)
        all_clip_ids: set[str] = set()
        for track in self.tracks:
            for clip in track.clips:
                if clip.id in all_clip_ids: raise ValidationError("Clip IDs must be unique across the project")
                all_clip_ids.add(clip.id)
                if clip.asset_id not in known_assets: raise ValidationError(f"Clip references unknown asset: {clip.asset_id}")
                asset = next(a for a in self.media_assets if a.id == clip.asset_id)
                if asset.duration_frames is not None and clip.source_end_frame > asset.duration_frames:
                    raise ValidationError(f"Clip exceeds source duration: {clip.id}")
                if track.kind is TrackKind.AUDIO and asset.kind is AssetKind.VIDEO:
                    pass
