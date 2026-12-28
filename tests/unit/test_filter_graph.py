import unittest
from uuid import uuid4

from app.application.render_plan import RenderClip, RenderInput, RenderLayer, RenderPlan
from app.domain.errors import UnsupportedOperationError, ValidationError
from app.domain.media import AssetKind
from app.domain.project import ProjectProfile
from app.domain.timeline import TrackKind
from app.engine.ffmpeg.filter_graph import FFmpegFilterGraphBuilder


def make_plan(inputs, video=(), audio=(), duration=120, profile=None):
    return RenderPlan(
        plan_version=1,
        project_id=str(uuid4()),
        profile=profile or ProjectProfile(width=1280, height=720),
        inputs=tuple(inputs),
        video_layers=tuple(video),
        audio_layers=tuple(audio),
        subtitle_layers=(),
        duration_frames=duration,
    )


def make_input(kind, *, fps_num=None, fps_den=None):
    return RenderInput(
        asset_id=str(uuid4()), uri="source", kind=kind, duration_frames=1000,
        frame_rate_num=fps_num, frame_rate_den=fps_den, width=None, height=None,
        video_codec=None, audio_codec=None, size_bytes=None,
    )


def make_layer(kind, asset_id, clips, *, order=0, muted=False, hidden=False):
    return RenderLayer(
        track_id=str(uuid4()), track_order=order, kind=kind,
        muted=muted, hidden=hidden, clips=tuple(clips),
    )


def make_clip(asset_id, *, start=0, duration=30, source_in=0):
    return RenderClip(
        clip_id=str(uuid4()), asset_id=asset_id, start_frame=start,
        duration_frames=duration, source_in_frame=source_in,
    )


