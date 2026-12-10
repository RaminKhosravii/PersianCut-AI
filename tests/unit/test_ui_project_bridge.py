import tempfile
import unittest
from pathlib import Path

from app.application.ui_project_bridge import project_from_timeline_state, timeline_state_from_project
from app.domain.media import AssetKind


class UIProjectBridgeTests(unittest.TestCase):
    def test_video_and_audio_are_assigned_to_compatible_tracks(self):
        with tempfile.TemporaryDirectory() as directory:
            video = str(Path(directory) / "gameplay.mp4")
            audio = str(Path(directory) / "voice.wav")
            project = project_from_timeline_state(
                name="Bridge", media_paths=[video, audio],
                clips=[
                    {"asset_path": video, "track": 0, "start": 1, "duration": 5},
                    {"asset_path": audio, "track": 2, "start": 0, "duration": 3},
                ],
            )
            self.assertEqual(project.media_assets[0].kind, AssetKind.VIDEO)
            self.assertEqual(project.media_assets[1].kind, AssetKind.AUDIO)
            self.assertEqual(len(project.tracks[0].clips), 1)
            self.assertEqual(len(project.tracks[2].clips), 1)

    def test_round_trip_preserves_clip_positions(self):
        with tempfile.TemporaryDirectory() as directory:
            video = str(Path(directory) / "gameplay.mp4")
            original = project_from_timeline_state(
                name="Bridge", media_paths=[video],
                clips=[{"asset_path": video, "track": 0, "start": 2.5, "duration": 4}],
            )
            paths, clips = timeline_state_from_project(original)
            restored = project_from_timeline_state(
                name="Bridge", media_paths=paths, clips=clips, project_id=original.id,
            )
            self.assertEqual(restored.tracks[0].clips[0].start_frame, 75)
            self.assertEqual(restored.tracks[0].clips[0].duration_frames, 120)

    def test_rejects_unimported_clip_media(self):
        with tempfile.TemporaryDirectory() as directory:
            video = str(Path(directory) / "gameplay.mp4")
            with self.assertRaises(ValueError):
                project_from_timeline_state(
                    name="Bridge", media_paths=[],
                    clips=[{"asset_path": video, "track": 0, "start": 0, "duration": 1}],
                )


if __name__ == "__main__":
    unittest.main()
