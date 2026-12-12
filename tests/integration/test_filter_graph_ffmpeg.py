"""Real FFmpeg integration test for generated multi-clip video/audio graphs.

Run with:
    python -m unittest tests.integration.test_filter_graph_ffmpeg -v

The test skips cleanly when FFmpeg or FFprobe is unavailable.
"""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from app.application.render_plan import RenderClip, RenderInput, RenderLayer, RenderPlan
from app.domain.media import AssetKind
from app.domain.project import ProjectProfile
from app.domain.timeline import TrackKind
from app.engine.ffmpeg.filter_graph import FFmpegFilterGraphBuilder


@unittest.skipUnless(
    shutil.which("ffmpeg") and shutil.which("ffprobe"),
    "FFmpeg and FFprobe are required for real-render integration tests",
)
class FFmpegFilterGraphIntegrationTests(unittest.TestCase):
    def test_renders_reused_video_and_audio_sources_to_valid_mkv(self):
        video_id, audio_id = str(uuid4()), str(uuid4())
        video = RenderInput(
            asset_id=video_id,
            uri="synthetic-video",
            kind=AssetKind.VIDEO,
            duration_frames=60,
            frame_rate_num=30,
            frame_rate_den=1,
            width=320,
            height=240,
            video_codec=None,
            audio_codec=None,
            size_bytes=None,
        )
        audio = RenderInput(
            asset_id=audio_id,
            uri="synthetic-audio",
            kind=AssetKind.AUDIO,
            duration_frames=60,
            frame_rate_num=None,
            frame_rate_den=None,
            width=None,
            height=None,
            video_codec=None,
            audio_codec=None,
            size_bytes=None,
        )
        video_clips = (
            RenderClip(str(uuid4()), video_id, 0, 30, 0),
            RenderClip(str(uuid4()), video_id, 30, 30, 0),
        )
        audio_clips = (
            RenderClip(str(uuid4()), audio_id, 0, 30, 0),
            RenderClip(str(uuid4()), audio_id, 30, 30, 0),
        )
        video_layer = RenderLayer(
            str(uuid4()), 0, TrackKind.VIDEO, False, False, video_clips
        )
        audio_layer = RenderLayer(
            str(uuid4()), 0, TrackKind.AUDIO, False, False, audio_clips
        )
        plan = RenderPlan(
            plan_version=1,
            project_id=str(uuid4()),
            profile=ProjectProfile(
                width=320,
                height=240,
                frame_rate_num=30,
                frame_rate_den=1,
                audio_sample_rate=48000,
                audio_channels=2,
            ),
            inputs=(video, audio),
            video_layers=(video_layer,),
            audio_layers=(audio_layer,),
            subtitle_layers=(),
            duration_frames=60,
        )
        graph = FFmpegFilterGraphBuilder().build(plan)
        self.assertIn("split=2", graph.filter_complex)
        self.assertIn("asplit=2", graph.filter_complex)

        with tempfile.TemporaryDirectory(prefix="persiancut-render-test-") as directory:
            output = Path(directory) / "filter-graph-integration.mkv"
            command = [
                shutil.which("ffmpeg"),
                "-hide_banner",
                "-loglevel", "error",
                "-y",
                "-f", "lavfi",
                "-i", "testsrc2=size=320x240:rate=30:duration=2",
                "-f", "lavfi",
                "-i", "sine=frequency=440:sample_rate=48000:duration=2",
                "-filter_complex", graph.filter_complex,
                "-map", f"[{graph.video_output_label}]",
                "-map", f"[{graph.audio_output_label}]",
                "-t", graph.duration_seconds,
                "-c:v", "mpeg4",
                "-q:v", "5",
                "-pix_fmt", "yuv420p",
                "-c:a", "pcm_s16le",
                str(output),
            ]
            rendered = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
                shell=False,
            )
            self.assertEqual(
                rendered.returncode,
                0,
                msg=f"FFmpeg render failed:\n{rendered.stderr[-6000:]}",
            )
            self.assertTrue(output.is_file())
            self.assertGreater(output.stat().st_size, 0)

            probed = subprocess.run(
                [
                    shutil.which("ffprobe"),
                    "-v", "error",
                    "-show_entries", "format=duration:stream=codec_type,width,height",
                    "-of", "json",
                    str(output),
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
                shell=False,
            )
            self.assertEqual(
                probed.returncode,
                0,
                msg=f"FFprobe validation failed:\n{probed.stderr[-6000:]}",
            )
            metadata = json.loads(probed.stdout)
            stream_types = {item.get("codec_type") for item in metadata.get("streams", [])}
            self.assertEqual(stream_types, {"video", "audio"})
            video_stream = next(
                item for item in metadata["streams"] if item.get("codec_type") == "video"
            )
            self.assertEqual((video_stream.get("width"), video_stream.get("height")), (320, 240))
            duration = float(metadata["format"]["duration"])
            self.assertGreaterEqual(duration, 1.9)
            self.assertLessEqual(duration, 2.1)


if __name__ == "__main__":
    unittest.main()
