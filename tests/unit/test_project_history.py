import unittest
from uuid import uuid4

from app.domain.media import AssetKind, MediaAsset
from app.domain.project import Project, ProjectProfile
from app.domain.timebase import Timebase
from app.domain.timeline import Track, TrackKind
from app.application.history import ProjectHistory
from app.domain.timeline_ops import add_clip


class ProjectHistoryTests(unittest.TestCase):
    def setUp(self):
        self.asset_id = str(uuid4())
        asset = MediaAsset(self.asset_id, "sample.mp4", AssetKind.VIDEO)
        track = Track(str(uuid4()), "V1", TrackKind.VIDEO, 0)
        self.project = Project(str(uuid4()), "History", ProjectProfile(), Timebase(), (asset,), (track,))

    def test_undo_redo_restore_snapshots(self):
        history = ProjectHistory(self.project)
        changed = add_clip(self.project, self.project.tracks[0].id, self.asset_id, 0, 0, 30)
        history.push(changed)
        self.assertEqual(len(history.current.tracks[0].clips), 1)
        self.assertEqual(history.undo(), self.project)
        self.assertEqual(history.redo(), changed)

    def test_new_change_discards_redo_branch(self):
        history = ProjectHistory(self.project)
        first = add_clip(self.project, self.project.tracks[0].id, self.asset_id, 0, 0, 30)
        history.push(first)
        history.undo()
        second = add_clip(self.project, self.project.tracks[0].id, self.asset_id, 60, 0, 30)
        history.push(second)
        self.assertFalse(history.state.can_redo)
        self.assertEqual(history.redo(), second)

    def test_history_is_bounded(self):
        history = ProjectHistory(self.project, limit=2)
        first = add_clip(self.project, self.project.tracks[0].id, self.asset_id, 0, 0, 10)
        second = add_clip(self.project, self.project.tracks[0].id, self.asset_id, 20, 0, 10)
        third = add_clip(self.project, self.project.tracks[0].id, self.asset_id, 40, 0, 10)
        history.push(first); history.push(second); history.push(third)
        self.assertEqual(history.state.undo_depth, 1)
        self.assertEqual(history.undo(), second)

    def test_rejects_other_project(self):
        history = ProjectHistory(self.project)
        other = Project(str(uuid4()), "Other")
        with self.assertRaises(ValueError):
            history.push(other)


if __name__ == "__main__":
    unittest.main()
