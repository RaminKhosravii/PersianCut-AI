"""Build an immutable, FFmpeg-independent render plan from a project snapshot.

This module deliberately contains no filesystem, Qt, or subprocess access.
The FFmpeg adapter is responsible for translating this stable plan into argv
and filter graphs.
"""
from dataclasses import dataclass
from uuid import UUID, uuid5
from app.domain.errors import UnsupportedOperationError, ValidationError
from app.domain.media import AssetAvailability, AssetKind, MediaAsset, validate_uuid
from app.domain.project import Project, ProjectProfile
from app.domain.timeline import Clip, Track, TrackKind


def _non_negative_int(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError(f"{name} must be a non-negative integer")


def _positive_or_none(value: int | None, name: str) -> None:
    if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value <= 0):
        raise ValidationError(f"{name} must be a positive integer or None")


def _non_negative_or_none(value: int | None, name: str) -> None:
    if value is not None:
        _non_negative_int(value, name)


@dataclass(frozen=True, slots=True)
class RenderInput:
    """A unique source referenced by one or more render clips."""

    asset_id: str
    uri: str
    kind: AssetKind
    duration_frames: int | None
    frame_rate_num: int | None
    frame_rate_den: int | None
    width: int | None
    height: int | None
    video_codec: str | None
    audio_codec: str | None
    size_bytes: int | None

    def __post_init__(self) -> None:
        validate_uuid(self.asset_id, "render_input.asset_id")
        if not isinstance(self.uri, str) or not self.uri.strip():
            raise ValidationError("render_input.uri cannot be empty")
        if not isinstance(self.kind, AssetKind):
            raise ValidationError("render_input.kind must be AssetKind")
        _positive_or_none(self.duration_frames, "duration_frames")
        _positive_or_none(self.frame_rate_num, "frame_rate_num")
        _positive_or_none(self.frame_rate_den, "frame_rate_den")
        if (self.frame_rate_num is None) != (self.frame_rate_den is None):
            raise ValidationError("Both source frame-rate values must be provided together")
        _non_negative_or_none(self.width, "width")
        _non_negative_or_none(self.height, "height")
        if (self.width is None) != (self.height is None):
            raise ValidationError("Both media dimensions must be provided together")
        if self.kind is AssetKind.AUDIO and self.width is not None:
            raise ValidationError("Audio render inputs cannot declare video dimensions")
        _non_negative_int(self.size_bytes, "size_bytes") if self.size_bytes is not None else None
        for name in ("video_codec", "audio_codec"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValidationError(f"{name} must be a non-empty string or None")


@dataclass(frozen=True, slots=True)
class RenderClip:
    """Frame-accurate placement of a source on a timeline layer."""

    clip_id: str
    asset_id: str
    start_frame: int
    duration_frames: int
    source_in_frame: int

    def __post_init__(self) -> None:
        validate_uuid(self.clip_id, "render_clip.clip_id")
        validate_uuid(self.asset_id, "render_clip.asset_id")
        _non_negative_int(self.start_frame, "start_frame")
        _non_negative_int(self.source_in_frame, "source_in_frame")
        if isinstance(self.duration_frames, bool) or not isinstance(self.duration_frames, int) or self.duration_frames <= 0:
            raise ValidationError("duration_frames must be a positive integer")

    @property
    def end_frame(self) -> int:
        return self.start_frame + self.duration_frames

    @property
    def source_end_frame(self) -> int:
        return self.source_in_frame + self.duration_frames


@dataclass(frozen=True, slots=True)
class RenderLayer:
    """Track-level render properties and its enabled clips."""

    track_id: str
    track_order: int
    kind: TrackKind
    muted: bool
    hidden: bool
    clips: tuple[RenderClip, ...]

    def __post_init__(self) -> None:
        validate_uuid(self.track_id, "render_layer.track_id")
        _non_negative_int(self.track_order, "track_order")
        if not isinstance(self.kind, TrackKind):
            raise ValidationError("render_layer.kind must be TrackKind")
        if not isinstance(self.muted, bool) or not isinstance(self.hidden, bool):
            raise ValidationError("render_layer muted/hidden flags must be bool")
        if not isinstance(self.clips, tuple) or any(not isinstance(item, RenderClip) for item in self.clips):
            raise ValidationError("render_layer.clips must be a tuple of RenderClip")


@dataclass(frozen=True, slots=True)
class RenderPlan:
    """Versioned, deterministic description of a project's renderable state."""

    plan_version: int
    project_id: str
    profile: ProjectProfile
    inputs: tuple[RenderInput, ...]
    video_layers: tuple[RenderLayer, ...]
    audio_layers: tuple[RenderLayer, ...]
    subtitle_layers: tuple[RenderLayer, ...]
    duration_frames: int
    warnings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.plan_version, bool) or not isinstance(self.plan_version, int) or self.plan_version < 1:
            raise ValidationError("plan_version must be a positive integer")
        validate_uuid(self.project_id, "render_plan.project_id")
        if not isinstance(self.profile, ProjectProfile):
            raise ValidationError("profile must be a ProjectProfile")
        for name in ("inputs", "video_layers", "audio_layers", "subtitle_layers", "warnings"):
            if not isinstance(getattr(self, name), tuple):
                raise ValidationError(f"{name} must be a tuple")
        if any(not isinstance(item, RenderInput) for item in self.inputs):
            raise ValidationError("inputs must contain RenderInput values")
        if any(not isinstance(item, str) for item in self.warnings):
            raise ValidationError("warnings must contain strings")
        _non_negative_int(self.duration_frames, "duration_frames")
        input_ids = [item.asset_id for item in self.inputs]
        if len(input_ids) != len(set(input_ids)):
            raise ValidationError("RenderPlan inputs must have unique asset IDs")
        inputs_by_id = {item.asset_id: item for item in self.inputs}
        known_inputs = set(input_ids)
        track_ids: set[str] = set()
        clip_ids: set[str] = set()
        max_end = 0
        for layer_group, expected_kind in (
            (self.video_layers, (TrackKind.VIDEO, TrackKind.OVERLAY)),
            (self.audio_layers, (TrackKind.AUDIO,)),
            (self.subtitle_layers, (TrackKind.SUBTITLE,)),
        ):
            for layer in layer_group:
                if not isinstance(layer, RenderLayer) or layer.kind not in expected_kind:
                    raise ValidationError("RenderPlan contains a layer in the wrong group")
                if layer.track_id in track_ids:
                    raise ValidationError("RenderPlan track IDs must be unique")
                track_ids.add(layer.track_id)
                for clip in layer.clips:
                    if clip.clip_id in clip_ids:
                        raise ValidationError("RenderPlan clip IDs must be unique")
                    clip_ids.add(clip.clip_id)
                    if clip.asset_id not in known_inputs:
                        raise ValidationError("RenderPlan clip references an unknown input")
                    source = inputs_by_id[clip.asset_id]
                    if layer.kind is TrackKind.AUDIO and not (
                        source.kind is AssetKind.AUDIO
                        or (source.kind is AssetKind.VIDEO and source.audio_codec is not None)
                    ):
                        raise ValidationError(
                            "Audio layers require an audio input or a video input with an audio stream"
                        )
                    if layer.kind in (TrackKind.VIDEO, TrackKind.OVERLAY) and source.kind is AssetKind.AUDIO:
                        raise ValidationError("Video/overlay layers cannot reference audio inputs")
                    if source.duration_frames is not None and clip.source_end_frame > source.duration_frames:
                        raise ValidationError("RenderPlan clip exceeds source duration")
                    max_end = max(max_end, clip.end_frame)
        if max_end != self.duration_frames:
            raise ValidationError("duration_frames must match the final enabled clip boundary")


