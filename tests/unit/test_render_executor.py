import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

from app.application.render_plan import RenderClip, RenderInput, RenderLayer, RenderPlan
from app.application.render_executor import RenderExecutor
from app.domain.errors import UnsupportedOperationError, ValidationError
from app.domain.media import AssetKind
from app.domain.project import ProjectProfile
from app.domain.timeline import TrackKind
from app.engine.ffmpeg.filter_graph import FilterGraph
from app.engine.ffmpeg.probe import MediaInfo, MediaStream
from app.engine.ffmpeg.runner import RenderCancelled


def make_plan(directory, *, audio=False):
    video_path = Path(directory) / "source.mp4"
    video_path.write_bytes(b"source")
    video_id = str(uuid4())
    video = RenderInput(
        video_id, str(video_path), AssetKind.VIDEO, 120, 30, 1,
        320, 240, None, None, 6,
    )
    video_clip = RenderClip(str(uuid4()), video_id, 0, 60, 0)
    video_layer = RenderLayer(str(uuid4()), 0, TrackKind.VIDEO, False, False, (video_clip,))
    inputs = [video]
    audio_layers = ()
    if audio:
        audio_path = Path(directory) / "source.wav"
        audio_path.write_bytes(b"audio")
        audio_id = str(uuid4())
        inputs.append(RenderInput(
            audio_id, str(audio_path), AssetKind.AUDIO, 120, None, None,
            None, None, None, None, 5,
        ))
        audio_clip = RenderClip(str(uuid4()), audio_id, 0, 60, 0)
        audio_layers = (RenderLayer(str(uuid4()), 0, TrackKind.AUDIO, False, False, (audio_clip,)),)
    return RenderPlan(
        1, str(uuid4()),
        ProjectProfile(width=320, height=240, frame_rate_num=30, frame_rate_den=1),
        tuple(inputs), (video_layer,), audio_layers, (), 60,
    )


class RenderExecutorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.plan = make_plan(self.directory)
        self.runner = Mock()
        self.runner.run.side_effect = self._write_render
        self.probe = Mock()
        self.probe.probe.return_value = MediaInfo(
            "rendered.mkv", "matroska,webm", Fraction(2, 1), 128,
            (MediaStream(0, "video", "h264", Fraction(2, 1), 320, 240),),
        )
        self.graph = Mock()
        self.graph.build.return_value = FilterGraph(
            "[0:v:0]null[vout]", "vout", None, "2"
        )
        self.executor = RenderExecutor(
            runner=self.runner, probe=self.probe, graph_builder=self.graph
        )

    def _write_render(self, arguments, **kwargs):
        Path(arguments[-1]).write_bytes(b"rendered-output")
        return SimpleNamespace(command=("ffmpeg", *arguments), elapsed_seconds=0.1)

    def test_executes_graph_validates_and_publishes_output(self):
        output = self.directory / "final.mkv"
        result = self.executor.execute(self.plan, output)

        self.assertTrue(output.is_file())
        self.assertEqual(output.read_bytes(), b"rendered-output")
        self.assertEqual(result.output_path, str(output.resolve()))
        self.assertEqual(result.size_bytes, len(b"rendered-output"))
        args = self.runner.run.call_args.args[0]
        self.assertIn("-filter_complex", args)
        self.assertIn("-map", args)
        self.assertIn("[vout]", args)
        self.assertIn("-c:v", args)
        self.assertEqual(self.runner.run.call_args.kwargs["duration_seconds"], 2.0)
        self.probe.probe.assert_called_once()

    def test_existing_destination_is_never_overwritten(self):
        output = self.directory / "existing.mkv"
        output.write_bytes(b"keep-me")
        with self.assertRaises(FileExistsError):
            self.executor.execute(self.plan, output)
        self.assertEqual(output.read_bytes(), b"keep-me")
        self.runner.run.assert_not_called()

    def test_missing_input_fails_before_starting_ffmpeg(self):
        missing = self.directory / "missing.mp4"
        bad_input = RenderInput(
            str(uuid4()), str(missing), AssetKind.VIDEO, 60, 30, 1,
            320, 240, None, None, None,
        )
        bad_clip = RenderClip(str(uuid4()), bad_input.asset_id, 0, 60, 0)
        bad_layer = RenderLayer(str(uuid4()), 0, TrackKind.VIDEO, False, False, (bad_clip,))
        bad_plan = RenderPlan(
            1, str(uuid4()), self.plan.profile, (bad_input,), (bad_layer,), (), (), 60,
        )
        with self.assertRaises(FileNotFoundError):
            self.executor.execute(bad_plan, self.directory / "missing-source.mkv")
        self.runner.run.assert_not_called()

    def test_remote_input_scheme_is_rejected(self):
        source = self.plan.inputs[0]
        remote = RenderInput(
            source.asset_id, "https://example.invalid/video.mp4", source.kind,
            source.duration_frames, source.frame_rate_num, source.frame_rate_den,
            source.width, source.height, source.video_codec, source.audio_codec,
            source.size_bytes,
        )
        clip = self.plan.video_layers[0].clips[0]
        layer = RenderLayer(
            self.plan.video_layers[0].track_id, 0, TrackKind.VIDEO, False, False, (clip,)
        )
        remote_plan = RenderPlan(
            1, str(uuid4()), self.plan.profile, (remote,), (layer,), (), (), 60,
        )
        with self.assertRaises(UnsupportedOperationError):
            self.executor.execute(remote_plan, self.directory / "remote.mkv")
        self.runner.run.assert_not_called()

    def test_invalid_probe_result_prevents_publication_and_cleans_temp_file(self):
        self.probe.probe.return_value = MediaInfo(
            "bad.mkv", "matroska", Fraction(2, 1), 128, ()
        )
        output = self.directory / "invalid.mkv"
        with self.assertRaisesRegex(RuntimeError, "missing its video stream"):
            self.executor.execute(self.plan, output)
        self.assertFalse(output.exists())
        self.assertEqual(list(self.directory.glob(".invalid.*.mkv")), [])

    def test_audio_and_video_maps_are_both_requested(self):
        plan = make_plan(self.directory, audio=True)
        self.graph.build.return_value = FilterGraph(
            "[0:v:0]null[vout];[1:a:0]anull[aout]", "vout", "aout", "2"
        )
        self.probe.probe.return_value = MediaInfo(
            "rendered.mkv", "matroska", Fraction(2, 1), 128,
            (
                MediaStream(0, "video", "h264", Fraction(2, 1), 320, 240),
                MediaStream(1, "audio", "aac", Fraction(2, 1)),
            ),
        )
        output = self.directory / "audio-video.mkv"
        self.executor.execute(plan, output)
        args = self.runner.run.call_args.args[0]
        self.assertIn("[vout]", args)
        self.assertIn("[aout]", args)
        self.assertIn("-c:a", args)

    def test_duration_mismatch_prevents_publication(self):
        self.probe.probe.return_value = MediaInfo(
            "short.mkv", "matroska", Fraction(1, 1), 128,
            (MediaStream(0, "video", "h264", Fraction(1, 1), 320, 240),),
        )
        output = self.directory / "short.mkv"
        with self.assertRaisesRegex(RuntimeError, "duration is outside"):
            self.executor.execute(self.plan, output)
        self.assertFalse(output.exists())

    def test_wrong_dimensions_prevent_publication(self):
        self.probe.probe.return_value = MediaInfo(
            "wrong-size.mkv", "matroska", Fraction(2, 1), 128,
            (MediaStream(0, "video", "h264", Fraction(2, 1), 640, 480),),
        )
        output = self.directory / "wrong-size.mkv"
        with self.assertRaisesRegex(RuntimeError, "dimensions do not match"):
            self.executor.execute(self.plan, output)
        self.assertFalse(output.exists())

    def test_runner_failure_cleans_temporary_output(self):
        self.runner.run.side_effect = RuntimeError("synthetic ffmpeg failure")
        output = self.directory / "failed.mkv"
        with self.assertRaisesRegex(RuntimeError, "synthetic ffmpeg failure"):
            self.executor.execute(self.plan, output)
        self.assertFalse(output.exists())
        self.assertEqual(list(self.directory.glob(".failed.*.mkv")), [])

    def test_cancellation_is_propagated_and_temporary_output_is_cleaned(self):
        self.runner.run.side_effect = RenderCancelled("cancelled")
        output = self.directory / "cancelled.mkv"
        with self.assertRaises(RenderCancelled):
            self.executor.execute(self.plan, output)
        self.assertFalse(output.exists())
        self.assertEqual(list(self.directory.glob(".cancelled.*.mkv")), [])

    def test_empty_timeline_is_rejected(self):
        empty = RenderPlan(
            1, str(uuid4()), self.plan.profile, (), (), (), (), 0,
        )
        with self.assertRaisesRegex(ValidationError, "empty timeline"):
            self.executor.execute(empty, self.directory / "empty.mkv")
        self.runner.run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