class FilterGraphBuilderTests(unittest.TestCase):
    def setUp(self):
        self.builder = FFmpegFilterGraphBuilder()

    def test_empty_plan_has_no_outputs_or_filters(self):
        plan = make_plan([], duration=0)
        result = self.builder.build(plan)
        self.assertEqual(result.filter_complex, "")
        self.assertIsNone(result.video_output_label)
        self.assertIsNone(result.audio_output_label)
        self.assertEqual(result.duration_seconds, "0")

    def test_video_graph_uses_exact_trim_and_timeline_offsets(self):
        source = make_input(AssetKind.VIDEO, fps_num=25, fps_den=1)
        clip = make_clip(source.asset_id, start=30, duration=60, source_in=25)
        layer = make_layer(TrackKind.VIDEO, source.asset_id, [clip])
        result = self.builder.build(make_plan([source], video=[layer], duration=90))

        self.assertIn("[0:v:0]null[vsrc0_0]", result.filter_complex)
        self.assertIn("trim=start=0.833333333:duration=2", result.filter_complex)
        self.assertIn("setpts=PTS-STARTPTS+1/TB", result.filter_complex)
        self.assertIn("overlay=", result.filter_complex)
        self.assertEqual(result.video_output_label, "vout")
        self.assertIsNone(result.audio_output_label)

    def test_reused_video_input_is_split_for_each_clip(self):
        source = make_input(AssetKind.VIDEO)
        clips = [make_clip(source.asset_id), make_clip(source.asset_id, start=30)]
        layer = make_layer(TrackKind.VIDEO, source.asset_id, clips)
        result = self.builder.build(make_plan([source], video=[layer], duration=60))
        self.assertIn("[0:v:0]split=2[vsrc0_0][vsrc0_1]", result.filter_complex)
        self.assertEqual(result.filter_complex.count("overlay="), 2)

    def test_hidden_video_layer_is_not_composited(self):
        visible = make_input(AssetKind.VIDEO)
        hidden = make_input(AssetKind.VIDEO)
        visible_layer = make_layer(
            TrackKind.VIDEO, visible.asset_id, [make_clip(visible.asset_id)], order=0
        )
        hidden_layer = make_layer(
            TrackKind.OVERLAY, hidden.asset_id, [make_clip(hidden.asset_id)],
            order=1, hidden=True,
        )
        result = self.builder.build(
            make_plan([visible, hidden], video=[visible_layer, hidden_layer], duration=30)
        )
        self.assertIn("[0:v:0]null[vsrc0_0]", result.filter_complex)
        self.assertNotIn("[1:v:0]", result.filter_complex)
        self.assertEqual(result.filter_complex.count("overlay="), 1)

    def test_audio_graph_aligns_clips_and_mixes_them(self):
        first = make_input(AssetKind.AUDIO)
        second = make_input(AssetKind.AUDIO)
        first_layer = make_layer(
            TrackKind.AUDIO, first.asset_id, [make_clip(first.asset_id)]
        )
        second_layer = make_layer(
            TrackKind.AUDIO, second.asset_id,
            [make_clip(second.asset_id, start=30)], order=1,
        )
        result = self.builder.build(
            make_plan([first, second], audio=[first_layer, second_layer], duration=60)
        )
        self.assertIn("adelay=delays=48000S:all=1", result.filter_complex)
        self.assertIn("amix=inputs=2", result.filter_complex)
        self.assertEqual(result.audio_output_label, "aout")
        self.assertIsNone(result.video_output_label)

    def test_embedded_video_audio_stream_can_be_rendered_without_duplicate_input(self):
        source = RenderInput(
            asset_id=str(uuid4()), uri="gameplay.mp4", kind=AssetKind.VIDEO,
            duration_frames=300, frame_rate_num=30, frame_rate_den=1,
            width=320, height=240, video_codec="h264", audio_codec="aac",
            size_bytes=1024,
        )
        video_layer = make_layer(
            TrackKind.VIDEO, source.asset_id, [make_clip(source.asset_id)]
        )
        audio_layer = make_layer(
            TrackKind.AUDIO, source.asset_id, [make_clip(source.asset_id)]
        )
        result = self.builder.build(
            make_plan([source], video=[video_layer], audio=[audio_layer], duration=30)
        )
        self.assertIn("[0:v:0]", result.filter_complex)
        self.assertIn("[0:a:0]", result.filter_complex)
        self.assertEqual(result.video_output_label, "vout")
        self.assertEqual(result.audio_output_label, "aout")

    def test_muted_audio_layer_is_excluded_when_video_remains(self):
        video = make_input(AssetKind.VIDEO)
        audio = make_input(AssetKind.AUDIO)
        video_layer = make_layer(
            TrackKind.VIDEO, video.asset_id, [make_clip(video.asset_id)]
        )
        muted_audio_layer = make_layer(
            TrackKind.AUDIO, audio.asset_id, [make_clip(audio.asset_id)], muted=True
        )
        result = self.builder.build(
            make_plan([video, audio], video=[video_layer], audio=[muted_audio_layer], duration=30)
        )
        self.assertEqual(result.video_output_label, "vout")
        self.assertIsNone(result.audio_output_label)
        self.assertNotIn("[1:a:0]", result.filter_complex)

    def test_rejects_plan_with_no_renderable_streams(self):
        source = make_input(AssetKind.AUDIO)
        layer = make_layer(
            TrackKind.AUDIO, source.asset_id, [make_clip(source.asset_id)], muted=True
        )
        with self.assertRaises(UnsupportedOperationError):
            self.builder.build(make_plan([source], audio=[layer], duration=30))

    def test_image_input_is_compiled_as_a_video_source(self):
        source = RenderInput(
            asset_id=str(uuid4()), uri="still.png", kind=AssetKind.IMAGE,
            duration_frames=None, frame_rate_num=None, frame_rate_den=None,
            width=640, height=480, video_codec="png", audio_codec=None, size_bytes=2048,
        )
        clip = make_clip(source.asset_id, start=15, duration=45)
        layer = make_layer(TrackKind.VIDEO, source.asset_id, [clip])
        result = self.builder.build(make_plan([source], video=[layer], duration=60))
        self.assertIn("[0:v:0]null[vsrc0_0]", result.filter_complex)
        self.assertIn("trim=start=0:duration=1.5", result.filter_complex)
        self.assertEqual(result.video_output_label, "vout")
        self.assertIsNone(result.audio_output_label)

    def test_invalid_pixel_format_is_rejected(self):
        source = make_input(AssetKind.VIDEO)
        layer = make_layer(TrackKind.VIDEO, source.asset_id, [make_clip(source.asset_id)])
        profile = ProjectProfile(pixel_format="yuv420p;movie=evil")
        with self.assertRaises(ValidationError):
            self.builder.build(make_plan([source], video=[layer], duration=30, profile=profile))


if __name__ == "__main__":
    unittest.main()
