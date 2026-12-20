"""Modern workspace assembled from Motion Studio's existing controls."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PySide6.QtCore import Qt,QSize,Signal,QObject
from PySide6.QtGui import QIcon,QPixmap,QImage
from PySide6.QtWidgets import *
from engine import fit
import cv2

class ThumbnailBus(QObject):
    ready=Signal(int,str,object)
    strip=Signal(str,object,object)

class Library(QListWidget):
    def __init__(self,studio):
        super().__init__();self.studio=studio;self.generation=0
        self.setObjectName('mediaLibrary');self.setWordWrap(True);self.setIconSize(QSize(192,108));self.setSpacing(6)
        self.setMinimumWidth(180);self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pool=ThreadPoolExecutor(max_workers=1);self.pending=[];self.cache={}
        self.bus=ThumbnailBus(self);self.bus.ready.connect(self.ready);self.bus.strip.connect(self.strip_ready)
        self.currentRowChanged.connect(self.select)
    def select(self,index):
        if index>=0 and not self.studio.busy and self.studio.src is not self.studio.sources[index]:self.studio.sourcechange(index)
    def populate(self,sources):
        self.generation+=1;generation=self.generation
        for f in self.pending:f.cancel()
        self.pending=[];self.cache={k:v for k,v in self.cache.items() if any(x.path==k for x in sources)};self.blockSignals(True);self.clear()
        for src in sources:
            title=getattr(src,'title',Path(src.path).name)
            item=QListWidgetItem(title);item.setToolTip(title+'\n'+src.path);item.setData(Qt.UserRole,src.path)
            # One vertical card with a thumbnail and wrapping original title.
            self.addItem(item)
            widget=QWidget();box=QVBoxLayout(widget);box.setContentsMargins(8,8,8,8);box.setSpacing(6)
            image=QLabel('Loading preview');image.setAlignment(Qt.AlignCenter);image.setFixedHeight(104);image.setObjectName('screen')
            text=QLabel(title);text.setTextFormat(Qt.PlainText);text.setWordWrap(True);text.setToolTip(title);text.setMinimumHeight(36)
            text.setAttribute(Qt.WA_TransparentForMouseEvents);image.setAttribute(Qt.WA_TransparentForMouseEvents);widget.setAttribute(Qt.WA_TransparentForMouseEvents)
            meta=QLabel(f'{src.wh[0]} × {src.wh[1]}   ·   {src.times[-1]:.1f}s');meta.setObjectName('muted')
            box.addWidget(image);box.addWidget(text);box.addWidget(meta)
            height=text.fontMetrics().boundingRect(0,0,158,2000,Qt.TextWordWrap,title).height()
            item.setSizeHint(QSize(192,148+max(36,height)));self.setItemWidget(item,widget);item.setText('')
            if src.path in self.cache:self.ready(generation,src.path,self.cache[src.path])
            else:
                def work(source=src):
                    try:
                        a=cv2.resize(fit(next(source.frames(0,0)),source.sar),(192,108))
                        im=QImage(a.tobytes(),192,108,QImage.Format_BGR888).copy()
                    except Exception:im=None
                    self.bus.ready.emit(generation,source.path,im)
                self.pending.append(self.pool.submit(work))
        self.blockSignals(False)
    def ready(self,generation,path,image):
        if generation!=self.generation:return
        if image is not None:self.cache[path]=image
        for i in range(self.count()):
            item=self.item(i)
            if item.data(Qt.UserRole)==path:
                label=self.itemWidget(item).findChildren(QLabel)[0]
                if image is not None:label.setPixmap(QPixmap.fromImage(image).scaled(184,104,Qt.KeepAspectRatio,Qt.SmoothTransformation))
                else:label.setText('Preview unavailable')
    def request_strip(self,source,view):
        if hasattr(self,'strip_future'):self.strip_future.cancel()
        def work():
            import numpy as np
            images=[]
            try:
                for i in np.linspace(0,source.n-1,min(16,source.n),dtype=int):
                    a=cv2.resize(fit(next(source.frames(int(i),int(i))),source.sar,view),(96,54))
                    images.append(QImage(a.tobytes(),96,54,QImage.Format_BGR888).copy())
                self.bus.strip.emit(source.path,view,images)
            except Exception:pass
        self.strip_future=self.pool.submit(work)
    def strip_ready(self,path,view,images):
        w=self.studio
        if not w.src or w.src.path!=path or w.view()!=view:return
        w.slider.thumbs=images;w.slider.setFixedHeight(84);w.zoomed(w.zoom.currentIndex());w.slider.update()
    def shutdown(self):
        self.generation+=1
        self.pool.shutdown(wait=False,cancel_futures=True)


def editor(w):
    from app import add,row,group,label,btn,card
    import frames
    page=w.pages[1]
    # Replace the page headings with a compact source header.
    for i in range(2):page.itemAt(i).widget().hide()
    w.editor_top=group(row(label('Source','muted'),(w.sourcebox,1),w.focus_mode))
    page.addWidget(w.editor_top)
    w.media_cards=Library(w)
    library=card(row(label('Media','k'),None,btn('+',w.pick)),w.media_cards,btn('YouTube / downloads',lambda:w.go(0)))
    library.setMinimumWidth(200);library.setMaximumWidth(290)
    central=QWidget();centre=QVBoxLayout(central);centre.setContentsMargins(0,0,0,0);centre.setSpacing(8)
    add(centre,(w.preview,1),row(w.play,btn('‹',lambda:w.step(-1)),btn('›',lambda:w.step(1)),w.stamp,None,label('Frame'),w.frame),row(w.loop,w.speed,w.audio,w.volume,None,w.png))
    w.inspector=QTabWidget();w.inspector.setMinimumWidth(256);w.inspector.setMaximumWidth(330)
    def tab(title):
        pane=QWidget();layout=QVBoxLayout(pane);layout.setSpacing(10);layout.setContentsMargins(12,12,12,12)
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.NoFrame);scroll.setWidget(pane)
        w.inspector.addTab(scroll,title);return layout
    clip=tab('Clip')
    w.editor_job=group(QVBoxLayout());job=w.editor_job.layout()
    job.setSpacing(6)
    range_menu=QPushButton('Range tools');menu=QMenu(range_menu);range_menu.setMenu(menu)
    for title,fn in [('Enter exact times',w.times_dialog),('Set start at playhead',lambda:w.mark(0)),('Set end at playhead',lambda:w.mark(1)),('Reset range',lambda:w.mark(2)),('Replace selected clip',w.replace_range)]:menu.addAction(title,fn)
    w.name.setPlaceholderText('Clip title');w.name.setToolTip('Clip title');w.mode.setToolTip('Output type');w.left.setToolTip('Character starting on the left')
    add(job,row(label('Start'),w.inbox),row(label('End'),w.outbox),w.range,range_menu,w.name,w.left,w.mode,row(w.flip,label('Crop'),w.crop))
    add(clip,w.editor_job,None)
    ai=tab('AI')
    add(ai,label('Project settings','k'),label('Segmentation model','muted'),w.editkind,label('Analysis size','muted'),w.editsize,w.editrepair,w.colourbox(),btn('CPU presets',w.preset),label('Queue a range to review, correct identities or refine anatomy.','muted'),btn('Open AI review',lambda:w.go(2)),None)
    for lab in ai.parentWidget().findChildren(QLabel):lab.setWordWrap(True)
    fr=tab('Frames')
    text=label('Save still images from your selected range. Choose an interval or total count, PNG or JPEG, and a folder or ZIP.','muted');text.setWordWrap(True)
    note=label('For silhouette frames, queue the clip and use Extract frames in AI review or Export.','muted');note.setWordWrap(True)
    add(fr,label('Frame extraction','k'),text,btn('Extract range frames',lambda:frames.open_dialog(w),'primary'),note,None)
    w.workspace_split=QSplitter(Qt.Horizontal);w.workspace_split.setChildrenCollapsible(False)
    inspector_panel=QWidget();right=QVBoxLayout(inspector_panel);right.setContentsMargins(0,0,0,0)
    right.addWidget(w.inspector,1);right.addWidget(btn('Add to queue',w.enqueue,'primary'))
    inspector_panel.setMinimumWidth(256);inspector_panel.setMaximumWidth(330)
    for widget in (library,central,inspector_panel):w.workspace_split.addWidget(widget)
    w.workspace_split.setStretchFactor(1,1);w.workspace_split.setSizes([220,650,280]);page.addWidget(w.workspace_split,1)
    w.editor_queue=group(row(label('Source timeline','k'),None,btn('Thumbnails',w.thumbnails),label('Zoom'),w.zoom))
    page.addWidget(w.editor_queue);page.addWidget(w.strip)
    w.queue_toggle=QToolButton();w.queue_toggle.setText('Selected clips · 0');w.queue_toggle.setCheckable(True);w.queue_toggle.setChecked(True);w.queue_toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon);w.queue_toggle.setArrowType(Qt.DownArrow)
    w.queue_cards=QListWidget();w.queue_cards.setFlow(QListView.LeftToRight);w.queue_cards.setFixedHeight(62);w.queue_cards.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded);w.queue_cards.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    w.queue_cards.itemDoubleClicked.connect(lambda item:(w.queue.selectRow(w.queue_cards.row(item)),w.copyrange()))
    w.queue_cards.currentRowChanged.connect(lambda i:w.queue.selectRow(i) if i>=0 else None)
    w.queue_toggle.toggled.connect(w.queue_cards.setVisible)
    w.queue_toggle.toggled.connect(lambda on:w.queue_toggle.setArrowType(Qt.DownArrow if on else Qt.RightArrow))
    page.addLayout(row(w.queue_toggle,None,w.threshold,btn('Split at cuts',w.split),btn('View queue',lambda:w.go(3))))
    page.addWidget(w.queue_cards)
    w.focus_mode.toggled.connect(library.setHidden);w.focus_mode.toggled.connect(inspector_panel.setHidden)
    w.focus_mode.toggled.connect(w.editor_job.setHidden);w.focus_mode.toggled.connect(w.editor_queue.setHidden)
    w.focus_mode.toggled.connect(lambda on:w.queue_cards.setVisible(not on and w.queue_toggle.isChecked()))


def refresh_queue(w):
    w.queue_cards.blockSignals(True);w.queue_cards.clear()
    for i,j in enumerate(w.jobs):
        item=QListWidgetItem(f"{i+1:02}   {j['name']}\n{j['hi']-j['lo']+1} frames · {j['mode']}")
        item.setSizeHint(QSize(240,42));item.setToolTip(j['name']);w.queue_cards.addItem(item)
    w.queue_cards.setCurrentRow(w.queue.currentRow());w.queue_cards.blockSignals(False)
    w.queue_toggle.setText(f'Selected clips · {len(w.jobs)}')
