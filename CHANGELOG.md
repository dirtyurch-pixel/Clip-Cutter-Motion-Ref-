# MOTION STUDIO 4.2 BETA 1

20 December 2026. This release adds the approved dark workspace and range frame extraction to the existing application. The earlier build informally called 4.2 in conversation remains tagged 4.0 Beta 2. This build is explicitly versioned 4.2 Beta 1.

## Workspace and titles

- Charcoal theme with blue accents and amber End markers, top navigation and a Project menu
- Background thumbnail library with original local filenames; newly downloaded videos use original online titles stored in small .motion.json companion files. Older downloads fall back to their local filenames
- Central preview and a resizable Clip, AI and Frames inspector; the Add to queue button stays visible outside the scrolling settings
- Existing inclusive frame range and exclusive stop-time contract, native playback audio, live dragging, speed, loop, crop, flip and snapshots retained
- Range tools contains exact times, Set start, Set end, Reset and Replace selected clip. Automatic timeline thumbnails, zoom and a collapsible queue strip; double-click a queued card to edit its range
- Existing Import, AI review and Export screens remain accessible. Project V3/V4 compatibility, trackers, anatomy, corrections and all earlier output styles retained

## Frame extraction

- Choose Every N frames or Total count. Intervals start at the first included frame; the final frame is included only if the interval lands there. Counts include both endpoints when at least two frames are requested
- Save PNG or quality-95 JPEG to a new folder or ZIP. Original output offers source pixels after rotation/crop/flip, or the letterboxed 720p editor canvas. Non-square source pixels are not rescaled in Source pixels mode
- Extract current editor ranges or queued ranges. Queued clips offer Original, Silhouette or Both. AI output uses the existing renderer, corrections, swaps and style; a full analysis runs when no reusable full preview exists
- Preview up to 36 representative original frames. Each completed export includes numbered images, a contact sheet of up to 36 samples and frames.json with exact source timestamps and frame numbers. No interpolated frames are generated
- Sequential indexed decoding, cancellation checkpoints and temporary output staging. Cancelled/failed runs are removed; previous exports and source media remain intact

## Validation and documentation

See TESTS.txt for the final test count and results. Tests cover frame content and boundaries, corrected/swapped AI output, variable frame rate, rotated dimensions, PNG/JPEG/ZIP, failed previews, cancellation cleanup, non-overwrite, titles, the queue and layout at 1100x700, 1366x768 and 1600x900. The first 37-case regression run and the expanded 46-case run passed. Final additional cases validate frame extraction from variable-rate/rotated inputs and corrected AI masks.

The 11-page illustrated guide includes the new workspace and extraction walkthrough. Its generation source and sanitised synthetic illustrations are retained in docs. Some unchanged specialist-dialog illustrations show the preceding theme. Build the PDF from the repository root with `python docs/build_guide.py` and ReportLab installed.

Tests use Linux, Python 3.12 and offscreen Qt. Windows setup, physical audio, live YouTube metadata/downloads and performance on the target laptop remain unverified. The retained playback and AI tests verify functional behaviour, not real fight tracking accuracy. This is a beta: extract into a new folder and retain previous versions.

# MOTION STUDIO 4.1 BETA 1

18 December 2026. Extract the full ZIP into a new folder. Keep your existing projects and previous versions. Use new JSON filenames. Earlier builds cannot interpret the new edit types correctly.

## Getting started

1. Queue a short clip. Open AI review and choose Anatomy, then Martial arts precision.
2. Select Save and test 12 frames. Use Review full clip to inspect a later stance.
3. Use the view menu for Hand detail, Foot detail, Difference and Split screen. Open Correct / report to work at up to 800%.
4. Set the AI export style in Anatomy. Output shows that choice. Use the User guide button for illustrated instructions on pages 5 to 8.

## Changes since 4.0 Beta 2

