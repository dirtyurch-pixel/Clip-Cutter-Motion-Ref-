from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit
from reportlab.lib.colors import HexColor
from PIL import Image
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import reportlab
from pathlib import Path
fontdir=Path(reportlab.__file__).parent/'fonts'
pdfmetrics.registerFont(TTFont('Guide',str(fontdir/'Vera.ttf')))
pdfmetrics.registerFont(TTFont('GuideBold',str(fontdir/'VeraBd.ttf')))
pages=[
('import','Set up and import',[
('1   Keep your working copy','Extract the entire ZIP into its own writable folder. Keep previous releases. Use User guide to reopen this PDF. This beta targets Windows 10 or 11 x64, AVX and Python 3.11 x64. First setup needs internet and several GB free. Windows installation is awaiting verification.'),
('2   Start Motion Studio','Double-click Start.cmd and leave the console open. A compatible nearby AI environment may be reused. Desktop tools install locally. Sound installs automatically. If advanced tools fail, close the app, run Optional.cmd and restart. No GPU is required.'),
('3   Organise sources','Use the Project menu for New project or Project settings to name the project and both characters. Change base redirects future exports. Add videos accepts multiple files. Indexed MP4 is safest. MOV, MKV and WebM depend on codecs and timestamps. Select a row and choose Edit selected, or double-click. Show in folder locates the source.'),
('4   Protect your project','Open project accepts trusted V3 and V4 JSON. Save project writes V4. Use a new name because older versions cannot read V4. Keep source videos in place. Settings, queue, swaps and edits are saved. Preview files and source media stay outside the project.')]),
('manager','Manage downloads',[
('1   Choose the destination','Use Change under YouTube before starting. Open downloads folder shows the current location. Previous downloads appears for recognised older folders. Use only links you have permission to download. Pasting a valid link requests a thumbnail, title and channel from YouTube. These can be unavailable. Download video saves the clip.'),
('2   Inspect one link','Open Manager. Fetch details for one link to see the available title, image, duration in seconds and chapters. Choose an offered 360p to 2160p video stream and frame rate. Sizes may exclude audio and are estimates. A question mark means unavailable. Automatic caps height at 1080p. Audio only saves an M4A outside the video library.'),
('3   Queue one or more links','Paste one link per line for automatic or audio mode. Enter a name or leave it blank for the video ID. Enter optional video ranges on separate lines, such as 00:31 - 00:38. All ranges apply to each link. Queue skips matching jobs. Start queue downloads the full source before local frame-snapped trimming. Allow space for both.'),
('4   Recover a job','Cancel pauses at a checkpoint. Retry / resume restarts queued work and reuses partial files where supported. A server may require a restart. Rename changes a pending output. Forget row clears history only. Download paths and canonical URLs persist locally. Close the app and run Update YouTube.cmd for tool errors. For access refusals, use a permitted local copy.')]),
('edit','Mark exact ranges',[
('1   Find the shot','Choose a thumbnail in Media. Original local filenames are shown. New downloads retain the original online title in a companion .motion.json file. The timeline loads 16 thumbnails automatically; Thumbnails refreshes up to 24 positions. Zoom from 1x to 8x and pan using the horizontal scrollbar. Drag the lower white marker to scrub. Both handles preview while dragging. Release to settle on the exact frame. Sound starts on for audio clips. Use the volume slider or mute. Large preview hides the library and inspector. Clear it to restore them.'),
('2   Set the boundaries','Drag blue for Start and amber for End. Read both times live. End is the instant after the last included frame. Range tools > Enter exact times snaps to frame boundaries. Frame and the Range tools commands Set start and Set end use inclusive frame numbers. Reset restores the full range. Use Space to play or pause and Left or Right to step when the page has focus.'),
('3   Set framing and output','Use the Clip tab on the right. Crop removes the same percentage from each edge before horizontal Flip. Settings affect both output types. PNG saves the current letterboxed 720p view to a new file. Choose the character starting on the left, a name and AI silhouettes, Original or Both.'),
('4   Build the queue','Add to queue captures one range. Repeat for other ranges or sources. The bottom queue strip collapses using Selected clips. Double-click a card to reopen its range. Split at cuts queues suggested shots. Adaptive uses PySceneDetect to compare nearby changes. More cuts increases sensitivity. Check flashes, fast action and short shots manually. Reopen a row from Export. Range tools > Replace selected clip clears its swaps, tracking and corrections. Duplicate first to keep them.')]),
('review','Check identities and speed',[
('1   Start with a short test','Choose a queued clip and Test 12 frames. For an older CPU, try CPU preset and Fast test (Nano 384). Balanced uses Nano 512. Detail uses Medium 512. Fine detail uses Medium 640 and can take much longer. The speed estimate comes from your preview and varies with the footage.'),
('2   Compare a full clip','Review full clip analyses the queued range. Use Play and the arrows to compare movement. Next warning visits flagged sections. Next blank finds missing detections. Motion repair fills gaps supported by adjacent frames and flags suspected reversals. Check overlaps, cuts, hands and feet even when there is no warning.'),
('3   Control colours','Model, Size, Motion repair and Colours apply across the project. Choose a preset, swap the palette or customise either character and the background. Swap from here toggles the colour assignment at the current frame. Add a second marker to end the change. Clear swaps also clears the initial side choice.'),
('4   Check body position','RTMPose estimates 17 joints per detected person in the current preview. First use asks to download a 54 MB model. Toggle Joints or Save joints as JSON. Corrections invalidate the estimates. Use Anatomy to set the actual output style. Correct / report opens editing and warnings. Illustrations use synthetic shapes and sample masks. Their timing is illustrative.')]),
('correct','Correct a difficult shot',[
('1   Select people','Choose Lock by click. Click inside A, select B and click the other person on the same frame. Use the first clear frame. Locks start there and follow appearance, so similar clothing may confuse them. Re-click later to update an identity. Clear locks removes all clicks. A and B refer to mask IDs before colour swaps.'),
('2   Remove distractions','With Exclude rectangle, drag across a background area. Detections centred there are ignored for the whole clip. Clear zones removes all rectangles. Confidence 105 means 0.105. Higher values can miss limbs or people. Persistence retains tracks for missed frames, initially six. Apply and analyse reruns the full clip.'),
('3   Compare tracking','Lightweight is the default. Norfair, ByteTrack and BoT-SORT supply association IDs. Recheck after cuts. Centre lines shows mask geometry. DIS is fast optical flow for new clips. Choose Farneback for the earlier repair method. Apply and analyse saves these settings.'),
('4   Paint and verify','Select Paint or Erase, choose A or B and set Radius in 720p pixels. Painting assigns the pixels to that mask. Erasing affects only the selected mask. Follow frames adds up to 30 frames per direction using optical flow. It stops at detected cuts or unreliable motion. Check each result. Undo fighter removes the last stroke for that mask. Reset fighter clears its strokes. Done keeps edits. Save the project.')]),
('export','Export and recover',[
('1   Verify the queue','Select a row. Edit its name or output and press Apply. Review AI returns to analysis. Copy range to editor reopens the source. Duplicate makes an independent copy including corrections. Remove takes a row out of the queue. Save a project copy before large changes.'),
('2   Choose the deliverables','Export selected processes one row. Export all clips runs the queue in order. AI silhouettes are silent H.264 at 1280 by 720. Original re-encodes the trimmed source as H.264 with available audio and the selected framing. Both creates separate files. Check contact, timing and identities before using the result as a motion guide.'),
('3   Locate files','Open folder shows the project directory. By default, look under Videos / Motion Studio / Projects / project name / Exports. Each run has a dated folder with Originals or Silhouettes. Cancel stops at a checkpoint. Completed files remain. Check any Error rows and retry only those clips.'),
('4   Troubleshoot','For a model hash error, extract both original weights again. For a seek or timing error, import a fresh indexed MP4. For a slow preview, lower Size or shorten the range. For a startup error, keep the console message, check Python and AVX and return to 3.2 if necessary. Report the source type, settings, frame and steps without sharing private footage.')])]
pages[4:4]=[
('anatomy','Try a martial arts stance',[
('1   Start with one difficult shot','Duplicate the clip in Export. Choose the copy in AI review. Select Medium and 640 as a starting point, or Nano and 512 for a faster trial. Size and model affect the entire project. The 960 and 1280 options cost more CPU time. They cannot recover detail absent from the source.'),
('2   Choose Anatomy','Press Martial arts precision. This sets Every frame, Anatomical output, a seven-pixel edge search, no smoothing and a minimum area of two pixels. Save and test 12 frames runs the opening frames. If the stance comes later, mark a shorter clip or run Review full clip.'),
('3   Limit processing','Frame range uses inclusive clip frame numbers starting at 1. Flagged frames scans poses throughout, then refines areas on flagged frames. Outside the chosen range the ordinary masks remain. Off with Classic returns to standard processing. Save settings clears the temporary preview.'),
('4   Tune one control at a time','Edge search is a 720p radius. Zero disables the GrabCut edge search. Try a smaller value if background leaks in. Smoothing ranges from 0 to 3 and concentrates on the torso. Keep areas from filters small components by pixel area. Lower it for fine shapes. Check the result at normal speed.')]),
('hand','Check hands and feet',[
('1   Compare the actual outline','In AI review, use the view menu beside Anatomy. Output shows the selected export style. Standard and Anatomical compare the two masks with the same manual edits. Split screen places Standard on the left. Original displays the source. These views do not change the export setting.'),
('2   Inspect hands','Hand detail shows each detected wrist with source and refined crops alongside each other. Foot detail does the same for ankles. Rows correspond to mask IDs before colour swaps. Left and right refer to the estimated body sides. No confident landmark means you should inspect manually.'),
('3   Read warnings','Next warning moves between flagged sections. Hover over a note or use Correct / report and Report for details. Check missing hands, feet, gaps, wide or merged limbs, unstable area, sudden movement and overlap. These are prompts for inspection. They are not confirmed errors.'),
('4   Understand the limits','MediaPipe checks body and foot landmarks plus up to 21 points per hand. A second hand detector checks missed wrists. Blur, similar clothing, occlusion or a pose outside the frame can defeat both. The illustration uses a synthetic test hand and supplied test points to show the controls.')]),
('zoom','Make precise corrections',[
('1   Position the view','Open Correct / report. Select the frame and mask. Choose 100%, 200%, 400% or 800%. Right-drag or middle-drag to pan and use Centre to reset the view. The Previous and Next overlays help compare nearby frames. They stop at detected cuts.'),
('2   Select a tool','Choose Paint to include or Erase to remove. Click for a single correction or drag a stroke. Brush uses the radius in 720p pixels. Pixel draws one pixel wide. Lasso fills the region you trace. Edge follows nearby pixels of a similar colour within the brush radius. Check for background leakage.'),
('3   Protect details','After fixing a hand or foot, select Protect and paint over it. Protection stores the current mask values for the covered area and blocks later strokes there, including the other mask. Cyan rings show the stroke ends. Undo the protection to edit again. Undo fighter and Reset fighter act on the selected mask. Redo restores undone strokes until another edit.'),
('4   Follow movement','Set Follow frames from 0 to 30 and choose Forward, Backward or Both. Both can affect 30 frames on each side. Tracking stops at detected cuts or low confidence. Verify each affected frame. Use zero for isolated fixes. Done keeps changes in memory. Save project preserves them.')]),
('styles','Choose an export style',[
('1   Preserve the outer shape','Use Anatomy to set AI video and PNG style for this clip. Classic uses the standard mask. Anatomical uses refined boundaries when available. Both retain corrections. Select Anatomical first if the movement reference needs to stay plain.'),
('2   Reveal an overlapping arm','Internal contour draws boundaries around estimated limb regions. Shaded limbs changes brightness. Colour-coded anatomy distinguishes the arms, legs, hands and feet. These projected regions are approximations clipped to the silhouette. They do not establish which limb is in front.'),
('3   Emphasise motion','Skeleton adds estimated bones and joints and can extend outside the mask. Hand emphasis colours hand regions by mask. The separate RTMPose Joints switch is review only. The examples above use synthetic geometry. If a landmark is missing, the affected detail may stay plain.'),
('4   Verify the file','Outline shows edges only. Transparent overlay compares the silhouette to the original. Difference marks additions in green and removals in red. AI PNG saves the selected export style, not these inspection views. Return to Output, clear Joints, then review the full clip before exporting.')])]

