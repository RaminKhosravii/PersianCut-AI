import unittest
from uuid import uuid4

from app.application.render_plan import RenderClip, RenderInput, RenderLayer, RenderPlan, build_render_plan
from app.domain.errors import UnsupportedOperationError, ValidationError
from app.domain.media import AssetAvailability, AssetKind, MediaAsset
from app.domain.project import Project, ProjectProfile
from app.domain.timebase import Timebase
from app.domain.timeline import Clip, Track, TrackKind


class RenderPlanTests(unittest.TestCase):
    def make_project(self, *, assets=None, tracks=None, profile=None, timebase=None):
        return Project(
            id=str(uuid4()),
            name="Render plan test",
            profile=profile or ProjectProfile(),
            timebase=timebase or Timebase(),
            media_assets=tuple(assets or ()),
            tracks=tuple(tracks or ()),
        )

    def test_builds_sorted_layers_and_deduplicated_inputs(self):
        video_id, audio_id = str(uuid4()), str(uuid4())
        video = MediaAsset(video_id, "video.mp4", AssetKind.VIDEO, AssetAvailability.ONLINE, 500)
        audio = MediaAsset(audio_id, "audio.wav", AssetKind.AUDIO, AssetAvailability.ONLINE, 500)
        video_track = Track(
            str(uuid4()), "V1", TrackKind.VIDEO, 1,
            (
                Clip(str(uuid4()), video_id, 30, 60, 10),
                Clip(str(uuid4()), video_id, 0, 30, 0),
            ),
        )
        audio_track = Track(
            str(uuid4()), "A1", TrackKind.AUDIO, 0,
            (Clip(str(uuid4()), audio_id, 15, 90, 5),),
            muted=True,
        )
        project = self.make_project(assets=(video, audio), tracks=(video_track, audio_track))

        plan = build_render_plan(project)

        self.assertEqual([item.asset_id for item in plan.inputs], sorted((video_id, audio_id)))
        self.assertEqual(len(plan.inputs), 2)
        self.assertEqual(plan.audio_layers[0].track_id, audio_track.id)
        self.assertTrue(plan.audio_layers[0].muted)
        self.assertEqual([clip.start_frame for clip in plan.video_layers[0].clips], [0, 30])
        self.assertEqual(plan.duration_frames, 105)
        self.assertEqual(plan.project_id, project.id)

    def test_disabled_clips_do_not_add_inputs_or_extend_duration(self):
        active_id, disabled_id = str(uuid4()), str(uuid4())
        active = MediaAsset(active_id, "active.mp4", AssetKind.VIDEO)
        disabled = MediaAsset(disabled_id, "disabled.mp4", AssetKind.VIDEO)
        track = Track(
            str(uuid4()), "V1", TrackKind.VIDEO, 0,
            (
                Clip(str(uuid4()), active_id, 0, 30, 0),
                Clip(str(uuid4()), disabled_id, 300, 120, 0, enabled=False),
            ),
        )
        plan = build_render_plan(self.make_project(assets=(active, disabled), tracks=(track,)))
        self.assertEqual(plan.duration_frames, 30)
        self.assertEqual([item.asset_id for item in plan.inputs], [active_id])
        self.assertEqual(len(plan.video_layers[0].clips), 1)

    def test_video_source_audio_is_added_as_deterministic_audio_layer(self):
        asset = MediaAsset(
            str(uuid4()), "gameplay.mp4", AssetKind.VIDEO,
            AssetAvailability.ONLINE, duration_frames=300, audio_codec="aac",
        )
        track = Track(
            str(uuid4()), "V1", TrackKind.VIDEO, 0,
            (Clip(str(uuid4()), asset.id, 0, 120, 0),),
        )
        plan = build_render_plan(self.make_project(assets=(asset,), tracks=(track,)))
        self.assertEqual(len(plan.video_layers), 1)
        self.assertEqual(len(plan.audio_layers), 1)
        self.assertEqual(plan.audio_layers[0].kind, TrackKind.AUDIO)
        self.assertEqual(
            [(clip.asset_id, clip.start_frame, clip.duration_frames, clip.source_in_frame)
             for clip in plan.audio_layers[0].clips],
            [(clip.asset_id, clip.start_frame, clip.duration_frames, clip.source_in_frame)
             for clip in plan.video_layers[0].clips],
        )
        self.assertNotEqual(
            plan.audio_layers[0].clips[0].clip_id,
            plan.video_layers[0].clips[0].clip_id,
        )
        self.assertNotEqual(plan.audio_layers[0].track_id, track.id)

    def test_muted_video_track_mutes_its_derived_audio_layer(self):
        asset = MediaAsset(
            str(uuid4()), "muted.mp4", AssetKind.VIDEO,
            AssetAvailability.ONLINE, duration_frames=300, audio_codec="aac",
        )
        track = Track(
            str(uuid4()), "V1", TrackKind.VIDEO, 0,
            (Clip(str(uuid4()), asset.id, 0, 120, 0),),
            muted=True,
        )
        plan = build_render_plan(self.make_project(assets=(asset,), tracks=(track,)))
        self.assertTrue(plan.audio_layers[0].muted)

    def test_hidden_video_layer_is_preserved_for_renderer(self):
        asset = MediaAsset(str(uuid4()), "hidden.mp4", AssetKind.VIDEO, AssetAvailability.ONLINE)
        track = Track(
            str(uuid4()), "V1", TrackKind.VIDEO, 0,
            (Clip(str(uuid4()), asset.id, 0, 24, 0),),
            hidden=True,
        )
        plan = build_render_plan(self.make_project(assets=(asset,), tracks=(track,)))
        self.assertTrue(plan.video_layers[0].hidden)

    def test_unknown_asset_availability_is_reported(self):
        asset = MediaAsset(str(uuid4()), "unprobed.mp4", AssetKind.VIDEO)
        track = Track(str(uuid4()), "V1", TrackKind.VIDEO, 0, (Clip(str(uuid4()), asset.id, 0, 12, 0),))
        plan = build_render_plan(self.make_project(assets=(asset,), tracks=(track,)))
        self.assertEqual(len(plan.warnings), 1)
        self.assertIn("availability", plan.warnings[0])

    def test_missing_or_unsupported_asset_fails_closed(self):
        for availability in (AssetAvailability.MISSING, AssetAvailability.UNSUPPORTED):
            with self.subTest(availability=availability):
                asset = MediaAsset(str(uuid4()), "bad.mp4", AssetKind.VIDEO, availability)
                track = Track(str(uuid4()), "V1", TrackKind.VIDEO, 0, (Clip(str(uuid4()), asset.id, 0, 12, 0),))
                with self.assertRaises(ValidationError):
                    build_render_plan(self.make_project(assets=(asset,), tracks=(track,)))

    def test_subtitle_track_with_clips_is_explicitly_unsupported(self):
        asset = MediaAsset(str(uuid4()), "subtitle-source.mp4", AssetKind.VIDEO)
        track = Track(str(uuid4()), "S1", TrackKind.SUBTITLE, 0, (Clip(str(uuid4()), asset.id, 0, 12, 0),))
        with self.assertRaises(UnsupportedOperationError):
            build_render_plan(self.make_project(assets=(asset,), tracks=(track,)))

    def test_empty_project_produces_zero_duration_plan(self):
        plan = build_render_plan(self.make_project())
        self.assertEqual(plan.duration_frames, 0)
        self.assertEqual(plan.inputs, ())
        self.assertEqual(plan.video_layers, ())
        self.assertEqual(plan.audio_layers, ())



    def test_zero_dimensions_remain_compatible_with_domain_metadata(self):
        asset = MediaAsset(str(uuid4()), "metadata.mp4", AssetKind.VIDEO, width=0, height=0)
        track = Track(str(uuid4()), "V1", TrackKind.VIDEO, 0, (Clip(str(uuid4()), asset.id, 0, 12, 0),))
        plan = build_render_plan(self.make_project(assets=(asset,), tracks=(track,)))
        self.assertEqual((plan.inputs[0].width, plan.inputs[0].height), (0, 0))

    def test_render_plan_rejects_source_range_past_input_duration(self):
        asset_id, clip_id, track_id = str(uuid4()), str(uuid4()), str(uuid4())
        source = RenderInput(asset_id, "source.mp4", AssetKind.VIDEO, 10, None, None, None, None, None, None, None)
        clip = RenderClip(clip_id, asset_id, 0, 10, 1)
        layer = RenderLayer(track_id, 0, TrackKind.VIDEO, False, False, (clip,))
        with self.assertRaises(ValidationError):
            RenderPlan(1, str(uuid4()), ProjectProfile(), (source,), (layer,), (), (), 10)

    def test_render_plan_rejects_audio_input_on_video_layer(self):
        asset_id, clip_id, track_id = str(uuid4()), str(uuid4()), str(uuid4())
        source = RenderInput(asset_id, "source.wav", AssetKind.AUDIO, None, None, None, None, None, None, None, None)
        clip = RenderClip(clip_id, asset_id, 0, 10, 0)
        layer = RenderLayer(track_id, 0, TrackKind.VIDEO, False, False, (clip,))
        with self.assertRaises(ValidationError):
            RenderPlan(1, str(uuid4()), ProjectProfile(), (source,), (layer,), (), (), 10)

    def test_render_clip_rejects_boolean_frame_values(self):
        clip_id, asset_id = str(uuid4()), str(uuid4())
        with self.assertRaises(ValidationError):
            RenderClip(clip_id, asset_id, 0, True, 0)
        with self.assertRaises(ValidationError):
            RenderClip(clip_id, asset_id, False, 10, 0)


if __name__ == "__main__":
    unittest.main()
