import json
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from uuid import uuid4

from app.domain.media import AssetKind, MediaAsset
from app.domain.project import Project, ProjectProfile
from app.domain.timebase import Timebase
from app.domain.timeline import Clip, Track, TrackKind
from app.infrastructure.project_store import (
    ProjectFileError, ProjectFileStore, ProjectSerializer,
)


class ProjectStoreTests(unittest.TestCase):
    def make_project(self):
        asset_id = str(uuid4())
        clip = Clip(str(uuid4()), asset_id, 12, 90, 5, playback_rate=Fraction(1, 1))
        asset = MediaAsset(asset_id, r"D:\\Media\\sample.mp4", AssetKind.VIDEO, duration_frames=200)
        track = Track(str(uuid4()), "V1", TrackKind.VIDEO, 0, (clip,), muted=False)
        return Project(str(uuid4()), "پروژه آزمایشی", ProjectProfile(), Timebase(), (asset,), (track,))

    def test_round_trip_preserves_domain_data(self):
        project = self.make_project()
        restored = ProjectSerializer.from_dict(ProjectSerializer.to_dict(project))
        self.assertEqual(restored, project)

    def test_round_trip_file_store(self):
        project = self.make_project()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.pcut"
            store = ProjectFileStore()
            self.assertEqual(store.save(project, path), path.resolve())
            self.assertEqual(store.load(path), project)

    def test_rejects_unknown_file_version(self):
        with self.assertRaises(ProjectFileError):
            ProjectSerializer.from_dict({"file_version": 999, "project": {}})

    def test_rejects_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.pcut"
            path.write_text("{broken", encoding="utf-8")
            with self.assertRaises(ProjectFileError):
                ProjectFileStore().load(path)

    def test_rejects_oversized_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.pcut"
            path.write_text(" " * 20, encoding="utf-8")
            with self.assertRaises(ProjectFileError):
                ProjectFileStore(max_file_bytes=10).load(path)

    def test_rejects_wrong_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ProjectFileError):
                ProjectFileStore().save(self.make_project(), Path(directory) / "project.exe")


if __name__ == "__main__":
    unittest.main()
