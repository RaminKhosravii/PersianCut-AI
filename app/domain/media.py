"""Media asset entities."""
from dataclasses import dataclass
from enum import Enum
from uuid import UUID
from .errors import ValidationError

class AssetKind(str, Enum):
    VIDEO = "video"
    AUDIO = "audio"
    IMAGE = "image"

class AssetAvailability(str, Enum):
    ONLINE = "online"
    MISSING = "missing"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"

def validate_uuid(value: str, field: str) -> None:
    if not isinstance(value, str): raise ValidationError(f"{field} must be a UUID string")
    try: UUID(value)
    except (ValueError, TypeError, AttributeError) as exc: raise ValidationError(f"{field} must be a valid UUID") from exc

@dataclass(frozen=True, slots=True)
class MediaAsset:
    id: str
    uri: str
    kind: AssetKind
    availability: AssetAvailability = AssetAvailability.UNKNOWN
    duration_frames: int | None = None
    frame_rate_num: int | None = None
    frame_rate_den: int | None = None
    width: int | None = None
    height: int | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    size_bytes: int | None = None

    def __post_init__(self) -> None:
        validate_uuid(self.id, "asset.id")
        if not isinstance(self.uri, str) or not self.uri.strip(): raise ValidationError("asset.uri cannot be empty")
        if not isinstance(self.kind, AssetKind): raise ValidationError("asset.kind must be AssetKind")
        if not isinstance(self.availability, AssetAvailability): raise ValidationError("asset.availability must be AssetAvailability")
        for name in ("duration_frames", "width", "height", "size_bytes"):
            value = getattr(self, name)
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < (1 if name == "duration_frames" else 0)):
                raise ValidationError(f"{name} must be a {'positive' if name == 'duration_frames' else 'non-negative'} integer or None")
        for name in ("frame_rate_num", "frame_rate_den"):
            value = getattr(self, name)
            if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value <= 0):
                raise ValidationError(f"{name} must be a positive integer or None")
        if (self.frame_rate_num is None) != (self.frame_rate_den is None):
            raise ValidationError("Both source frame-rate values must be provided together")
        if (self.width is None) != (self.height is None):
            raise ValidationError("Both media dimensions must be provided together")
        if self.kind is AssetKind.AUDIO and (self.width is not None or self.height is not None):
            raise ValidationError("Audio assets cannot declare video dimensions")
        for name in ("video_codec", "audio_codec"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValidationError(f"{name} must be a non-empty string or None")