- Native source regions are read after rotation, crop and flip. OpenCV GrabCut refines uncertain boundaries using colour and a protected interior. The local solver caps its longest patch dimension at 960 pixels. Small hand and foot patches can retain substantially more detail than the reduced preview. Final output remains 1280 by 720. Detection sizes now include 960 and 1280.
- MediaPipe Holistic estimates 33 body landmarks and up to 21 landmarks per hand on individual fighter crops. MediaPipe Hands retries a regional crop when a wrist but no detailed hand is available. This is a 75-point body and hand representation. Facial mesh points are unused. The 133-point RTMW checkpoint was inaccessible, so that model is not included. The existing 17-joint RTMPose export remains separate.
- Choose every frame, flagged frames or an inclusive range. The flagged option still scans poses on all frames. Adjust edge search, region-sensitive smoothing and minimum component area. The original masks remain available separately. Small model fragments near hand and foot landmarks are reconsidered. Possible gaps, excessive width, lost joints, unstable area and overlaps are flagged for inspection.
- New previews include standard and anatomical masks, source, transparency, outlines, differences, enlarged extremities and split screen. Choose Classic, Anatomical, Internal contour, Shaded limbs, Colour-coded anatomy, Skeleton or Hand emphasis for AI video and PNG output. Anatomical styles are estimated projections. Lines can imply an incorrect depth order.
- Zoom, right-drag panning, edge-sensitive strokes, single-pixel edits, filled lasso, protected regions, per-mask undo, redo, neighbour overlays and motion-following in both directions are available in Correct / report. Protection snapshots mask values. New edits clear redo. Keep a copy before replacing a queued range.
- Start.cmd installs extra packages separately. Optional.cmd retries setup. MediaPipe 0.10.21 uses protobuf 4.25.8. The bootstrap installs the modules used by the CPU solutions alongside the existing OpenCV and NumPy stack. It does not install a second OpenCV build or the optional training stack. See [MediaPipe](https://github.com/google-ai-edge/mediapipe), [OpenCV](https://github.com/opencv/opencv), anatomy.txt and the existing licence notices.

## Verification and remaining risks

The test suite runs with python -m unittest -v in an environment with the listed packages visible. Set MOTION_TEST_POSE to the previously verified RTMPose checkpoint to run the optional inference case. Tests cover high-contrast synthetic finger gaps, native region alignment, style rendering, H.264 timing, selectable ranges, live model execution, manual edits, protection, cut boundaries, low-confidence stops and the guide link. Synthetic points and masks isolate the rendering and editing tests.

A separate local test used three shifted frames of the Ultralytics bus sample with real YOLO Nano segmentation and MediaPipe. Both 960 and 1280 produced three-frame H.264 exports. The detector found detailed landmarks on both hands of one subject and neither hand of the other. There was no combat ground truth. The test cannot establish how accurately a martial arts stance will be reproduced.

The first hand test exposed filled finger gaps. The revised algorithm checks strong contrast on uniform backgrounds. The first backward tracking test stopped on compression noise. The retry uses smoothed features and checks the original pixels. A project validator regression was corrected. Missing information, fast motion and similar colours can still defeat refinement. Check before export. Landmark predictions can be wrong. No model restores invisible anatomy reliably.

Testing used Linux, Python 3.12 and offscreen Qt. Windows x64 Python 3.11 binary packages were located for anatomy.txt. Windows setup, CPU instruction compatibility, the target laptop, physical audio, live YouTube and real combat still require verification. First try a short clip. If processing is slow, lower Size, limit the frame range or switch refinement off. The following notes describe earlier builds only.

# MOTION STUDIO 4.0 BETA 2

18 December 2026. Use a new writable folder. Extract the Windows ZIP and launch Start.cmd. Keep Beta 1 and 3.2. Open an existing project and save under a new name.

## Editor changes

- Qt Multimedia installs during setup. Sound starts on when a clip has audio. A volume slider and mute control work during playback. Qt supplies the playback clock and decoded video. The existing silent preview remains available if the multimedia backend fails.
- Start, End and the scrub marker request live frames through a single background decoder. Intermediate requests are coalesced. Release selects the exact indexed frame. Large preview hides clip settings. The end time remains exclusive.
- Paste a permitted YouTube link to request the public thumbnail, title and author. Only the extracted video ID is used. This contacts YouTube before download. A failed lookup leaves local editing available.

## Five integrations

1. [OpenCV DIS](https://docs.opencv.org/4.x/de/d4f/classcv_1_1DISOpticalFlow.html) performs dense motion repair on newly queued clips. Existing clips without a flow setting retain Farneback. Use Correct / report to compare. Manual stroke propagation still uses sparse optical flow.
2. [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) supplies Adaptive in the cut sensitivity list. Check close cuts and flashes.
3. [Norfair](https://github.com/tryolabs/norfair) supplies CPU track associations to the existing appearance matcher. Choose it after an initial preview, then Apply and analyse. Lightweight remains the default.
4. [RTMPose-M](https://github.com/open-mmlab/mmpose/tree/main/projects/rtmpose) estimates 17 COCO joints per detected mask. Choose RTMPose after analysis. Joints toggles the overlay. Save joints exports the analysed range with source frame numbers, seconds and 720p coordinates before swaps. Missing masks have no estimates. A score is not a calibrated probability. Review overlaps manually.
5. [ONNX Runtime](https://github.com/microsoft/onnxruntime) runs pose estimation on two CPU threads. YOLO segmentation retains its existing PyTorch path. No claim of improved YOLO speed is made.

The pose checkpoint is optional. The official host refused access here. The first-use prompt offers the pinned [GitHub mirror](https://github.com/shilu-stha/rtmpose-onnx-example/tree/7f45b733dbe1b371ab37634044414bacd202767e). The exact download URL is in pose.py. The SHA-256 of the tested mirror file is 5c0a4bf67953e6d2ac43ce15e77dc9d5d354ae18430a47d2c5963a7bc5683e3c. The check confirms byte equality to that file. Independent upstream authenticity and commercial checkpoint terms are unverified. The ZIP excludes this checkpoint. The source footage stays local.

## Verification and limits

24 automated tests passed on Linux with Python 3.12, offscreen Qt 6.7.3 and the optional pose checkpoint. Run python -m unittest -v with the dependencies visible and MOTION_TEST_POSE pointing to that checkpoint. The inference case skips when weights are absent. Tests cover the original 16 cases plus live dragging before release, sound controls, playback at non-zero Start, artwork and stale metadata, large preview, DIS, adaptive cuts, Norfair and pose JSON. The pose test verifies inference and data flow on synthetic masks, not joint accuracy.

A separate 1280 by 720 video with a 440 Hz tone ran twice at 30 fps for four seconds. A virtual PulseAudio sink captured 440.01 Hz with sound enabled and zero signal when muted. Qt delivered 120 distinct frame timestamps in both runs. This does not measure physical display cadence, lip sync or laptop performance. Direct Windows x64 Python 3.11 wheel availability was checked for the listed binary packages. FilterPy 1.4.5 builds from source. Installation and audio on Windows, the target CPU, live YouTube responses and real fight footage still need verification. Optional.cmd retries additional packages. See README.txt for existing model and licence notices.

# PREVIOUS BUILD

# MOTION STUDIO 4.0 BETA 1

18 December 2026. The last confirmed stable handover is 3.2. This is a Windows source package for testing. Keep 3.2 intact.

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
5. Resolve failures and record evidence in the handover before promoting to stable.
