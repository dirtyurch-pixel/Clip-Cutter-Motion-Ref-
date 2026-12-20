"""Range frame extraction, using the existing indexed decoder and AI renderer."""
from pathlib import Path
import json, tempfile, shutil, zipfile
import numpy as np
from PIL import Image, ImageDraw
from media import safe
from engine import fit


def indices(lo, hi, method, value):
    if not 0 <= lo <= hi or value < 1:
        raise ValueError('Choose a valid range and a positive interval or count.')
    if method == 'Every N frames':
        return list(range(lo, hi + 1, value))
    if method == 'Total count':
        return sorted(set(np.linspace(lo, hi, min(value, hi-lo+1), dtype=int).tolist()))
    raise ValueError('Unknown sampling method')


def original_image(frame, source, view, resolution):
    if resolution == '720p preview':
        pixels = fit(frame, source.sar, view)
    else:
        pixels, _ = fit(frame, source.sar, view, native=True)
    return Image.fromarray(pixels[:, :, ::-1])


def contact_sheet(items):
    # Bounded memory: at most 36 thumbnails, even for thousands of exported frames.
    items = items[:36]
    sheet = Image.new('RGB', (4*240, max(1, (len(items)+3)//4)*160), '#111318')
    draw = ImageDraw.Draw(sheet)
    for i, (number, seconds, image) in enumerate(items):
        image = image.copy(); image.thumbnail((228, 128))
        x, y = (i%4)*240+6, (i//4)*160+4
        sheet.paste(image, (x+(228-image.width)//2, y))
        draw.text((x, y+132), f'Frame {number+1} | {seconds:.3f}s', fill='#e6edf5')
    return sheet


def extract(source, lo, hi, numbers, parent, name, tick, view=None,
            mode='Original', fmt='PNG', resolution='Source pixels', clip=None, archive=False):
    numbers = list(numbers)
    if not numbers or numbers != sorted(set(numbers)) or numbers[0] < lo or numbers[-1] > hi or hi >= source.n:
        raise ValueError('Frame selection lies outside the clip.')
    if mode not in ('Original', 'Silhouette', 'Both') or fmt not in ('PNG', 'JPEG'):
        raise ValueError('Choose a supported output type.')
    if mode != 'Original' and (clip is None or len(clip.times) != hi-lo+1):
        raise ValueError('Analyse the full queued range before extracting silhouettes.')
    parent = Path(parent); parent.mkdir(parents=True, exist_ok=True)
    import datetime
    from uuid import uuid4
    title = safe(name)
    if title.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:title='_'+title
    target = parent/(title+'_frames_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid4().hex[:6])
    ext = 'png' if fmt == 'PNG' else 'jpg'
    sheets=[]; records=[]
    selected=set(numbers); sample=set(numbers[i] for i in np.linspace(0,len(numbers)-1,min(36,len(numbers)),dtype=int))
    with tempfile.TemporaryDirectory(dir=parent, prefix='.frames-') as tmp:
        root=Path(tmp)/'result'; root.mkdir()
        for kind in ('Original', 'Silhouette'):
            if mode in (kind,'Both'):(root/kind).mkdir()
        stream=source.frames(numbers[0],numbers[-1]) if mode!='Silhouette' else ((i,None) for i in [])
        # Sequential decoding preserves exact PTS and avoids a seek for every image.
        iterator=enumerate(stream,numbers[0]) if mode!='Silhouette' else ((i,None) for i in numbers)
        for i, frame in iterator:
            tick(i-lo+1,hi-lo+1,'Extracting frames')
            if i not in selected:continue
            images={}
            if mode!='Silhouette':images['Original']=original_image(frame,source,view,resolution)
            if mode!='Original':images['Silhouette']=clip.render(i-lo)
            names={}
            for kind,image in images.items():
                rel=f'{kind}/frame_{i+1:08d}.{ext}'
                image.save(root/rel, **({'quality':95,'subsampling':0} if fmt=='JPEG' else {}))
                names[kind]=rel
            if i in sample:
                im=next(iter(images.values())).copy();im.thumbnail((228,128));sheets.append((i,source.times[i],im))
            records.append({'source_frame':i+1,'time_seconds':source.times[i],'files':names})
        if len(records)!=len(numbers):raise ValueError('The source ended before all frames were extracted.')
        contact_sheet(sheets).save(root/'contact_sheet.jpg',quality=90)
        (root/'frames.json').write_text(json.dumps({'source':Path(source.path).name,'title':getattr(source,'title',Path(source.path).name),'start_frame':lo+1,'end_frame':hi+1,'stop_seconds':source.times[hi+1],'view':view,'original_resolution':resolution,'frames':records},indent=2),encoding='utf8')
        tick(len(numbers),len(numbers),'Finishing frame export')
        if archive:
            zipped=Path(tmp)/'frames.zip'
            with zipfile.ZipFile(zipped,'w',zipfile.ZIP_DEFLATED) as z:
                for p in sorted(root.rglob('*')):
                    if p.is_file():
                        tick(len(numbers),len(numbers),'Creating ZIP');z.write(p,p.relative_to(root))
            target=Path(str(target)+'.zip');zipped.replace(target)
        else:root.replace(target)
    return target


def open_dialog(studio, queued=False):
    from PySide6.QtWidgets import QDialog,QVBoxLayout,QSpinBox,QCheckBox,QFileDialog
    from app import add,row,label,btn,combo,screen,show
    if queued:
        if not studio.jobs:return studio.message('Add a clip to the queue first.')
        index=studio.choice.currentIndex() if studio.stack.currentIndex()==2 else studio.queue.currentRow()
        if index<0:return studio.message('Select a queued clip first.')
        job=studio.jobs[index];source=studio.sources[job['source']]
        lo,hi=job['lo'],job['hi'];view=job.get('view');name=job['name']
    else:
        if not studio.src:return studio.message('Import and select a video first.')
        source=studio.src;lo,hi=studio.lo,studio.hi;view=studio.view();name=studio.name.text();job=None
    studio.pause()
    class FrameDialog(QDialog):
        def reject(self):
            if studio.busy:
                studio.stop.set();return
            super().reject()
    d=FrameDialog(studio);d.setWindowTitle('Extract clip frames');d.resize(700,620)
    layout=QVBoxLayout(d)
    method=combo(['Every N frames','Total count']);value=QSpinBox();value.setRange(1,hi-lo+1);value.setValue(min(10,hi-lo+1))
    mode=combo(['Original','Silhouette','Both'] if queued else ['Original'])
    fmt=combo(['PNG','JPEG']);resolution=combo(['Source pixels','720p preview'])
    archive=QCheckBox('Save as ZIP');note=label('','muted');note.setWordWrap(True)
    preview=screen();preview.setText('Preview a sample before exporting');preview.setMinimumHeight(180)
    def selection():return indices(lo,hi,method.currentText(),value.value())
    def changed(*_):
        count=len(selection());note.setText(f'{count:,} frames per output. Source frames {lo+1} to {hi+1}. Preview shows up to 36 original frames. Silhouettes are 720p and may require full AI analysis.')
        preview.setText('Preview a sample before exporting')
    for control in (method,mode,resolution):control.currentIndexChanged.connect(changed)
    value.valueChanged.connect(changed)
    def sample():
        if studio.busy:return
        chosen=selection();numbers=[chosen[i] for i in np.linspace(0,len(chosen)-1,min(36,len(chosen)),dtype=int)]
        res=resolution.currentText()
        def work():
            images=[]
            for i in numbers:
                studio.tick(len(images),len(numbers),'Previewing extracted frames')
                im=original_image(next(source.frames(i,i)),source,view,res);im.thumbnail((228,128));images.append((i,source.times[i],im))
            return contact_sheet(images)
        preview_button.setEnabled(False);save_button.setEnabled(False)
        def done(im):show(preview,im)
        studio.launch('Preparing frame preview',work,done)
    def save():
        if studio.busy:return
        folder=QFileDialog.getExistingDirectory(d,'Save extracted frames in',str(studio.exportdir()))
        if not folder:return
        chosen=selection();options=(mode.currentText(),fmt.currentText(),resolution.currentText(),archive.isChecked());settings=studio.settings()
        d.accept()
        def work():
            with tempfile.TemporaryDirectory() as temp:
                clip=None
                if options[0]!='Original':
                    if studio.current is job and studio.clip and len(studio.clip.times)==hi-lo+1:clip=studio.clip
                    else:clip=studio.compute(job,temp,0,settings,studio.tick)
                return extract(source,lo,hi,chosen,folder,name,studio.tick,view,*options[:3],clip,options[3])
        def done(path):
            studio.status.setText(f'Saved {len(chosen):,} frames per output: {path}')
            studio.message('Frames saved to:\n'+str(path))
        studio.launch('Extracting selected range',work,done)
    # Re-enable on cancellation or failure as well as on successful preview.
    def enabled(*_):preview_button.setEnabled(True);save_button.setEnabled(True)
    studio.bus.done.connect(enabled)
    preview_button=btn('Preview frames',sample);save_button=btn('Save frames',save,'primary')
    add(layout,label('Extract frames','h'),label(getattr(source,'title',Path(source.path).name),'muted'),row(method,value),row(label('Output'),mode,label('Format'),fmt),row(label('Original size'),resolution,archive),note,(preview,1),row(preview_button,None,btn('Close / cancel preview',d.reject),save_button))
    changed()
    try:d.exec()
    finally:studio.bus.done.disconnect(enabled)
