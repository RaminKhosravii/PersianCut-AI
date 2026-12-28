"""Prepare a probed, immutable project snapshot for FFmpeg rendering."""
from dataclasses import replace
from fractions import Fraction

from app.application.render_plan import RenderPlan, build_render_plan
from app.domain.errors import ValidationError
from app.domain.media import AssetKind, AssetAvailability
from app.domain.project import Project
from app.engine.ffmpeg.probe import FFprobeAdapter, MediaInfo


def _round_fraction(value: Fraction) -> int:
    quotient, remainder = divmod(value.numerator, value.denominator)
    return quotient + (1 if 2 * remainder >= value.denominator else 0)


def prepare_render_plan(
    project: Project,
    *,
    probe: FFprobeAdapter | None = None,
) -> RenderPlan:
    """Probe enabled assets and build a render plan.

    Raster images are validated as video streams but deliberately have no
    source duration: the executor loops each still for its timeline clip.
    Video/audio assets retain strict duration and stream validation.
    """
    if not isinstance(project, Project):
        raise TypeError("project must be a Project")
    adapter = probe or FFprobeAdapter()
    referenced_ids = {
        clip.asset_id
        for track in project.tracks
        for clip in track.clips
        if clip.enabled
    }
    if not referenced_ids:
        raise ValidationError("The timeline contains no enabled clips to export")

    enriched = []
    for asset in project.media_assets:
        if asset.id not in referenced_ids:
            enriched.append(asset)
            continue

        info: MediaInfo = adapter.probe(asset.uri)
        stream_kinds = {stream.kind for stream in info.streams}
        video_stream = next((s for s in info.streams if s.kind == "video"), None)
        audio_stream = next((s for s in info.streams if s.kind == "audio"), None)

        if asset.kind is AssetKind.IMAGE:
            if video_stream is None:
                raise ValidationError(f"Image has no decodable video stream: {asset.uri}")
            if not video_stream.width or not video_stream.height:
                raise ValidationError(f"Image dimensions could not be determined: {asset.uri}")
            enriched.append(replace(
                asset,
                availability=AssetAvailability.ONLINE,
                duration_frames=None,
                frame_rate_num=None,
                frame_rate_den=None,
                width=video_stream.width,
                height=video_stream.height,
                video_codec=video_stream.codec,
                audio_codec=None,
                size_bytes=info.size_bytes,
            ))
            continue

        if info.duration_seconds is None or info.duration_seconds <= 0:
            raise ValidationError(f"FFprobe could not determine media duration: {asset.uri}")
        if asset.kind is AssetKind.VIDEO and "video" not in stream_kinds:
            raise ValidationError(f"Media has no video stream: {asset.uri}")
        if asset.kind is AssetKind.AUDIO and "audio" not in stream_kinds:
            raise ValidationError(f"Media has no audio stream: {asset.uri}")

        fps_num = project.profile.frame_rate_num
        fps_den = project.profile.frame_rate_den
        duration_frames = _round_fraction(
            info.duration_seconds * Fraction(fps_num, fps_den)
        )
        if duration_frames <= 0:
            raise ValidationError(f"Media duration is shorter than one project frame: {asset.uri}")

        enriched.append(replace(
            asset,
            availability=AssetAvailability.ONLINE,
            duration_frames=duration_frames,
            frame_rate_num=fps_num,
            frame_rate_den=fps_den,
            width=video_stream.width if video_stream else None,
            height=video_stream.height if video_stream else None,
            video_codec=video_stream.codec if video_stream else None,
            audio_codec=audio_stream.codec if audio_stream else None,
            size_bytes=info.size_bytes,
        ))

    probed_project = replace(project, media_assets=tuple(enriched))
    return build_render_plan(probed_project)
