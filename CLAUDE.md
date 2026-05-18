# CLAUDE.md

## Project overview

`extract_audio.py` — extracts audio from a TubeArchivist media library. Audio streams are copied with ffmpeg (no re-encoding). Runs once or as a cron-scheduled service.

## File map

| File | Purpose |
|---|---|
| `extract_audio.py` | Entrypoint: orchestrates run_once(), cron loop |
| `src/config.py` | Env var loading and validation, `Config` dataclass |
| `src/ta_api.py` | TubeArchivist REST client (`TAClient`) |
| `src/resolver.py` | Turns `TARGET` list into `VideoFile` objects by walking the library path or querying the API |
| `src/extractor.py` | ffprobe codec detection + ffmpeg stream-copy extraction |
| `src/metadata.py` | Embedded metadata detection (mutagen) + TA API fallback writing |
| `src/logger.py` | One-line-per-video structured log (NEW / SKIPPED / ERROR) |
| `requirements.txt` | Python deps: `requests`, `mutagen`, `croniter` |

## Key design decisions

- **No re-encoding.** `ffmpeg -c:a copy` only. Output container is chosen by probing the audio codec with ffprobe.
- **Skip on conflict.** Existing output files and name collisions are silently skipped (logged as SKIPPED), never overwritten.
- **Library walk, not API pagination.** `all` and `channel` targets resolve by walking `TA_LIBRARY_PATH` on disk. Only `playlist` targets require a TA API call for video enumeration.
- **Metadata is best-effort.** If mutagen fails to write tags, the audio file is kept and no error is raised.
- **Cron runs immediately on first start**, then waits for the next scheduled time before running again.

## TubeArchivist API notes

The client assumes TA's standard REST API structure:

- `GET /api/video/<id>/` → `{"data": {...}}`
- `GET /api/video/?playlist=<id>&page=<n>` → `{"data": [...], "paginate": {"next_pages": [...]}}`
- `GET /api/playlist/<id>/` → `{"data": {"playlist_name": "...", ...}}`
- `GET /api/channel/<id>/` → `{"data": {"channel_name": "...", ...}}`

If your TA version uses a different shape, update `src/ta_api.py` accordingly.

## TubeArchivist library structure assumed

```
TA_LIBRARY_PATH/
  <channel_id>/
    <video_id>.mp4   (or .mkv, .webm, etc.)
```

If TA changes its on-disk layout, update `src/resolver.py`.

## Maintenance reminders

- **Update this file** if you add new env vars, change the file layout, or modify core behaviour.
- **Update README.md** if you add or rename env vars, change OUTPUT_TYPE values, or change the logging format.
- **Update `requirements.txt`** if you add or remove Python dependencies.
- **Update `tests/`** whenever any source file changes — add, modify, or remove tests to match. Run `pytest tests/` after every change to confirm all tests pass.
