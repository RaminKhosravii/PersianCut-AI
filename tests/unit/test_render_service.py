import unittest
from dataclasses import replace
from fractions import Fraction
from unittest.mock import Mock
from uuid import uuid4

from app.application.render_service import prepare_render_plan
from app.domain.errors import UnsupportedOperationError, ValidationError
from app.domain.media import AssetKind, MediaAsset
from app.domain.project import Project, ProjectProfile
from app.domain.timeline import Clip, Track, TrackKind
from app.engine.ffmpeg.probe import MediaInfo, MediaStream


class RenderServiceTests(unittest.TestCase):
    def make_project(self, kind=AssetKind.VIDEO, *, clip_duration=60):
        project_id, asset_id, track_id, clip_id = (str(uuid4()) for _ in range(4))
        asset = MediaAsset(asset_id, "/tmp/source.mp4", kind)
        track_kind = TrackKind.AUDIO if kind is AssetKind.AUDIO else TrackKind.VIDEO
        clip = Clip(clip_id, asset_id, 0, clip_duration)
        track = Track(track_id, "Track 1", track_kind, 0, (clip,))
        profile = ProjectProfile(width=320, height=240, frame_rate_num=30, frame_rate_den=1)
        return Project(project_id, "Test project", profile=profile, media_assets=(asset,), tracks=(track,))

    def test_probes_media_and_builds_render_plan_with_project_timebase_metadata(self):
        project = self.make_project()
        probe = Mock()
        probe.probe.return_value = MediaInfo(
            "/tmp/source.mp4", "mov,mp4", Fraction(4, 1), 2048,
            (
                MediaStream(0, "video", "h264", Fraction(4, 1), 1280, 720),
                MediaStream(1, "audio", "aac", Fraction(4, 1), sample_rate=48000, channels=2),
            ),
        )
        plan = prepare_render_plan(project, probe=probe)
        probe.probe.assert_called_once_with("/tmp/source.mp4")
        self.assertEqual(plan.duration_frames, 60)
        self.assertEqual(plan.inputs[0].duration_frames, 120)
        self.assertEqual(plan.inputs[0].frame_rate_num, 30)
        self.assertEqual(plan.inputs[0].width, 1280)
        self.assertEqual(plan.inputs[0].height, 720)
        self.assertEqual(plan.inputs[0].audio_codec, "aac")
        self.assertEqual(len(plan.audio_layers), 1)
        self.assertEqual(
            plan.audio_layers[0].clips[0].asset_id,
            plan.video_layers[0].clips[0].asset_id,
        )
        self.assertNotEqual(
            plan.audio_layers[0].clips[0].clip_id,
            plan.video_layers[0].clips[0].clip_id,
        )

    def test_clip_beyond_source_duration_is_rejected(self):
        project = self.make_project(clip_duration=180)
        probe = Mock()
        probe.probe.return_value = MediaInfo(
            "/tmp/source.mp4", "mp4", Fraction(2, 1), 100,
            (MediaStream(0, "video", "h264", Fraction(2, 1), 320, 240),),
        )
        with self.assertRaisesRegex(ValidationError, "exceeds source duration"):
            prepare_render_plan(project, probe=probe)

    def test_still_images_are_rejected_with_actionable_error(self):
        project = self.make_project(AssetKind.IMAGE)
        with self.assertRaises(UnsupportedOperationError):
            prepare_render_plan(project, probe=Mock())

    def test_video_without_video_stream_is_rejected(self):
        project = self.make_project()
        probe = Mock()
        probe.probe.return_value = MediaInfo(
            "/tmp/source.mp4", "mp4", Fraction(2, 1), 100,
            (MediaStream(0, "audio", "aac", Fraction(2, 1)),),
        )
        with self.assertRaisesRegex(ValidationError, "no video stream"):
            prepare_render_plan(project, probe=probe)

    def test_empty_timeline_is_rejected(self):
        project = self.make_project()
        project = replace(project, tracks=())
        with self.assertRaisesRegex(ValidationError, "no enabled clips"):
            prepare_render_plan(project, probe=Mock())


if __name__ == "__main__":
    unittest.main()
