# MOTION STUDIO 4.0 BETA 1

18 December 2026. The last confirmed stable handover is 3.2. This is a Windows source package for testing. Keep 3.2 intact.

## Changes since 3.2

- This release adds mask protection during repair, identity anchors, optional tracker matching, exclusion zones, optical flow strokes, centre lines, transform support and original path protection.
- It integrates correction review, V4 projects, V3 reading, frame PNGs, filmstrip, looping, playback rate, optional audio, duplication and clip framing.
- It adds the persistent manager, format and metadata lookup, multiple URLs, full downloads with local trims, audio-only output, checkpoint cancellation and retry.
- It adds CPU presets, optional installation, isolated desktop tools, project validation, timestamp and audio checks, test fixtures and benchmark.

## Scope and limitations

- Lightweight remains the CPU default. ByteTrack and BoT-SORT use the pinned Ultralytics implementation with optional lap 0.5.12. Their associations supplement the existing two-mask matcher. BoT-SORT neural re-identification is disabled. Appearance anchors can misidentify similar clothes. Foreground selection is by mask click and centre-based exclusions. Lost detections cannot be selected. A cut clears active positions and preserves appearance anchors. Check every cut.
- Motion repair now retains existing non-zero pixels and flags possible reversals. Manual strokes are applied afterwards. Sparse optical flow follows drawn points for up to 30 future frames. It can drift. A stroke survives re-analysis as saved coordinates. The skeleton is a morphological centre line, not a pose model. Quality presets use inference size and repair. There is no generative enhancement.
- Cutie is unavailable. The upstream MIT source and model retrieval instructions are public, but the example uses CUDA. No verified CPU build, checkpoint redistribution terms, memory measurement or independently recovered integration was available. No weights were installed. See https://github.com/hkchengrex/Cutie and https://github.com/hkchengrex/Cutie/blob/main/LICENSE
- Multiple ranges are separate queue rows. Zoom pans via the scrollbar. Crop is symmetric per edge. PNGs use 720p preview coordinates. Original exports honour crop and flip. Audio preview is optional, editor only, and may drift. Optional.cmd installs PySide6-Addons 6.7.3 and lap into this copy's tools environment. Base dependency pins are unchanged.
- Manager stores canonical links, file paths, names, formats, ranges and states in local Qt settings. Pending names can change. Forgetting history does not remove files. Cancel pauses at checkpoints. Restart depends on retained partial files and server support. The first failure pauses the queue. Ranges always use full download and local trimming. Audio-only ranges and direct network range downloads are unavailable. Format metadata, size, merging, thumbnail and chapters depend on the provider. The old quick action remains separate from manager history. Standard TLS verification is used. The removed no-certifi compatibility option changed the trust store, which alone did not establish that verification was disabled.
- No Windows installation or update, live service, physical audio, target laptop, real combat footage, Seedance or long-duration reliability result is claimed. No zero-regression guarantee. Test clean installation and upgrade on separate copies before general release.

## Evidence

The report in TESTS.txt records 16 passing unittest cases on Linux x64 Python 3.12, Qt offscreen, PySide6 6.7.3, NumPy 1.26.4, OpenCV 4.11.0.86, PyAV 14.2 and imageio-ffmpeg 0.6.0. Run python -m unittest -v with these packages visible in one interpreter. The tests create temporary footage. Download requests and inference in the UI tests are simulated. FFmpeg encoding, PyAV indexing and Qt widget methods are real. Rotation uses display matrix metadata. Failed preliminary assertions were traced to an overlapping test pixel, a shared test settings file and an FFmpeg metadata flag that produced no rotation. All three fixtures were corrected.

The independent benchmark used torch 2.6.0+cpu, torchvision 0.21.0+cpu and Ultralytics 8.3.161. Run python benchmark.py with the weights present and optional dependencies visible. Each row covers 12 translated views of the bundled Ultralytics sample photograph at size 512. Columns are model, association, frames per second, missing mask count, majority-label reversal events and mean label agreement on the aligned foreground union.

```
Nano Lightweight 7.25 0 0 0.984
Nano ByteTrack 5.54 0 0 0.984
Nano BoT-SORT 5.85 0 0 0.984
Medium Lightweight 1.74 0 0 0.988
Medium ByteTrack 1.88 0 0 0.988
Medium BoT-SORT 1.8 0 0 0.988
```

These single runs include first-use costs and vary with CPU load. They test inference and simple translation only. They cannot establish real identity-switch rates or rank trackers during occlusion. The separate synthetic tracker test supplies masks directly for crossing, overlap, one missing person and a third person.

## Release checks still required

1. Run Start.cmd on clean Windows 10 and 11 x64 with Python 3.11, then beside a working 3.2 installation. Confirm AVX, wheel availability, local .tools, model hashes, clean rollback and no changes to the previous environment. Run Optional.cmd and Update YouTube.cmd independently.
2. Check layout at laptop scale, actual audio sync, playback rates, adjustment of both handles, multiple projects, and launch after closing during work.
3. Use permissioned footage for grappling, cuts and similar clothing. Label identities by hand and compare missing masks, switches, export timing and peak RAM on the target laptop. Reopen corrected projects and compare exports.
4. Verify one permitted YouTube URL, actual metadata, thumbnails, available formats, high-resolution merge, pause and restart, blocked links and a multi-range download. Compare trim content to source frames and audio by ear.
5. Resolve failures and record evidence in the development record before promoting to stable.
