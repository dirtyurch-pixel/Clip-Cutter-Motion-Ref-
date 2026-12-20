MOTION STUDIO 4.2 BETA 1
Use the User guide button to read the illustrated PDF. Pages 6 to 9 cover
Anatomy, hand inspection, corrections and export styles. After queuing a
clip choose AI review, Anatomy, Martial arts precision, Save and test 12
frames. Keep previous versions and save projects under a new filename.
Earlier versions do not understand the new types of corrections.
Windows 10 or 11 x64. CPU processing. Requires AVX and Python 3.11 x64.

BETA STATUS
Windows setup, live YouTube and physical audio output are unverified.
Use a separate folder and new project filenames. See CHANGELOG.md and
Motion_Studio_Guide.pdf for changes, limitations and all new controls.

START HERE
Extract the entire ZIP into its own folder on your Desktop. Keep previous
installation folders in place. Double-click Start.cmd and leave the console
open. The launcher can reuse nearby AI packages. Desktop tools install in this
folder. Sound installs automatically. Run Optional.cmd with the app closed to retry extra tools. A fresh installation needs internet and several GB free.
The illustrated guide is in Motion_Studio_Guide.pdf.

PROJECTS
Open the Project menu in the top bar for project controls.
Project settings changes the current title and the names for both colours.
New project starts an empty queue. The default names are Character 1 and
Character 2. Name changes do not alter the underlying tracking.
Save project saves a JSON file containing the source paths, queue, ranges,
colour changes, project name, characters and AI settings. Keep source
videos in place. Open project also reads version 3 project files. New files use V4. Choose
a new filename to keep the old project unchanged. Only open trusted projects.
Projects default to Videos / Motion Studio / Projects / your project name.
Change base chooses a parent folder. Changing the name or base redirects
future exports. Existing files stay in place.

01   IMPORT
Add videos accepts one or more local videos. MP4 is recommended. MOV, MKV
and WebM require indexed, timestamped video. Select a source and press
Edit selected or double-click the row.
For a public YouTube video you have permission to download, paste one link.
Download video imports the result. Availability depends on YouTube. For
a download error, close Motion Studio and run Update YouTube.cmd. This
updates the local downloader. Manager supports persistent downloads,
formats and multiple links. See the illustrated guide before queuing.
Save to shows the exact download location. Change saves your choice for
future sessions, independently of the current project. The initial folder
is Videos / Motion Studio / Downloads. No files are moved.
Open downloads folder opens the current destination.
Previous downloads appears if the old default download folder exists.
Show in folder selects a library video in Windows Explorer. Hover over
a filename to see its full path.

02   WORKSPACE
The left Media library shows thumbnails and original titles. The centre is
the preview, the right inspector contains Clip, AI and Frames tabs, and the
bottom contains the source timeline and collapsible Selected clips strip.
Double-click a queued card to reopen its range. Use Large preview for more
viewing space. Thumbnails load in the background. Drag splitter edges to
resize panels. New YouTube downloads retain their titles in .motion.json
companion files. Older downloads use the local filename.

FRAME EXTRACTION
Use the Frames tab to save the current range as PNG or JPEG images.
Choose Every N frames or Total count, preview a representative sample,
then save a new folder or ZIP. Source pixels keeps decoded dimensions
after crop, flip and rotation; 720p preview matches the editor canvas.
For AI frames use Extract frames in Export or AI review. Both saves
original and silhouette images. A full AI analysis runs if needed. Each
run includes a numbered sequence, frames.json timestamps and a contact
sheet of at most 36 samples. Cancel removes an incomplete run.

RANGE CONTROLS
Use Range tools > Enter exact times to specify a range such as 00:31 to 00:38. Times snap to
frame boundaries. Alternatively use the frame number and Range tools > Set start / Set
end for an inclusive range. Drag the blue start and amber end handles on the upper track.
The two time boxes update as you drag. End is the stop time immediately
after the last included frame. The duration is End minus Start. The
white marker on the lower track previews a frame without changing the
range. The picture updates during dragging and settles on release. Large preview hides settings.
Sound starts on when the source has audio. Use the volume slider or untick Sound. The original audio is kept on export.
Name the clip, select who starts on the left and choose an output.
  AI silhouettes   Silent 1280 x 720 reference using the chosen colours.
  Original         Trimmed footage re-encoded as H.264 with available audio.
  Both             A file of each type.
Add to queue creates a new row. Repeat for any number of sources and ranges.
Split at cuts creates separate rows for suggested shots in the marked range.
Check those ranges and starting sides. Motion, flashes and very short shots
can cause incorrect splits. Use More cuts or Fewer cuts to adjust sensitivity.
Double-click a queued row in Export to copy it into the editor. Replace
selected clip resets swaps, tracking and corrections on that row. Add to queue keeps
the old row and creates a separate version.

03   AI REVIEW
AI mode, Size, Motion repair and Colours are available on both Edit
clips and AI review. You can change settings before queuing footage.
Try Medium at 512 with Motion repair enabled. For faster processing use
Nano. The Colours menu offers five presets, a character colour swap and
custom colours for each character and the background. Settings apply
to all AI clips in this project. Save project to remember them.
Choose a queued clip to test or review.
Nano runs faster. Size changes detection detail. The three colour buttons
change both character colours and background across the project.
Test 12 frames estimates analysis speed. Review full clip processes the
marked range. Use Play and the arrow buttons to compare the two views.
Swap from here toggles a colour marker. Add another marker where the
reversal should stop. Clear swaps also clears the initial side selection.
Motion repair uses nearby frames to recover gaps. Similar clothing, rapid
movement, cuts and overlapping bodies can still produce errors. Check
warnings before exporting. Only the current full preview can be reused.
Temporary previews are not saved inside project files.

04   EXPORT
Choose a row to rename it or change its output, then press Apply.
Export selected saves one row. Export all clips runs them in sequence.
Only selected AI ranges use the model. The completed output folder opens
automatically. Every run has its own dated folder inside Exports, with
Originals and Silhouettes subfolders. Cancel stops at a checkpoint.
Files already completed remain in place.

NEW TOOLS
On Import, pasting a valid YouTube link requests public artwork and video details.
On Edit clips, choose Adaptive beside Split at cuts for PySceneDetect.
On AI review, analyse a clip and open Correct / report to select Norfair or
the DIS and Farneback repair methods. Press Apply and analyse.
RTMPose uses ONNX Runtime for the current preview. First use offers a
54 MB download. The model is optional and footage stays local. Save joints
writes JSON using 720p preview pixels and mask identities before colour swaps.

LICENCE
Application source and bundled YOLO11n-seg and YOLO11m-seg weights under
GNU AGPL v3. See LICENSE.txt. Model credit to Ultralytics.
https://github.com/ultralytics/ultralytics
https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n-seg.pt
https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11m-seg.pt
Additional packages install separately under their own licences.