def _render_input(asset: MediaAsset) -> RenderInput:
    return RenderInput(
        asset_id=asset.id,
        uri=asset.uri,
        kind=asset.kind,
        duration_frames=asset.duration_frames,
        frame_rate_num=asset.frame_rate_num,
        frame_rate_den=asset.frame_rate_den,
        width=asset.width,
        height=asset.height,
        video_codec=asset.video_codec,
        audio_codec=asset.audio_codec,
        size_bytes=asset.size_bytes,
    )


def _render_clip(clip: Clip) -> RenderClip:
    return RenderClip(
        clip_id=clip.id,
        asset_id=clip.asset_id,
        start_frame=clip.start_frame,
        duration_frames=clip.duration_frames,
        source_in_frame=clip.source_in_frame,
    )


def build_render_plan(project: Project) -> RenderPlan:
    """Create a deterministic render plan from a validated immutable Project.

    Disabled clips are omitted. Hidden and muted track state is preserved in
    the layer DTO so a renderer can apply it explicitly. Unknown asset
    availability is allowed but reported; missing/unsupported media fails
    closed instead of producing a knowingly incomplete export.
    """
    if not isinstance(project, Project):
        raise TypeError("project must be a Project")

    assets_by_id = {asset.id: asset for asset in project.media_assets}
    used_assets: dict[str, MediaAsset] = {}
    video_layers: list[RenderLayer] = []
    audio_layers: list[RenderLayer] = []
    warnings: list[str] = []
    duration_frames = 0

    for track in sorted(project.tracks, key=lambda item: (item.order, item.id)):
        enabled_clips = tuple(clip for clip in track.clips if clip.enabled)
        if not enabled_clips:
            continue
        if track.kind is TrackKind.SUBTITLE:
            raise UnsupportedOperationError(
                "Subtitle clips cannot be rendered until the subtitle asset model is implemented"
            )

        render_clips: list[RenderClip] = []
        for clip in sorted(enabled_clips, key=lambda item: (item.start_frame, item.id)):
            asset = assets_by_id[clip.asset_id]
            if asset.availability in (AssetAvailability.MISSING, AssetAvailability.UNSUPPORTED):
                raise ValidationError(
                    f"Asset is not renderable ({asset.availability.value}): {asset.id}"
                )
            if asset.availability is AssetAvailability.UNKNOWN:
                warning = f"Asset availability has not been verified: {asset.uri}"
                if warning not in warnings:
                    warnings.append(warning)
            used_assets[asset.id] = asset
            render_clips.append(_render_clip(clip))
            duration_frames = max(duration_frames, clip.end_frame)

        layer = RenderLayer(
            track_id=track.id,
            track_order=track.order,
            kind=track.kind,
            muted=track.muted,
            hidden=track.hidden,
            clips=tuple(render_clips),
        )
        if track.kind in (TrackKind.VIDEO, TrackKind.OVERLAY):
            video_layers.append(layer)
            # Preserve the source video's embedded audio automatically. The
            # derived layer is deterministic and follows the source video
            # track's visibility/mute state without duplicating the input.
            embedded_audio_clips = tuple(
                RenderClip(
                    clip_id=str(uuid5(UUID(clip.clip_id), "persiancut.embedded-audio")),
                    asset_id=clip.asset_id,
                    start_frame=clip.start_frame,
                    duration_frames=clip.duration_frames,
                    source_in_frame=clip.source_in_frame,
                )
                for clip in render_clips
                if used_assets[clip.asset_id].kind is AssetKind.VIDEO
                and used_assets[clip.asset_id].audio_codec is not None
            )
            if embedded_audio_clips:
                audio_layers.append(RenderLayer(
                    track_id=str(uuid5(UUID(track.id), "persiancut.embedded-audio")),
                    track_order=track.order,
                    kind=TrackKind.AUDIO,
                    muted=track.muted,
                    hidden=track.hidden,
                    clips=embedded_audio_clips,
                ))
        elif track.kind is TrackKind.AUDIO:
            audio_layers.append(layer)

    inputs = tuple(_render_input(used_assets[key]) for key in sorted(used_assets))
    return RenderPlan(
        plan_version=1,
        project_id=project.id,
        profile=project.profile,
        inputs=inputs,
        video_layers=tuple(video_layers),
        audio_layers=tuple(audio_layers),
        subtitle_layers=(),
        duration_frames=duration_frames,
        warnings=tuple(warnings),
    )
