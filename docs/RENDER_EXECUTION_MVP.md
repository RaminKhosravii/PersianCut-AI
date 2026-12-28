# Render Executor MVP

The application-level `RenderExecutor` connects the immutable `RenderPlan`
to the FFmpeg filter-graph builder, process runner, and FFprobe validation.

## Current behavior

- Resolves local filesystem paths and local `file://` URIs.
- Rejects remote URI schemes instead of silently treating them as local paths.
- Opens plan inputs in deterministic order and maps only the graph's declared
  video/audio output labels.
- Loops still-image inputs at the project frame rate, allowing image clips to
  occupy their full timeline duration without relying on image metadata duration.
- Preserves embedded audio from video clips as a deterministic derived audio
  layer, without opening the same source file a second time. Muting/hiding the
  source video track also mutes/hides its derived audio.
- Applies the project profile's codec, preset, CRF, pixel format, sample rate,
  and channel count.
- Renders to a uniquely-created temporary file in the destination directory.
- Uses FFprobe to verify expected streams, video dimensions, and duration.
- Publishes the validated output with an atomic same-volume hard link. An
  existing destination is never overwritten.
- Removes temporary output after render, validation, or cancellation failures.
- Forwards cancellation, progress, and log callbacks to the process runner.

## Deliberate limitations

- Only local media paths are supported; network URLs need a separate, explicit
  input/download policy.
- Raster image formats must be decodable by the installed FFmpeg image2 demuxer.
- The output directory must already exist.
- Publication requires same-volume hard-link support.
- UI threading, render queue persistence, and recovery after application
  shutdown remain separate work.
- Source-native variable-frame-rate timestamp mapping, subtitles, clip opacity,
  transitions, and playback-rate changes remain unsupported.

## Tests

Run the full unit suite twice, as required by the repository CI:

```powershell
python -m compileall -q app persiancut tests main.py
python -m unittest discover -s tests -v
python -m unittest discover -s tests -v
```

The integration suite requires FFmpeg and FFprobe and exercises real video,
audio, and still-image renders. CI installs FFmpeg before running the suite.
