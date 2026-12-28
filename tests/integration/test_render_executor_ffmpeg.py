"""End-to-end RenderExecutor integration tests using real local FFmpeg binaries."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from app.application.render_executor import RenderExecutor
from app.application.render_plan import RenderClip, RenderInput, RenderLayer, RenderPlan
from app.domain.media import AssetKind
from app.domain.project import ProjectProfile
from app.domain.timeline import TrackKind
from app.engine.ffmpeg.discovery import discover_ffmpeg


@unittest.skipUnless(
    shutil.which("ffmpeg") and shutil.which("ffprobe"),
    "FFmpeg and FFprobe are required for end-to-end render tests",
)
class RenderExecutorIntegrationTests(unittest.TestCase):
    def test_renders_real_audio_video_sources_and_validates_published_file(self):
        binaries = discover_ffmpeg()
        with tempfile.TemporaryDirectory(prefix="persiancut-executor-e2e-") as directory:
            root = Path(directory)
            video_path = root / "source.mp4"
            audio_path = root / "source.wav"
            output_path = root / "final.mkv"

            video = subprocess.run(
                [
                    binaries.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=30:duration=2",
                    "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video_path),
                ],
                capture_output=True, text=True, timeout=60, check=False, shell=False,
            )
            self.assertEqual(video.returncode, 0, msg=video.stderr[-4000:])

            audio = subprocess.run(
                [
                    binaries.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
                    "-c:a", "pcm_s16le", str(audio_path),
                ],
                capture_output=True, text=True, timeout=60, check=False, shell=False,
            )
            self.assertEqual(audio.returncode, 0, msg=audio.stderr[-4000:])

            video_id, audio_id = str(uuid4()), str(uuid4())
            video_input = RenderInput(
                video_id, str(video_path), AssetKind.VIDEO, 60, 30, 1,
                320, 240, "h264", None, video_path.stat().st_size,
            )
            audio_input = RenderInput(
                audio_id, str(audio_path), AssetKind.AUDIO, 60, 30, 1,
                None, None, None, "pcm_s16le", audio_path.stat().st_size,
            )
            video_layer = RenderLayer(
                str(uuid4()), 0, TrackKind.VIDEO, False, False,
                (RenderClip(str(uuid4()), video_id, 0, 60, 0),),
            )
            audio_layer = RenderLayer(
                str(uuid4()), 0, TrackKind.AUDIO, False, False,
                (RenderClip(str(uuid4()), audio_id, 0, 60, 0),),
            )
            plan = RenderPlan(
                1, str(uuid4()),
                ProjectProfile(
                    width=320, height=240, frame_rate_num=30, frame_rate_den=1,
                    video_codec="libx264", video_preset="ultrafast", video_crf=28,
                ),
                (video_input, audio_input), (video_layer,), (audio_layer,), (), 60,
            )

            result = RenderExecutor(binaries=binaries).execute(plan, output_path)
            self.assertTrue(output_path.is_file())
            self.assertGreater(output_path.stat().st_size, 0)
            self.assertEqual(result.output_path, str(output_path.resolve()))
            self.assertEqual(result.size_bytes, output_path.stat().st_size)

            metadata = subprocess.run(
                [
                    binaries.ffprobe, "-v", "error", "-show_format", "-show_streams",
                    "-of", "json", str(output_path),
                ],
                capture_output=True, text=True, timeout=30, check=False, shell=False,
            )
            self.assertEqual(metadata.returncode, 0, msg=metadata.stderr[-4000:])
            payload = json.loads(metadata.stdout)
            streams = {item["codec_type"] for item in payload.get("streams", [])}
            self.assertEqual(streams, {"video", "audio"})
            video_stream = next(item for item in payload["streams"] if item["codec_type"] == "video")
            self.assertEqual((video_stream["width"], video_stream["height"]), (320, 240))
            self.assertAlmostEqual(float(payload["format"]["duration"]), 2.0, delta=0.15)

    def test_renders_still_image_for_its_timeline_duration(self):
        binaries = discover_ffmpeg()
        with tempfile.TemporaryDirectory(prefix="persiancut-still-e2e-") as directory:
            root = Path(directory)
            image_path = root / "still.png"
            output_path = root / "still-render.mkv"
            generated = subprocess.run(
                [
                    binaries.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=red:s=160x120",
                    "-frames:v", "1", str(image_path),
                ],
                capture_output=True, text=True, timeout=30, check=False, shell=False,
            )
            self.assertEqual(generated.returncode, 0, msg=generated.stderr[-4000:])
            self.assertTrue(image_path.is_file())

            asset_id = str(uuid4())
            image_input = RenderInput(
                asset_id, str(image_path), AssetKind.IMAGE, None, None, None,
                160, 120, "png", None, image_path.stat().st_size,
            )
            image_layer = RenderLayer(
                str(uuid4()), 0, TrackKind.VIDEO, False, False,
                (RenderClip(str(uuid4()), asset_id, 15, 45, 0),),
            )
            plan = RenderPlan(
                1, str(uuid4()),
                ProjectProfile(
                    width=320, height=240, frame_rate_num=30, frame_rate_den=1,
                    video_codec="libx264", video_preset="ultrafast", video_crf=28,
                ),
                (image_input,), (image_layer,), (), (), 60,
            )

            result = RenderExecutor(binaries=binaries).execute(plan, output_path)
            self.assertTrue(output_path.is_file())
            self.assertGreater(result.size_bytes, 0)
            self.assertAlmostEqual(float(result.duration_seconds), 2.0, delta=0.001)

            metadata = subprocess.run(
                [
                    binaries.ffprobe, "-v", "error", "-show_format", "-show_streams",
                    "-of", "json", str(output_path),
                ],
                capture_output=True, text=True, timeout=30, check=False, shell=False,
            )
            self.assertEqual(metadata.returncode, 0, msg=metadata.stderr[-4000:])
            payload = json.loads(metadata.stdout)
            video_stream = next(item for item in payload["streams"] if item["codec_type"] == "video")
            self.assertEqual((video_stream["width"], video_stream["height"]), (320, 240))
            self.assertAlmostEqual(float(payload["format"]["duration"]), 2.0, delta=0.15)


if __name__ == "__main__":
    unittest.main()