pages.insert(3,('frames','Extract frames from a clip',[
('1   Select a range','In Workspace, drag Start and End as usual. Open the Frames tab and choose Extract range frames. For a saved queue range, use Extract frames in Export or AI review. Source frame numbers start at 1. End remains the stop instant after the last included frame.'),
('2   Choose the sample','Every N frames starts at the range start and advances by N. It includes the final frame only if the interval lands there. Total count spreads samples from first to last; a count of one takes the first. The count cannot exceed the frames in the range. Preview frames shows up to 36 representative original images, never an AI quality preview.'),
('3   Choose images and size','PNG is lossless. JPEG uses quality 95 and saves space. Source pixels keeps the original decoded dimensions after rotation, crop and flip; it does not rescale non-square pixels. 720p preview uses the same letterboxed view as the editor. Original, Silhouette and Both are available for queued clips. AI output is always 720p and uses the clip style, corrections and swaps. Full analysis runs if needed.'),
('4   Save and locate','Save frames asks for a destination. Each run creates a new uniquely named folder or ZIP containing numbered images, frames.json with source times, and a contact sheet of up to 36 original samples, or silhouette samples in silhouette-only mode. ZIP creation needs temporary disk space. Cancel stops at a checkpoint and removes the incomplete run. Existing exports remain. Save project separately to retain edits.')]))

c=Canvas('Motion_Studio_Guide.pdf',pagesize=(595,842))
c.setTitle('Motion Studio 4.2 beta 1 | Windows guide')
def text(x,y,t,size=11,bold=False,colour='#24384a'):
    c.setFillColor(HexColor(colour));c.setFont('GuideBold' if bold else 'Guide',size);c.drawString(x,y,t)
for i,(pic,title,blocks) in enumerate(pages,1):
    text(34,807,'MOTION STUDIO     /     4.2 BETA 1                                     WINDOWS GUIDE',10,True,'#007966')
    text(509,807,f'{i:02} / {len(pages)}',10,True)
    text(34,768,title,25,True)
    path='docs/images/'+pic+'.png'
    w,h=Image.open(path).size
    scale=min(527/w,300/h)
    c.drawImage(path,(595-w*scale)/2,451,w*scale,h*scale)
    y=426
    for head,body in blocks:
        text(34,y,head,13,True,'#006c5a');y-=17
        for line in simpleSplit(body,'Guide',10.4,525):
            text(34,y,line,10.4);y-=13
        y-=13
    print(pic,y)
    assert y>12, (pic,y)
    c.showPage()
c.save()
