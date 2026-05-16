# ta-audio-extract

Extracts audio from videos in a [TubeArchivist](https://github.com/tubearchivist/tubearchivist) library. Audio streams are copied as-is (no re-encoding). Can run once or on a recurring cron schedule.

## Requirements

- Python 3.11+
- `ffmpeg` and `ffprobe` available in `PATH`

```
pip install -r requirements.txt
```

## Usage

```bash
TA_TOKEN=your_token \
TA_URL=http://localhost:8000 \
TARGET=all \
TA_LIBRARY_PATH=/data/media \
OUTPUT_PATH=/data/audio \
python extract_audio.py
```

## Configuration

All configuration is via environment variables.

| Variable | Required | Default | Description |
|---|---|---|---|
| `TA_TOKEN` | Yes | — | TubeArchivist API token |
| `TA_URL` | Yes | — | Base URL of the TubeArchivist instance (no trailing slash) |
| `TARGET` | Yes | — | What to extract. See [TARGET](#target) below |
| `TA_LIBRARY_PATH` | Yes | — | Path to the TubeArchivist media library on disk |
| `OUTPUT_PATH` | Yes | — | Destination directory for extracted audio files. Created automatically if it does not exist |
| `OUTPUT_TYPE` | No | `flat_id` | Output directory structure. See [OUTPUT_TYPE](#output_type) below |
| `CRON` | No | — | Cron expression. If set, runs as a persistent service on this schedule. If unset, runs once and exits |

### TARGET

Comma-separated list of targets to extract. Two forms are accepted:

- `all` — extract every video in the library. Cannot be combined with other values.
- `[playlist|channel|video]:<id>` — extract a specific item by its YouTube ID.

Multiple specific targets can be combined:

```
TARGET=channel:UCxxxxxx,playlist:PLxxxxxx,video:dQw4w9WgXcQ
```

If a video appears in multiple targets it is only extracted once.

**Note:** `playlist` targets require a live TA API call to look up which video IDs belong to the playlist. `channel` and `video` targets are resolved by walking `TA_LIBRARY_PATH` directly.

### OUTPUT_TYPE

Controls how extracted files are organised inside `OUTPUT_PATH`.

| Value | Structure | Example |
|---|---|---|
| `flat_id` | `OUTPUT_PATH/<video_id>.<ext>` | `audio/dQw4w9WgXcQ.m4a` |
| `flat_name` | `OUTPUT_PATH/<video_title>.<ext>` | `audio/Never Gonna Give You Up.m4a` |
| `id` | `OUTPUT_PATH/<playlist_id\|channel_id>/<video_id>.<ext>` | `audio/PLxxxxxx/dQw4w9WgXcQ.m4a` |
| `name` | `OUTPUT_PATH/<playlist_name\|channel_name>/<video_title>.<ext>` | `audio/Rick Astley/Never Gonna Give You Up.m4a` |

For `id` and `name`, the parent directory is the **playlist** if the video was targeted via a playlist, otherwise the **channel**.

**Collisions:** if the destination file already exists (for any output type), the video is skipped. This also handles name collisions under `flat_name` and `name`.

### CRON

Standard 5-field cron expression. The script runs immediately on startup, then waits for the next scheduled time.

```
CRON="0 4 * * *"   # every day at 04:00
CRON="*/30 * * * *" # every 30 minutes
```

## Audio extraction

Audio streams are extracted with `ffmpeg -c:a copy` — the codec, bitrate, and all stream data are preserved exactly. The output container is chosen to match the audio codec:

| Codec | Extension |
|---|---|
| AAC | `.m4a` |
| MP3 | `.mp3` |
| Opus | `.opus` |
| Vorbis | `.ogg` |
| FLAC | `.flac` |
| AC3 | `.ac3` |
| Other | `.mka` |

## Metadata

If the source video file already has embedded audio metadata (detected by the presence of a `title` tag), the extracted audio inherits it automatically via ffmpeg's stream copy.

If no embedded metadata is found, the script fetches it from the TA API and writes the following tags into the output file:

- **title** — video title
- **artist** — channel name
- **date** — publication year
- **comment** — first 500 characters of description
- **genre** — first 5 tags (comma-separated)

Metadata write failures are non-fatal; the audio file is still kept.

## Logging

Each processed video produces exactly one log line:

```
[2026-05-17 12:00:00] NEW     dQw4w9WgXcQ  →  /data/audio/dQw4w9WgXcQ.m4a
[2026-05-17 12:00:00] SKIPPED dQw4w9WgXcQ  (already exists)
[2026-05-17 12:00:00] ERROR   dQw4w9WgXcQ  (ffmpeg error message)
```

`NEW` and `SKIPPED` go to stdout; `ERROR` goes to stderr.
