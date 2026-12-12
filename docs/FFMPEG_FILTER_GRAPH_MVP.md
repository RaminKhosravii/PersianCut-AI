# FFmpeg Filter Graph MVP

The `FFmpegFilterGraphBuilder` converts a validated `RenderPlan` into a deterministic
`filter_complex` expression. It does not open files, select codecs, start processes,
or decide output destinations. Those responsibilities belong to the render orchestrator.

## Supported in this increment

- Multiple video clips on ordered video/overlay layers.
- Reuse of one source in multiple clips through explicit `split` / `asplit`.
- Source trimming uses the project Timebase (source-native/VFR timestamp mapping is still pending), timeline offsets, profile scaling, aspect-preserving padding,
  frame-rate normalization, and sequential alpha compositing.
- Multiple audio clips with sample-aligned timeline delay and mixing.
- Hidden video layers and muted/hidden audio layers are omitted.
- Stable labels and deterministic filter ordering.
- Fail-closed behavior when no visible video or audible audio output remains.

## Explicit limitations

- Still images need input-loop arguments and are rejected by this builder.
- Subtitle rendering, transitions, opacity controls, playback-rate changes,
  per-clip audio gain, and video-source audio extraction are not supported.
- Audio output currently supports mono and stereo channel layouts only.
- The graph is not yet connected to the UI Export action or the FFmpeg runner.

## Real-render integration test

Run `python -m unittest tests.integration.test_filter_graph_ffmpeg -v` on a machine
with FFmpeg and FFprobe on PATH. The test creates synthetic video/audio sources,
renders a two-clip timeline, and validates the resulting Matroska file with FFprobe.
It skips when either executable is unavailable.

An audio-only plan with no audible clips is rejected instead of returning an
empty render graph.

Timeline frame positions are converted through the project Timebase to nanosecond decimal timestamps; native VFR source timestamp mapping remains out of scope.\n\nThe caller must map the returned `video_output_label` and `audio_output_label`
when building the final FFmpeg argv, and must apply `duration_seconds` as an
output bound. It must also validate the produced file with FFprobe.
