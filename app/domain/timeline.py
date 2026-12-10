"""Immutable clip and track entities."""
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from .errors import ValidationError
from .media import validate_uuid

class TrackKind(str, Enum):
    VIDEO = "video"
    AUDIO = "audio"
    SUBTITLE = "subtitle"
    OVERLAY = "overlay"

@dataclass(frozen=True, slots=True)
class Clip:
    id: str
    asset_id: str
    start_frame: int
    duration_frames: int
    source_in_frame: int = 0
    enabled: bool = True
    playback_rate: Fraction = Fraction(1, 1)

    def __post_init__(self) -> None:
        validate_uuid(self.id, "clip.id"); validate_uuid(self.asset_id, "clip.asset_id")
        for name in ("start_frame", "source_in_frame"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0: raise ValidationError(f"{name} must be non-negative")
        if isinstance(self.duration_frames, bool) or not isinstance(self.duration_frames, int) or self.duration_frames <= 0:
            raise ValidationError("duration_frames must be positive")
        if not isinstance(self.enabled, bool): raise ValidationError("enabled must be bool")
        if not isinstance(self.playback_rate, Fraction) or self.playback_rate != 1:
            raise ValidationError("MVP supports normal playback speed only")

    @property
    def end_frame(self) -> int:
        return self.start_frame + self.duration_frames

    @property
    def source_end_frame(self) -> int:
        return self.source_in_frame + self.duration_frames

@dataclass(frozen=True, slots=True)
class Track:
    id: str
    name: str
    kind: TrackKind
    order: int
    clips: tuple[Clip, ...] = field(default_factory=tuple)
    muted: bool = False
    hidden: bool = False
    locked: bool = False

    def __post_init__(self) -> None:
        validate_uuid(self.id, "track.id")
        if not isinstance(self.name, str) or not self.name.strip(): raise ValidationError("track.name cannot be empty")
        if not isinstance(self.kind, TrackKind): raise ValidationError("kind must be TrackKind")
        if isinstance(self.order, bool) or not isinstance(self.order, int) or self.order < 0: raise ValidationError("order must be non-negative")
        if not isinstance(self.clips, tuple) or any(not isinstance(c, Clip) for c in self.clips): raise ValidationError("clips must be a tuple of Clip")
        if len({c.id for c in self.clips}) != len(self.clips): raise ValidationError("Duplicate clip IDs in track")
        for flag in ("muted", "hidden", "locked"):
            if not isinstance(getattr(self, flag), bool): raise ValidationError(f"{flag} must be bool")
