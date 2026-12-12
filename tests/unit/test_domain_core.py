import unittest
from fractions import Fraction
from uuid import uuid4

from app.domain.errors import ValidationError, LockedTrackError
from app.domain.media import AssetKind, MediaAsset
from app.domain.project import Project, ProjectProfile
from app.domain.timebase import Timebase
from app.domain.timeline import Clip, Track, TrackKind
from app.domain.timeline_ops import add_clip, move_clip, split_clip, trim_clip_end

class TimebaseTests(unittest.TestCase):
    def test_ntsc_frame_time_is_exact(self):  # 30000 frames at 30000/1001 fps = 1001 seconds
        tb = Timebase(30000, 1001)
        self.assertEqual(tb.frame_to_seconds(30000), Fraction(1001, 1))
    def test_float_time_is_rejected(self):
        with self.assertRaises(ValidationError): Timebase().seconds_to_frame(0.1)

class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.asset_id = str(uuid4()); self.track_id = str(uuid4()); self.project_id = str(uuid4())
        asset = MediaAsset(self.asset_id, "sample.mp4", AssetKind.VIDEO, duration_frames=300)
        track = Track(self.track_id, "V1", TrackKind.VIDEO, 0)
        self.project = Project(self.project_id, "Test", ProjectProfile(), Timebase(), (asset,), (track,))

    def test_add_and_split_clip(self):
        project = add_clip(self.project, self.track_id, self.asset_id, 0, 0, 120)
        clip = project.tracks[0].clips[0]
        split = split_clip(project, clip.id, 40)
        self.assertEqual([c.duration_frames for c in split.tracks[0].clips], [40, 80])
        self.assertEqual(split.tracks[0].clips[1].source_in_frame, 40)

    def test_move_clip_keeps_project_immutable(self):
        project = add_clip(self.project, self.track_id, self.asset_id, 0, 0, 60)
        clip_id = project.tracks[0].clips[0].id
        moved = move_clip(project, clip_id, self.track_id, 90)
        self.assertEqual(project.tracks[0].clips[0].start_frame, 0)
        self.assertEqual(moved.tracks[0].clips[0].start_frame, 90)

    def test_trim_cannot_exceed_source(self):
        project = add_clip(self.project, self.track_id, self.asset_id, 0, 200, 60)
        clip_id = project.tracks[0].clips[0].id
        with self.assertRaises(ValidationError): trim_clip_end(project, clip_id, 120)

    def test_locked_track_rejects_edit(self):
        locked = Track(self.track_id, "V1", TrackKind.VIDEO, 0, locked=True)
        project = Project(self.project_id, "Test", ProjectProfile(), Timebase(), self.project.media_assets, (locked,))
        with self.assertRaises(LockedTrackError): add_clip(project, self.track_id, self.asset_id, 0, 0, 20)

    def test_audio_asset_cannot_be_added_to_video_track(self):
        audio = MediaAsset(str(uuid4()), "voice.wav", AssetKind.AUDIO)
        project = Project(self.project_id, "Test", ProjectProfile(), Timebase(), (audio,), self.project.tracks)
        with self.assertRaises(ValidationError):
            add_clip(project, self.track_id, audio.id, 0, 0, 20)

    def test_project_rejects_duplicate_clip_ids_across_tracks(self):
        asset = self.project.media_assets[0]
        clip_id = str(uuid4())
        first = Track(str(uuid4()), "V1", TrackKind.VIDEO, 0, (
            Clip(clip_id, asset.id, 0, 10),
        ))
        second = Track(str(uuid4()), "V2", TrackKind.VIDEO, 1, (
            Clip(clip_id, asset.id, 20, 10),
        ))
        with self.assertRaises(ValidationError):
            Project(self.project_id, "Duplicate clips", ProjectProfile(), Timebase(),
                    (asset,), (first, second))

    def test_project_rejects_timezone_naive_timestamps(self):
        with self.assertRaises(ValidationError):
            Project(self.project_id, "Test", created_at="2026-12-10T10:00:00")

    def test_media_asset_rejects_zero_duration(self):
        with self.assertRaises(ValidationError):
            MediaAsset(str(uuid4()), "empty.mp4", AssetKind.VIDEO, duration_frames=0)

if __name__ == "__main__": unittest.main()
