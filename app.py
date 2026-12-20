import sys,os
from pathlib import Path
if os.name=='nt':
    tools=Path(os.environ.get('MOTION_TOOLS',Path(__file__).resolve().parent/'.tools'))
    sys.path.append(str(tools/'Lib'/'site-packages'))
    os.environ['PATH']=str(tools/'Scripts')+os.pathsep+os.environ['PATH']
    os.environ.setdefault('QT_ENABLE_HIGHDPI_SCALING','1')
if os.name=="nt":import torch
from PySide6.QtWidgets import *
from PySide6.QtCore import QSize,QRect,QSettings,Qt,QTimer,Signal,QObject,QUrl
from PySide6.QtGui import QIcon,QPainter,QPen,QPixmap,QImage,QDesktopServices,QColor
from media import *
from engine import Clip,load,fit
from review import Review,spin
from preview import Artwork,Scrubber,start_player,present
from copy import deepcopy
import threading,traceback,datetime

STYLE="""
QTabWidget::pane{border:1px solid #303640;background:#1a1e25;border-radius:8px}
QTabBar::tab{background:#1a1e25;padding:10px 14px;color:#9daabd}
QTabBar::tab:selected{color:#91c9ff;border-bottom:2px solid #91c9ff}
QListWidget{background:#171a20;border:0;border-radius:8px;outline:none}
QListWidget::item{border:1px solid #303640;border-radius:6px;padding:4px}
QListWidget::item:selected{border:1px solid #91c9ff;background:#243647}
QToolButton{padding:6px;border:0;background:transparent;color:#c5d1e1}
QSplitter::handle{background:#111318;width:8px}
QScrollBar:vertical{width:10px;background:#171a20}
QScrollBar::handle:vertical{background:#414a57;min-height:30px;border-radius:4px}
QScrollBar:horizontal{height:12px;background:#171a20}
QScrollBar::handle:horizontal{background:#414a57;min-width:30px}

QWidget{font: 14px 'Segoe UI';color:#edf2f6;background:#111318}
QFrame#rail{background:#171a20;border-right:1px solid #2a3445}
QFrame#card{background:#1a1e25;border:1px solid #303640;border-radius:10px}
QLabel{background:transparent;border:0}
QLabel#brand{font-size:19px;font-weight:700}
QLabel#h{font-size:24px;font-weight:700}
QLabel#k{font-size:12px;font-weight:700;color:#91c9ff;letter-spacing:1px}
QLabel#muted{color:#aab8cd;font-size:13px}
QLabel#screen{background:#080a0f;border-radius:6px;color:#93a5bb}
QPushButton,QComboBox,QSpinBox,QLineEdit{padding:7px 11px;border-radius:6px;border:1px solid #364358;background:#252b34}
QComboBox,QLineEdit,QSpinBox{background:#11151b;selection-background-color:#334f69}
QLineEdit:focus,QComboBox:focus,QSpinBox:focus{border:1px solid #91c9ff}
QPushButton:hover{background:#343e4c}
QPushButton:disabled{color:#78869c;background:#232939}
QPushButton#primary{background:#91c9ff;color:#102338;font-weight:700;border:1px solid #91c9ff}
QPushButton#primary:hover{background:#b6dbff}
QPushButton#nav{padding:13px 9px;border:0;background:transparent;text-align:left;color:#c5d1e1;font-size:15px}
QPushButton#nav:checked{color:#91c9ff;background:#243647;font-weight:700}
QPushButton#nav:hover{background:#2c3849}
QPushButton#danger{color:#ffb5a4}
QTableWidget{background:#171d27;border:1px solid #303640;border-radius:6px;selection-background-color:#254b54;selection-color:white;outline:none}
QHeaderView::section{background:#222b39;color:#bccadd;border:0;text-align:left;padding:7px;font-size:12px}
QSlider::groove:horizontal{height:6px;background:#37455c;border-radius:3px}
QSlider::sub-page:horizontal{background:#91c9ff;border-radius:3px}
QSlider::handle:horizontal{background:#d3e8ff;width:14px;margin:-5px 0;border-radius:7px}
QProgressBar{border:0;background:#344053;border-radius:3px;max-height:6px}
QProgressBar::chunk{background:#91c9ff}
QCheckBox{background:transparent}
QToolTip{background:#293849;color:white}
"""
MODES=['AI silhouettes','Original','Both']
def label(text,kind=''):
    w=QLabel(text);w.setTextFormat(Qt.PlainText);w.setObjectName(kind);return w
def btn(text,fn,style=''):
    w=QPushButton(text);w.setObjectName(style);w.setCursor(Qt.PointingHandCursor);w.clicked.connect(lambda checked=False:fn());return w
def combo(items):
    w=QComboBox();w.addItems(items);return w
def add(box,*items):
    for w in items:
        if w is None:box.addStretch()
        elif isinstance(w,QLayout):box.addLayout(w)
        elif isinstance(w,tuple):box.addWidget(*w)
        else:box.addWidget(w)
    return box
def row(*items):
    r=QHBoxLayout();r.setSpacing(9);return add(r,*items)
def group(layout):
    widget=QWidget()
    layout.setContentsMargins(0,0,0,0)
    widget.setLayout(layout)
    return widget

def card(*items):
    f=QFrame();f.setObjectName('card');l=QVBoxLayout(f);l.setContentsMargins(16,12,16,12);l.setSpacing(10);add(l,*items);return f
def table(head):
    t=QTableWidget(0,len(head));t.setHorizontalHeaderLabels(head);t.setShowGrid(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers);t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection);t.verticalHeader().hide();t.verticalHeader().setDefaultSectionSize(36)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents);t.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
    t.setMinimumHeight(80);return t
def fill(t,rows):
    t.setRowCount(len(rows))
    for i,values in enumerate(rows):
        for j,v in enumerate(values):
            it=QTableWidgetItem('  '+str(v)+'  ')
            if v in MODES:it.setForeground(QColor(['#9eedce','#95c8ff','#ffc387'][MODES.index(v)]))
            t.setItem(i,j,it)
def screen():
    w=label('Select footage to preview','screen');w.setAlignment(Qt.AlignCenter);w.setMinimumSize(100,100)
    w.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Expanding);return w
def show(w,im):
    im=im.convert('RGB')
    q=QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy()
    w.setPixmap(QPixmap.fromImage(q).scaled(w.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
def clock(t):
    n=round(t*1000);return f'{n//60000:02d}:{n//1000%60:02d}.{n%1000:03d}'
PALETTES={
    'White + grey on black':['#ffffff','#919191','#000000'],
    'Red + blue on black':['#ff5454','#489aff','#000000'],
    'Mint + amber on black':['#70e6bd','#ffc078','#000000'],
    'Black + grey on white':['#000000','#888888','#ffffff'],
    'White + black on green':['#ffffff','#000000','#00cc00']}
class TrimTimeline(QSlider):
    edgeMoved=Signal(int,int)
    released=Signal()
    def __init__(self,orientation):
        super().__init__(orientation)
        self.bounds=(0,0);self.drag=None;self.setFixedHeight(44);self.thumbs=[]
        self.setMouseTracking(True);self.setToolTip('Drag blue for start, amber for end. Scrub the lower track to preview.')
    def point(self,f):
        return round(13+(self.width()-26)*f/max(1,self.maximum()))
    def handles(self):
        a,b=map(self.point,self.bounds)
        return ((a,11),(b,32)) if b-a<26 else ((a,12),(b,12))
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        if self.thumbs:
            count=max(len(self.thumbs),round((self.width()-26)/76))
            width=(self.width()-26)/count
            for i in range(count):
                image=self.thumbs[min(len(self.thumbs)-1,i*len(self.thumbs)//count)]
                p.drawImage(QRect(13+round(i*width),44,round(width)+1,38),image)
        def line(x,y,u,v,c,w):
            p.setPen(QPen(QColor(c),w,Qt.SolidLine,Qt.RoundCap));p.drawLine(x,y,u,v)
        a,b=map(self.point,self.bounds)
        line(13,12,self.width()-13,12,'#39495f',6)
        line(a,12,b,12,'#a7c9c8',6)
        line(13,35,self.width()-13,35,'#344056',3)
        x=self.point(self.value())
        line(x,24,x,42,'#ffffff',3)
        line(max(4,x-4),25,min(self.width()-4,x+4),25,'#ffffff',3)
        for i,((x,y),c) in enumerate(zip(self.handles(),('#91c9ff','#f3bd70'))):
            if y!=12:line(x,12,x,y,c,2)
            p.setPen(QPen(QColor('#0b1219'),2));p.setBrush(QColor(c))
            radius=11 if self.drag==i else 10
            p.drawEllipse(x-radius,y-radius,2*radius,2*radius)
            line(x-2,y-3,x-2,y+3,'#1a2634',2);line(x+2,y-3,x+2,y+3,'#1a2634',2)
        p.end()
    def hit(self,pos):
        distances=[(pos.x()-x)**2+(pos.y()-y)**2 for x,y in self.handles()]
        return distances.index(min(distances)) if min(distances)<=144 else 2
    def mousePressEvent(self,e):
        if e.button()!=Qt.LeftButton:return
        self.sliderPressed.emit();self.drag=self.hit(e.position())
        self.origin=e.position().x()
        self.initial=self.bounds[self.drag] if self.drag<2 else self.value()
        self.move_to(e.position().x())
    def move_to(self,x):
        if self.drag==2:
            self.setValue(round((x-13)*self.maximum()/max(1,self.width()-26)))
        else:
            f=self.initial+round((x-self.origin)*self.maximum()/max(1,self.width()-26))
            self.edgeMoved.emit(self.drag,max(0,min(self.maximum(),f)))
        self.update()
    def mouseMoveEvent(self,e):
        if self.drag is not None:self.move_to(e.position().x())
        else:self.setCursor(Qt.SizeHorCursor if self.hit(e.position())<2 else Qt.PointingHandCursor)
    def mouseReleaseEvent(self,e):
        if self.drag is not None:
            self.move_to(e.position().x());self.drag=None;self.update();self.released.emit()

class Timeline(QSlider):
    bounds=None
    def paintEvent(self,event):
        super().paintEvent(event)
        if self.bounds is not None and self.maximum():
            p=QPainter(self)
            a,b=[round(7+(self.width()-14)*i/self.maximum()) for i in self.bounds]
            p.setPen(QPen(QColor('#ffc387'),2))
            p.drawLine(a,1,b,1)
            for x in [a,b]:p.drawLine(x,1,x,self.height()-1)
            p.end()
    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.sliderPressed.emit()
            self.setValue(round(self.maximum()*(event.position().x()-7)/max(1,self.width()-14)))
            self.setSliderDown(True)
        else:super().mousePressEvent(event)
    def mouseMoveEvent(self,event):
        if self.isSliderDown():self.setValue(round(self.maximum()*(event.position().x()-7)/max(1,self.width()-14)))
    def mouseReleaseEvent(self,event):
        self.setSliderDown(False)
class Bus(QObject):
    done=Signal(object,object)
    progress=Signal(int,int,str)

def project_slug(title):
    clean=safe(title)
    return '_'+clean if re.fullmatch(r'(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?',clean) else clean

class Studio(QWidget):
    def __init__(self):
        super().__init__()
        self.home=Path.home()/'Videos'/'Motion Studio'
        self.prefs=QSettings('Motion Studio','Motion Studio')
        self.title='Untitled project';self.characters=['Character 1','Character 2']
        self.resize(1360,820);self.setMinimumSize(1100,700)
        self.sources=[];self.jobs=[];self.src=None;self.clip=None;self.temp=None;self.model=None;self.loaded=None
        self.colours=['#ffffff','#919191','#000000'];self.busy=False;self.dirty=False;self.current=None
        self.iterator=None;self.nextframe=-1;self.stop=threading.Event();self.bus=Bus()
        self.bus.done.connect(self.finished);self.bus.progress.connect(self.progress)
        self.native=False;self.player=None;self.scrubber=Scrubber(self);self.timer=QTimer(self);self.timer.setTimerType(Qt.PreciseTimer);self.timer.timeout.connect(self.playstep)
        root=QVBoxLayout(self);root.setContentsMargins(12,10,12,10);root.setSpacing(10)
        rail=QFrame();rail.setObjectName('rail');self.rail=rail
        r=QHBoxLayout(rail);r.setContentsMargins(10,6,10,6);r.setSpacing(8)
        add(r,label('Motion Studio','brand'),label('4.2 beta 1','muted'))
        self.nav=[]
        for i,title in enumerate(['Import','Workspace','AI review','Export']):
            b=btn(title,lambda i=i:self.go(i),'nav');b.setCheckable(True);r.addWidget(b);self.nav.append(b)
        self.projectlabel=label('');self.projectlabel.setMaximumWidth(180)
        project=QPushButton('Project');menu=QMenu(project);project.setMenu(menu)
        for title,fn in [('Project settings',self.details),('New project',self.newproject),('Open project',self.openproject),('Save project',self.saveproject)]:menu.addAction(title,fn)
        add(r,None,self.projectlabel,project,btn('User guide',self.open_guide))
        panel=QWidget();main=QVBoxLayout(panel);main.setContentsMargins(0,0,0,0);main.setSpacing(10)
        self.stack=QStackedWidget();self.pages=[]
        for title,subtitle in [('Import footage','Choose a local video or download one YouTube video.'),('Edit clips','Drag either handle for a live preview. Space plays the selection. Arrow keys step through frames.'),('AI & review','Preview one queued clip. Model and colour settings apply to all AI exports.'),('Export queue','Select an output for each clip. Export one clip or run the whole queue.')]:
            page=QWidget();l=QVBoxLayout(page);l.setContentsMargins(0,0,0,0);l.setSpacing(10)
            add(l,label(title,'h'),label(subtitle,'muted'));self.pages.append(l);self.stack.addWidget(page)
        self.status=label('Ready','muted');self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);self.cancel=btn('Cancel',self.stop.set,'danger');self.cancel.hide()
        self.bar=QProgressBar();self.bar.setTextVisible(False);self.bar.setRange(0,100);self.bar.setValue(0)
        add(main,(self.stack,1),self.bar,row((self.status,1),self.cancel));add(root,rail,(panel,1))
        self.colourboxes=[];self.import_ui();self.ai_ui();self.edit_ui();self.swatches();self.export_ui();self.apply_names();self.go(0)
    def manager(self):
        from manager import Manager
        if not hasattr(self,'downloads'):self.downloads=Manager(self)
        elif self.url.text():self.downloads.urls.setPlainText(self.url.text())
        self.downloads.open()
    def import_ui(self):
        self.caption=label('','k');self.caption.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.url=QLineEdit();self.artwork=Artwork(self.url,self.caption);self.url.setPlaceholderText('Paste a permitted YouTube video link')
        self.folder=QLineEdit(str(self.home/'Projects'));self.folder.setReadOnly(True)
        self.downpath=QLineEdit(str(self.prefs.value('downloads',str(self.home/'Downloads'))));self.downpath.setReadOnly(True)
        self.downpath.setToolTip(self.downpath.text());self.downpath.setCursorPosition(0)
        self.projectroot=QLineEdit();self.projectroot.setReadOnly(True)
        # Compatibility with the download directory used by the original release.
        previous=Path.home()/'Videos'/'Still Unworthy'/'Downloads'
        self.previous=btn('Previous downloads',lambda:self.open_directory(previous))
        self.previous.setVisible(previous.is_dir())
        self.previous.setToolTip('Open the download folder used by version 3.0')
        self.library=table(['SOURCE','SIZE','LENGTH','FRAMES','AUDIO'])
        self.library.cellDoubleClicked.connect(lambda *_:self.go(1))
        online=QVBoxLayout()
        add(online,self.caption,row((self.url,1),btn('Download video',self.online,'primary'),btn('Manager',self.manager)))
        add(self.pages[0],card(row(label('LOCAL FILES','k'),label('MP4, MOV, MKV or WebM','muted'),None,btn('Add videos',self.pick,'primary'))),
            card(row(self.artwork,online),
                 row(label('Save to','muted'),(self.downpath,1),btn('Change',self.choose_downloads),btn('Open downloads folder',lambda:self.open_directory(self.downloads_path())))),
            row(label('SOURCE LIBRARY','k'),None,self.previous,btn('Show in folder',self.reveal),btn('Edit selected  >',lambda:self.go(1),'primary')),(self.library,1),
            row(label('Project folder'),(self.projectroot,1),btn('Change base',self.browse),btn('Open folder',self.openfolder)))
        self.projectroot.setText(str(self.exportdir().parent))
    def apply_names(self):
        self.setWindowTitle(self.title+'  |  Motion Studio')
        self.projectlabel.setText(self.projectlabel.fontMetrics().elidedText(self.title,Qt.ElideRight,146))
        self.projectlabel.setToolTip(self.title)
        for i,n in enumerate(self.characters):
            self.left.setItemText(i,n+' starts left');self.left.setItemData(i,n+' starts left',Qt.ToolTipRole)
            self.paints[i].setText(self.paints[i].fontMetrics().elidedText(n,Qt.ElideRight,90).replace('&','&&'))
            self.paints[i].setToolTip(n+' colour')
        self.left.setMinimumContentsLength(min(26,max(map(len,self.characters))+11))
        self.left.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    def newproject(self):
        self.pause()
        if self.safeleave():self.details(True)
    def details(self,new=False):
        self.pause()
        dlg=QDialog(self);dlg.setWindowTitle('New project' if new else 'Project settings')
        dlg.setMinimumWidth(450)
        layout=QVBoxLayout(dlg);layout.setSpacing(12)
        name=QLineEdit('' if new else self.title);name.setPlaceholderText('Project name');name.setMaxLength(56)
        names=[QLineEdit(f'Character {i+1}' if new else n) for i,n in enumerate(self.characters)]
        for field in names:field.setMaxLength(24)
        note=label('','muted')
        def accept():
            title=name.text().strip()
            chars=[n.text().strip() for n in names]
            if not title or not all(chars) or chars[0].casefold()==chars[1].casefold():
                note.setText('Enter a project name and two different character names.');return
            if new:
                self.reset_review();self.iterator=None;self.src=None;self.jobs=[];self.sources=[]
                self.libraryfill();self.colours=['#ffffff','#919191','#000000'];self.swatches()
                self.kind.setCurrentText('Medium');self.sizebox.setCurrentText('512');self.repair.setChecked(True)
                self.mode.setCurrentIndex(0);self.left.setCurrentIndex(0);self.name.setText('Clip 01')
                self.url.clear();self.folder.setText(str(self.home/'Projects'));self.go(0)
            self.title=title;self.characters=chars;self.apply_names();self.modified();self.refresh()
            self.status.setText('Project ready. Save project keeps your settings and clip list.')
            dlg.accept()
        add(layout,label('PROJECT NAME','k'),name,label('CHARACTERS','k'),
            row(label('First colour   '),names[0]),row(label('Second colour'),names[1]),
            label('These names appear in Edit clips and AI review.','muted'),note,
            row(None,btn('Cancel',dlg.reject),btn('Create project' if new else 'Apply changes',accept,'primary')))
        name.selectAll();name.setFocus();dlg.exec()
    def downloads_path(self):
        return Path(self.downpath.text())
    def choose_downloads(self):
        path=QFileDialog.getExistingDirectory(self,'Choose download location',self.downpath.text())
        if path:self.remember(path)
    def remember(self,path):
        path=str(Path(path).resolve())
        self.downpath.setText(path);self.downpath.setToolTip(path);self.downpath.setCursorPosition(0)
        self.prefs.setValue('downloads',path);self.prefs.sync()
        self.status.setText('Download location saved. Existing videos have not moved.')
    def open_directory(self,folder):
        try:
            folder.mkdir(exist_ok=True,parents=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder.resolve()))):self.message(str(folder))
        except OSError as e:self.message(e)
    def reveal(self):
        i=self.library.currentRow()
        if i<0:return self.message('Select a video in the source library first.')
        p=Path(self.sources[i].path)
        if not p.is_file():return self.message('The file has moved or is unavailable.\n'+str(p))
        if os.name=='nt':
            try:
                subprocess.Popen([str(Path(os.environ['SystemRoot'])/'explorer.exe'),'/select,',str(p)])
                return
            except OSError:pass
        self.open_directory(p.parent)
    def exportdir(self):
        return Path(self.folder.text())/project_slug(self.title)/'Exports'
    def times_dialog(self):
        self.pause()
        dlg=QDialog(self);dlg.setWindowTitle('Trim by time');dlg.setMinimumWidth(390)
        l=QVBoxLayout(dlg);s=self.src
        a=QLineEdit(clock(s.times[self.lo]));b=QLineEdit(clock(s.times[self.hi+1]))
        note=label('Enter minutes and seconds, for example 01:10.500.','muted')
        def parse(field):
            parts=field.text().strip().split(':')
            if len(parts)>3 or not re.fullmatch(r'(?:[0-9]+:){0,2}[0-9]+(?:\.[0-9]+)?',field.text().strip()):raise ValueError()
            if any(float(x)>=60 for x in parts[1:]):raise ValueError()
            return sum(float(x)*60**i for i,x in enumerate(reversed(parts)))
        def use():
            try:
                t,u=parse(a),parse(b)
                if not 0<=t<u<=s.times[-1]+.00051:raise ValueError()
                def nearest(x):
                    pos=bisect.bisect_left(s.times,x)
                    return min((max(0,pos-1),min(s.n,pos)),key=lambda j:abs(s.times[j]-x))
                lo,hi=nearest(t),nearest(u)-1
                if lo>hi:raise ValueError()
                self.lo,self.hi=lo,hi;self.slider.setValue(lo);self.display();dlg.accept()
            except (ValueError,OverflowError):note.setText('Use a valid range within '+clock(s.times[-1])+'.')
        add(l,label('Start'),a,label('Stop at this time'),b,note,label('Times snap to the nearest frame boundary.','muted'),row(None,btn('Cancel',dlg.reject),btn('Set range',use,'primary')))
        dlg.exec()
    def replace_range(self):
        i=self.queue.currentRow()
        if i<0:return self.message('Select a queued clip on the Export screen first.')
        j=self.jobs[i]
        if QMessageBox.question(self,'Update clip',f"Replace {j['name']} with the marked range? This resets swaps, tracking and corrections.")!=QMessageBox.Yes:return
        self.reset_review()
        j.clear()
        j.update(view=self.view(),source=self.sources.index(self.src),lo=self.lo,hi=self.hi,name=safe(self.name.text()),mode=self.mode.currentText(),swaps=[0] if self.left.currentIndex() else [],status='Ready')
        self.modified();self.refresh(i);self.go(3)
    def edit_ui(self):
        self.sourcebox=combo([]);self.sourcebox.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);self.sourcebox.activated.connect(self.sourcechange)
        self.preview=screen();self.slider=TrimTimeline(Qt.Horizontal);self.slider.valueChanged.connect(self.display)
        self.slider.edgeMoved.connect(self.drag_edge);self.slider.released.connect(self.display)
        self.inbox=self.readout('#91c9ff');self.outbox=self.readout('#f3bd70')
        self.editkind=combo(['Medium','Nano']);self.editsize=combo(['384','512','640','960','1280']);self.editsize.setCurrentIndex(1)
        self.editrepair=QCheckBox('Motion repair');self.editrepair.setChecked(True)
        for a,b in [(self.kind,self.editkind),(self.sizebox,self.editsize)]:
            a.currentIndexChanged.connect(b.setCurrentIndex);b.currentIndexChanged.connect(a.setCurrentIndex)
            b.activated.connect(self.setting)
        self.editrepair.toggled.connect(self.repair.setChecked);self.repair.toggled.connect(self.editrepair.setChecked)
        self.editrepair.clicked.connect(self.setting)
        self.frame=QSpinBox();self.frame.setRange(1,1);self.frame.setKeyboardTracking(False);self.frame.valueChanged.connect(self.frame_entered)
        self.play=btn('Play',self.toggle,'primary');self.play.setMinimumWidth(78);self.stamp=label('','muted')
        self.range=label('','k');self.name=QLineEdit('Clip 01');self.mode=combo(MODES)
        self.threshold=combo(['Normal','More cuts','Fewer cuts','Adaptive'])
        self.threshold.setToolTip('Adaptive uses PySceneDetect to compare changes with nearby motion.')
        self.left=combo(["First starts left","Second starts left"])
        self.slider.sliderPressed.connect(self.pause)
        self.strip=QScrollArea();self.strip.setFrameShape(QFrame.NoFrame)
        self.strip.setWidget(self.slider)
        self.strip.setWidgetResizable(True)
        self.strip.setFixedHeight(46)
        self.strip.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.zoom=combo(['1x','2x','4x','8x'])
        self.zoom.currentIndexChanged.connect(self.zoomed)
        self.loop=QCheckBox('Loop')
        self.audio=QCheckBox('Sound');self.audio.setChecked(True)
        self.volume=QSlider(Qt.Horizontal);self.volume.setRange(0,100);self.volume.setValue(85)
        self.volume.setFixedWidth(75);self.volume.setToolTip('Preview volume')
        self.volume.valueChanged.connect(lambda v:self.output.setVolume(v/100) if self.player else None)
        self.audio.toggled.connect(lambda on:self.output.setMuted(not on) if self.player else None)
        self.audio.setToolTip('Mute or unmute editor playback. Original exports keep the source audio.')
        self.frame.editingFinished.connect(self.pause)
        self.speed=combo(['0.25','0.5','1','1.5','2'])
        self.speed.setCurrentIndex(2)
        self.flip=QCheckBox('Flip')
        self.crop=spin(0,40,0)
        self.crop.setSuffix('%')
        self.crop.setToolTip('Centre crop per edge. Applies to both export types.')
        self.flip.toggled.connect(self.view_changed)
        self.crop.valueChanged.connect(self.view_changed)
        self.speed.currentIndexChanged.connect(self.pause)
        self.png=btn('PNG',self.snapshot)
        self.focus_mode=QCheckBox('Large preview')
        self.focus_mode.setToolTip('Hide clip settings while trimming. Clear to restore all controls.')
        import workspace_ui
        workspace_ui.editor(self)
    def ai_ui(self):
        self.choice=combo([]);self.choice.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);self.choice.activated.connect(self.reset_review)
        self.kind=combo(['Medium','Nano']);self.sizebox=combo(['384','512','640','960','1280']);self.sizebox.setCurrentIndex(1)
        self.repair=QCheckBox('Motion repair');self.repair.setChecked(True)
        for w in [self.kind,self.sizebox]:w.activated.connect(self.setting)
        self.repair.clicked.connect(self.setting)
        self.paints=[btn(t,lambda i=i:self.colour(i)) for i,t in enumerate(['First','Second','Background'])];self.swatches()
        for b in self.paints[:2]:b.setMaximumWidth(120)
        import anatomy
        self.inspect_view=combo(anatomy.VIEWS)
        self.inspect_view.currentIndexChanged.connect(self.reviewdraw)
        self.pose_data=None
        self.joints=QCheckBox('Joints')
        self.joints.setEnabled(False)
        self.joints.toggled.connect(self.reviewdraw)
        self.pose_export=btn('Save joints',self.save_joints)
        self.pose_export.setEnabled(False)
        self.before=screen();self.after=screen();self.reviewslider=Timeline(Qt.Horizontal);self.reviewslider.valueChanged.connect(self.reviewdraw);self.reviewslider.sliderPressed.connect(self.pause)
        self.rplay=btn('Play',self.toggle);self.note=label('Select a queued clip and run a test.','muted');self.note.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        add(self.pages[2],row(btn('CPU preset',self.preset),btn('Correct / report',self.correct),(self.choice,1),btn('Test 12 frames',lambda:self.analyse(12)),btn('Review full clip',lambda:self.analyse(0),'primary')),
            row(label('AI mode'),self.kind,label('Size'),self.sizebox,self.repair,None,self.colourbox(),*self.paints),
            row(btn('Anatomy',self.precision,'primary'),self.inspect_view,None,btn('RTMPose',self.estimate_joints),self.joints,self.pose_export,btn('AI PNG',self.snapshot),btn('Extract frames',lambda:self.extract_frames(True))),row((self.before,1),(self.after,1)),self.reviewslider,self.note,
            row(self.rplay,btn('<',lambda:self.step(-1)),btn('>',lambda:self.step(1)),btn('Next warning',lambda:self.warn(False)),btn('Next blank',lambda:self.warn(True)),btn('Swap from here',self.swap),btn('Clear swaps',lambda:self.swap(True)),None,btn('Export  >',lambda:self.go(3),'primary')))
    def export_ui(self):
        self.queue=table(['CLIP','FRAMES','LENGTH','OUTPUT','SWAPS','STATUS']);self.queue.currentCellChanged.connect(self.selected);self.queue.cellDoubleClicked.connect(lambda *_:self.copyrange())
        self.rename=QLineEdit();self.type=combo(MODES);self.summary=label('','muted');self.where=label('','muted')
        add(self.pages[3],row(self.summary,None,btn('Extract frames',lambda:self.extract_frames(True)),btn('Duplicate',self.duplicate),btn('Add clips',lambda:self.go(1))), (self.queue,1),
            card(row(label('Selected clip'),(self.rename,1),self.type,btn('Apply',self.updatejob)),
            row(btn('Review AI',self.reviewselected),btn('Copy range to editor',self.copyrange),btn('Remove',self.remove,'danger'),None,btn('Export selected',lambda:self.batch(False)))),
            row((self.where,1),btn('Change base',self.browse),btn('Open folder',self.openfolder)),
            row(label('Original keeps source audio. AI is silent 720p.','muted'),None,btn('Export all clips',lambda:self.batch(True),'primary')))
    def extract_frames(self,queued=False):
        import frames
        frames.open_dialog(self,queued)
    def modified(self,*_):self.dirty=True
    def message(self,text):QMessageBox.information(self,'Motion Studio',str(text))
    def go(self,i):
        self.pause()
        if i==1 and not self.sources:i=0;self.status.setText('Add a video first.')
        if i==2 and not self.jobs:
            self.status.setText('AI settings are available now. Add a clip in Edit clips to run a preview.')
        self.stack.setCurrentIndex(i)
        for j,b in enumerate(self.nav):b.setChecked(i==j)
        if i==1:
            index=max(0,self.library.currentRow())
            if self.src!=self.sources[index]:self.sourcechange(index)
            else:self.display()
        if i==2:self.reviewdraw()
        if i==3:self.refresh()
    def launch(self,text,work,callback):
        self.pause();self.busy=True;self.callback=callback;self.stop.clear()
        self.stack.setEnabled(False);self.rail.setEnabled(False);self.cancel.show()
        self.progress(0,0,text)
        def worker():
            try:self.bus.done.emit(work(),None)
            except Exception as e:
                if not isinstance(e,Stop):traceback.print_exc()
                self.bus.done.emit(None,e)
        threading.Thread(target=worker,daemon=True).start()
    def tick(self,n,total,msg):
        if self.stop.is_set():raise Stop()
        if not n or n==total or time.monotonic()-getattr(self,'updated',0)>.1:
            self.updated=time.monotonic();self.bus.progress.emit(n,total,msg)
    def progress(self,n,total,msg):
        self.bar.setRange(0,total);self.bar.setValue(n)
        self.status.setText(msg+(f'    •    {n} / {total}' if total else ''))
    def finished(self,result,error):
        self.busy=False;self.stack.setEnabled(True);self.rail.setEnabled(True);self.cancel.hide()
        self.progress(0 if error else 1,1,'Cancelled' if isinstance(error,Stop) else 'Stopped' if error else 'Ready')
        if error:
            if not isinstance(error,Stop):self.message(error)
            self.refresh()
        else:
            try:self.callback(result)
            except Exception as e:traceback.print_exc();self.message(e)
    def browse(self):
        p=QFileDialog.getExistingDirectory(self,'Choose the parent folder for projects',self.folder.text())
        if p:self.folder.setText(p);self.modified();self.refresh()
    def open_guide(self):
        self.pause()
        path=Path(__file__).resolve().with_name('Motion_Studio_Guide.pdf')
        if not path.is_file() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.message('Open Motion_Studio_Guide.pdf from the extracted application folder.')
    def openfolder(self):
        self.open_directory(self.exportdir().parent)
    def pick(self):
        files=QFileDialog.getOpenFileNames(self,'Choose footage','','Video (*.mp4 *.mov *.mkv *.webm)')[0]
        if files:self.launch('Indexing footage',lambda:[Source(p) for p in files],self.imported)
    def online(self):
        try:url=video_url(self.url.text())
        except ValueError as e:return self.message(e)
        folder=self.downpath.text()
        self.launch('Starting YouTube download',lambda:[Source(download(url,folder,self.tick))],self.downloaded)
    def downloaded(self,files):
        self.imported(files)
        self.status.setText('Saved to '+str(Path(files[0].path).parent)+'    /    Show in folder selects the file.')
    def imported(self,files):
        for s in files:
            if not any(x.path==s.path for x in self.sources):self.sources.append(s)
        self.modified();self.libraryfill()
        self.library.selectRow(next(i for i,s in enumerate(self.sources) if s.path==files[0].path))
        self.status.setText('Video ready. Select Edit clips to mark the range.')
    def libraryfill(self):
        fill(self.library,[(getattr(s,'title',Path(s.path).name),f'{s.wh[0]} × {s.wh[1]}',clock(s.times[-1]),s.n,'Yes' if s.audio else 'No') for s in self.sources])
        for i,src in enumerate(self.sources):self.library.item(i,0).setToolTip(src.path)
        self.sourcebox.clear();self.sourcebox.addItems([getattr(s,"title",Path(s.path).name) for s in self.sources])
        self.media_cards.populate(self.sources)
        if self.sources:self.library.selectRow(0)
    def sourcechange(self,i):
        self.focus_mode.setChecked(False)
        self.pause();self.src=None;self.library.selectRow(i);self.sourcebox.setCurrentIndex(i)
        self.crop.setValue(0);self.flip.setChecked(False);self.view_changed();self.src=self.sources[i]
        self.media_cards.blockSignals(True);self.media_cards.setCurrentRow(i);self.media_cards.blockSignals(False)
        self.audio.setEnabled(self.src.audio);self.volume.setEnabled(self.src.audio)
        self.audio.setText('Sound' if self.src.audio else 'Silent source')
        self.iterator=None;self.nextframe=-1;self.lo=0;self.hi=self.src.n-1
        self.status.setText(f'{self.src.wh[0]} × {self.src.wh[1]}   /   {float(self.src.rate):.2f} fps   /   {clock(self.src.times[-1])}   /   '+('Audio track' if self.src.audio else 'No audio track'))
        self.slider.setRange(0,self.hi);self.frame.setRange(1,self.hi+1);self.slider.setValue(0);self.display()
        self.media_cards.request_strip(self.src,self.view())
    def readout(self,colour):
        w=QLineEdit('00:00.000');w.setReadOnly(True);w.setAlignment(Qt.AlignCenter)
        w.setFixedWidth(110);w.setStyleSheet('color:'+colour+';border:1px solid '+colour+';font-weight:bold;padding:6px 2px')
        w.setToolTip('Click Enter times for precise text entry.')
        return w
    def drag_edge(self,edge,f):
        if edge==0:self.lo=min(f,self.hi);idx=self.lo
        else:self.hi=max(f,self.lo);idx=self.hi
        self.slider.setValue(idx);self.update_clock()
    def update_clock(self):
        s=self.src
        if not s:return
        self.slider.bounds=(self.lo,self.hi);self.slider.update()
        self.inbox.setText(clock(s.times[self.lo]));self.outbox.setText(clock(s.times[self.hi+1]))
        self.range.setText(f'{self.hi-self.lo+1} frames    /    {s.times[self.hi+1]-s.times[self.lo]:.3f} s')
    def colourbox(self):
        b=QPushButton('Colours');b.setMinimumWidth(154)
        menu=QMenu(b);b.setMenu(menu)
        menu.setStyleSheet('QMenu{background:#1c2736;border:1px solid #516073;padding:6px} QMenu::item{padding:7px 24px 7px 28px} QMenu::item:selected{background:#325651} QMenu::separator{height:1px;background:#43556a;margin:6px}')
        menu.aboutToShow.connect(lambda:self.palette_menu(menu))
        self.colourboxes.append(b);return b
    def colouricon(self,colours):
        pix=QPixmap(48,16);pix.fill(Qt.transparent);p=QPainter(pix)
        for i,c in enumerate(colours):p.fillRect(i*16,0,16,16,QColor(c))
        p.end();return QIcon(pix)
    def palette_menu(self,menu):
        self.pause();menu.clear()
        for name,preset in PALETTES.items():
            entry=menu.addAction(self.colouricon(preset),name)
            entry.triggered.connect(lambda checked=False,cols=preset:self.use_palette(cols))
        menu.addSeparator()
        menu.addAction('Swap character colours',lambda:self.use_palette([self.colours[1],self.colours[0],self.colours[2]]))
        menu.addSeparator()
        for i,name in enumerate(self.characters+['Background']):
            entry=menu.addAction(self.colouricon([self.colours[i]]*3),'Custom • '+name.replace('&','&&')+'…')
            entry.triggered.connect(lambda checked=False,k=i:self.colour(k))
    def use_palette(self,colours):
        self.colours=list(colours);self.swatches();self.modified()
        if self.clip:self.clip.colours=self.colours;self.reviewdraw()
    def frame_entered(self,n):
        if self.slider.value()!=n-1:
            self.pause()
            self.slider.setValue(n-1)
    def display(self,*args):
        if self.src is None:return
        i=self.slider.value();self.frame.setValue(i+1);s=self.src
        self.stamp.setText(clock(s.times[i]))
        self.update_clock()
        if self.native:return
        if self.slider.drag is not None:
            self.scrubber.request()
            return
        self.scrubber.cancel()
        self.picture_cache=None
        try:
            if self.iterator is None or i<self.nextframe or i-self.nextframe>10:
                self.iterator=s.frames(i,s.n-1);self.nextframe=i
            while self.nextframe<=i:
                frame=next(self.iterator);self.nextframe+=1
            img=self.picture(frame)
            self.picture_cache=img
            show(self.preview,img)
        except Exception as e:self.pause();self.status.setText(str(e));self.iterator=None
    def picture(self,frame):
        return Image.fromarray(fit(frame,self.src.sar,self.view())[:,:,::-1])
    def view(self):
        return [self.crop.value(),self.flip.isChecked()]
    def view_changed(self,*_):
        self.pause()
        self.slider.thumbs=[];self.slider.setFixedHeight(44);self.strip.setFixedHeight(46 if self.zoom.currentIndex()==0 else 66)
        self.display()
        if self.src:self.media_cards.request_strip(self.src,self.view())
    def zoomed(self,i):
        self.strip.setFixedHeight(self.slider.height()+(2 if i==0 else 22))
        self.slider.setMinimumWidth(0 if i==0 else self.strip.viewport().width()*2**i)
        QTimer.singleShot(0,lambda:self.strip.ensureVisible(self.slider.point(self.slider.value()),12))
    def thumbnails(self):
        src=self.src;view=self.view()
        def work():
            images=[]
            for i in np.linspace(0,src.n-1,min(24,src.n),dtype=int):
                self.tick(len(images),min(24,src.n),'Reading thumbnails')
                a=cv2.resize(fit(next(src.frames(int(i),int(i))),src.sar,view),(96,54))
                images.append(QImage(a.tobytes(),96,54,QImage.Format_BGR888).copy())
            return images
        def done(images):
            self.slider.thumbs=images;self.slider.setFixedHeight(84);self.strip.setFixedHeight(86 if self.zoom.currentIndex()==0 else 106);self.slider.update()
        self.launch('Thumbnails',work,done)
    def snapshot(self):
        self.pause()
        if self.stack.currentIndex()==2:
            if not self.clip:return self.message('Run a preview first.')
            im=self.clip.render(self.reviewslider.value())
        else:
            self.display()
            im=self.picture_cache
            if im is None:return
        path=QFileDialog.getSaveFileName(self,'Save 720p frame','frame.png','PNG (*.png)')[0]
        if path:
            try:
                if not path.lower().endswith('.png'):path+='.png'
                with open(path,'xb') as stream:im.save(stream,'PNG')
            except OSError as exc:self.message(exc)
    def duplicate(self):
        i=self.queue.currentRow()
        if i<0:return
        j=deepcopy(self.jobs[i]);j.update(name=safe(j['name']+' copy'),status='Ready')
        self.jobs.append(j);self.modified();self.refresh(len(self.jobs)-1)
    def preset(self):
        options=['Fast test (Nano 384)','Balanced (Nano 512)','Detail (Medium 512)','Fine detail (Medium 640)']
        name,ok=QInputDialog.getItem(self,'CPU presets','Project model and size',options,1,False)
        if ok:
            index=options.index(name)
            self.kind.setCurrentIndex(int(index<2))
            self.sizebox.setCurrentIndex([0,1,1,2][index])
            self.repair.setChecked(True)
            self.setting()
    def correct(self):
        self.pause()
        if not self.clip:return self.message('Run Test 12 frames or Review full clip first.')
        Review(self).exec()
    def mark(self,which):
        self.pause();i=self.slider.value()
        if which==0:self.lo=i;self.hi=max(i,self.hi)
        elif which==1:self.hi=i;self.lo=min(self.lo,i)
        else:self.lo,self.hi=0,self.src.n-1
        self.display()
    def pause(self):
        self.native=False
        if self.player:self.player.pause()
        self.timer.stop();self.play.setText('Play');self.rplay.setText('Play')
    def control(self):return self.slider if self.stack.currentIndex()==1 else self.reviewslider
    def step(self,n):
        self.pause();r=self.control();r.setValue(r.value()+n)
    def toggle(self):
        if self.timer.isActive():return self.pause()
        r=self.control()
        if r is self.slider:
            self.playtimes=self.src.times;lo,self.playend=self.lo,self.hi;b=self.play
        elif self.clip:
            self.playtimes=[float(t*self.clip.base) for t in self.clip.times];lo,self.playend=0,self.clip.last;b=self.rplay
        else:return
        if not lo<=r.value()<self.playend:r.setValue(lo)
        self.playlo=lo
        self.factor=float(self.speed.currentText())
        self.until=self.playtimes[self.playend+1] if r is self.slider else float(self.clip.end*self.clip.base)
        self.started=time.monotonic()-self.playtimes[r.value()]/self.factor
        self.requested_at=time.monotonic()
        self.received=False
        b.setText('Pause');self.timer.start(12)
        if r is self.slider:
            try:start_player(self,r.value())
            except Exception as exc:self.native_error(str(exc))
    def native_error(self,*args):
        if not self.timer.isActive() or self.control() is not self.slider:return
        self.native=False
        if self.player:self.player.pause()
        self.started=time.monotonic()-self.playtimes[self.slider.value()]/self.factor
        self.status.setText('Using silent fallback. Check multimedia setup. '+str(args[-1] if args else ''))
    def begin_native(self):
        if not self.native or not self.waiting_media:return
        self.waiting_media=False
        self.player.setPlaybackRate(self.factor)
        self.player.setPosition(self.start_ms)
        self.player.play()
    def native_status(self,status):
        if self.native and status==self.player.MediaStatus.LoadedMedia:self.begin_native()
        if self.native and status==self.player.MediaStatus.EndOfMedia:
            QTimer.singleShot(0,self.end_native)
    def end_native(self):
        if self.native and self.player.mediaStatus()==self.player.MediaStatus.EndOfMedia:self.finish_play()
    def native_frame(self,frame):
        if not self.native or self.waiting_media or not frame.isValid():return
        if frame.startTime()>=0 and frame.startTime()/1000000>=self.until:return
        image=frame.toImage()
        if image.isNull():return
        self.received=True
        self.last_image=time.monotonic()
        crop,flip=self.view()
        if crop:
            x=image.width()*crop//100;y=image.height()*crop//100
            image=image.copy(x,y,image.width()-2*x,image.height()-2*y)
        if flip:image=image.mirrored(True,False)
        present(self,image)
    def playstep(self):
        if self.native:
            t=self.player.position()/1000
            stalled=time.monotonic()-(self.last_image if self.received else self.requested_at)
            if stalled>3 or time.monotonic()-self.started>self.until/self.factor+3:
                self.native_error('Playback stalled')
                return
            if not self.received:return
        else:t=(time.monotonic()-self.started)*self.factor
        self.control().setValue(max(self.playlo,min(self.playend,bisect.bisect_right(self.playtimes,t)-1)))
        if t>=self.until:self.finish_play()
    def finish_play(self):
        self.pause()
        self.control().setValue(self.playend)
        if self.loop.isChecked():
            self.control().setValue(self.playlo)
            self.toggle()
        elif self.control() is self.slider:self.display()
    def enqueue(self):self.addranges([(self.lo,self.hi)])
    def addranges(self,ranges):
        self.pause();start=len(self.jobs)
        for k,(a,b) in enumerate(ranges,1):
            name=safe(self.name.text())+(f' {k:02}' if len(ranges)>1 else '')
            self.jobs.append(dict(flow='DIS',view=self.view(),source=self.sources.index(self.src),lo=a,hi=b,name=name,mode=self.mode.currentText(),swaps=[0] if self.left.currentIndex() else [],status='Ready'))
        self.name.setText(f'Clip {len(self.jobs)+1:02}');self.modified();self.refresh(start)
        self.status.setText(f'Added {len(ranges)} to the queue.    •    {len(self.jobs)} clips total')
    def split(self):
        a,b,s=self.lo,self.hi,self.src;threshold=[33,22,46,'adaptive'][self.threshold.currentIndex()]
        self.launch('Detecting camera cuts',lambda:s.detect_cuts(a,b,threshold,self.tick),self.addranges)
    def refresh(self,index=None):
        i=max(0,self.queue.currentRow()) if index is None else index
        old=self.choice.currentIndex()
        names=[f"{k+1:02}   {j['name']}" for k,j in enumerate(self.jobs)]
        self.choice.clear();self.choice.addItems(names)
        self.choice.setCurrentIndex(min(len(names)-1,max(0,old if index is None else i)))
        if self.clip and (not self.jobs or self.current is not self.jobs[self.choice.currentIndex()]):self.reset_review()
        self.queue.blockSignals(True)
        fill(self.queue,[(n,f"{j['lo']+1} to {j['hi']+1}",clock(self.sources[j['source']].times[j['hi']+1]-self.sources[j['source']].times[j['lo']]),j['mode'],len(j['swaps']),j['status']) for n,j in zip(names,self.jobs)])
        for k,j in enumerate(self.jobs):self.queue.item(k,0).setToolTip(self.sources[j['source']].path)
        if names:self.queue.selectRow(min(i,len(names)-1))
        self.queue.blockSignals(False);self.selected()
        import workspace_ui
        workspace_ui.refresh_queue(self)
        count=sum(j['hi']-j['lo']+1 for j in self.jobs if j['mode']!='Original')
        self.summary.setText(f'{len(names)} clips    /    {count} AI frames    /    {self.kind.currentText()} at {self.sizebox.currentText()}')
        self.where.setText('Folder   '+str(self.exportdir())[-50:])
        self.projectroot.setText(str(self.exportdir().parent));self.projectroot.setToolTip(self.projectroot.text())
    def selected(self,*args):
        i=self.queue.currentRow()
        if 0<=i<len(self.jobs):
            j=self.jobs[i];self.rename.setText(j['name']);self.type.setCurrentText(j['mode'])
        else:self.rename.clear()
    def updatejob(self):
        i=self.queue.currentRow()
        if i<0:return
        self.jobs[i].update(name=safe(self.rename.text()),mode=self.type.currentText(),status='Ready');self.modified();self.refresh(i)
    def remove(self):
        i=self.queue.currentRow()
        if i>=0:self.jobs.pop(i);self.modified();self.refresh(i)
    def reviewselected(self):
        i=self.queue.currentRow()
        if i<0:return
        self.choice.setCurrentIndex(i)
        if self.current is not self.jobs[i]:self.reset_review()
        self.go(2)
    def copyrange(self):
        i=self.queue.currentRow()
        if i<0:return
        j=self.jobs[i];self.library.selectRow(j['source']);self.go(1)
        crop,flip=j.get('view',[0,False])
        self.crop.setValue(crop);self.flip.setChecked(flip)
        self.lo,self.hi=j['lo'],j['hi'];self.slider.setValue(self.lo);self.display()
        self.name.setText(j['name']);self.mode.setCurrentText(j['mode']);self.left.setCurrentIndex(int(0 in j['swaps']))
        self.status.setText('Range copied. Replace selected clip updates the existing row. Add to queue creates a copy.')
    def precision(self):
        import precision
        precision.settings(self)
    def clear_pose(self):
        self.pose_data=None
        self.joints.setChecked(False)
        self.joints.setEnabled(False)
        self.pose_export.setEnabled(False)
    def estimate_joints(self):
        import pose
        if not self.clip:return self.message('Run Test 12 frames or Review full clip first.')
        self.pause()
        if not pose.PATH.exists() and QMessageBox.question(self,'Optional model',
            'Download RTMPose-M (54 MB) from a pinned GitHub mirror? The file is checked locally. Your footage stays on this computer.')!=QMessageBox.Yes:return
        clip,job=self.clip,self.current
        def done(data):
            self.pose_data=data
            self.joints.setEnabled(True)
            self.pose_export.setEnabled(True)
            self.joints.setChecked(True)
            self.reviewdraw()
            self.status.setText('RTMPose overlay is for review. Choose the export style in Anatomy.')
        self.launch('Loading ONNX Runtime',lambda:pose.analyse(self.sources[job['source']],job,clip,self.tick),done)
    def save_joints(self):
        if self.pose_data is None:return
        path=QFileDialog.getSaveFileName(self,'Save preview joints','joints.json','JSON (*.json)')[0]
        if path:
            try:
                with open(path,'x',encoding='utf8') as out:json.dump(self.pose_data,out)
            except OSError as exc:self.message(exc)
    def reset_review(self,*args):
        self.clear_pose()
        self.pause();self.clip=None;self.current=None
        if self.temp:self.temp.cleanup();self.temp=None
        self.reviewslider.setRange(0,0);self.before.setText('Original');self.after.setText('Run a test to preview')
        self.note.setText('Review one clip before exporting.')
    def setting(self,*_):
        self.modified();self.reset_review()
        for j in self.jobs:j['status']='Ready'
    def swatches(self):
        for button in self.colourboxes:
            button.setIcon(self.colouricon(self.colours));button.setIconSize(QSize(39,13))
            button.setToolTip('Colour presets and custom colours for all AI clips')
        for b,c in zip(self.paints,self.colours):
            ink='#12161c' if QColor(c).lightness()>120 else '#ffffff'
            b.setStyleSheet(f'background:{c};color:{ink};border:1px solid #607087')
    def colour(self,i):
        self.pause();c=QColorDialog.getColor(QColor(self.colours[i]),self)
        if not c.isValid() or c.name()==self.colours[i]:return
        if c.name() in self.colours:return self.message('Choose three different colours.')
        self.colours[i]=c.name();self.swatches();self.modified()
        if self.clip:self.clip.colours=self.colours;self.reviewdraw()
    def settings(self):return self.kind.currentText(),int(self.sizebox.currentText()),self.repair.isChecked(),list(self.colours)
    def compute(self,j,d,limit,settings,tick):
        kind,size,repair,colours=settings
        if self.loaded!=kind:self.model=load(kind);self.loaded=kind
        src=self.sources[j['source']];clip=Clip(src.path,d);clip.options=j;clip.colours=colours;clip.repair=repair;clip.swaps=set(j['swaps'])
        clip.analyse(self.model,size,src,j['lo'],min(j['hi'],j['lo']+limit-1) if limit else j['hi'],tick)
        return clip
    def analyse(self,limit):
        if not self.jobs:return self.message('Add a clip to the queue in Edit clips first.')
        self.reset_review();self.current=self.jobs[self.choice.currentIndex()]
        self.temp=tempfile.TemporaryDirectory();settings=self.settings()
        self.launch('Preparing the model',lambda:self.compute(self.current,self.temp.name,limit,settings,self.tick),self.reviewready)
    def reviewready(self,c):
        self.clip=c;self.reviewslider.setRange(0,c.last);self.inspect_view.setCurrentIndex(0);self.reviewslider.setValue(0);self.reviewdraw()
        self.status.setText(f'{len(c.times)} frames    /    {c.speed:.2f} fps    /    {len(c.flags)} flagged    /    Estimated full clip {round((self.current["hi"]-self.current["lo"]+1)/c.speed)} s')
    def reviewdraw(self,*_):
        if not self.clip:return
        c=self.clip;i=self.reviewslider.value()
        if self.inspect_view.currentText() in ('Hand detail','Foot detail','Difference','Split screen','Original','Transparent overlay'):
            show(self.before,c.original(i))
        else:
            with Image.open(c.folder/f'{i}.jpg') as im:show(self.before,im)
        import anatomy
        img=anatomy.preview(c,i,self.inspect_view.currentText())
        if self.pose_data and self.joints.isChecked() and self.inspect_view.currentText() not in ("Hand detail","Foot detail","Split screen"):
            import pose
            img=pose.overlay(img,self.pose_data['frames'][i])
        show(self.after,img)
        self.note.setToolTip(c.flags.get(i,''))
        self.note.setText(f"Source frame {self.current['lo']+i+1}    /    Preview {i+1} of {len(c.times)}    /    {len(c.swaps)} swaps    "+('• Marker here    ' if i in c.swaps else '')+c.flags.get(i,''))
    def swap(self,clear=False):
        self.pause()
        if not self.clip:return
        if clear:self.clip.swaps.clear()
        else:self.clip.swaps.symmetric_difference_update([self.reviewslider.value()])
        self.current.update(swaps=sorted(self.clip.swaps),status='Ready');self.modified();self.reviewdraw()
    def warn(self,blank):
        self.pause()
        if not self.clip:return
        d=self.clip.flags
        flags=[i for i,v in d.items() if (v.startswith('0 of') if blank else v!=d.get(i-1))]
        if flags:self.reviewslider.setValue(next((i for i in flags if i>self.reviewslider.value()),flags[0]))
        else:self.status.setText('No matching warnings.')
    def batch(self,allclips):
        if not self.jobs:return self.message('Add at least one clip in Edit clips.')
        if self.queue.currentRow()<0:return
        if self.rename.text()!=self.jobs[self.queue.currentRow()]['name'] or self.type.currentText()!=self.jobs[self.queue.currentRow()]['mode']:self.updatejob()
        chosen=list(range(len(self.jobs))) if allclips else [self.queue.currentRow()]
        root=self.exportdir()/(datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid4().hex[:4])
        settings=self.settings()
        def runbatch():
            root.mkdir(parents=True,exist_ok=False)
            errors=[]
            for pos,i in enumerate(chosen):
                j=self.jobs[i];s=self.sources[j['source']]
                prefix=f'{i+1:02}_{safe(j["name"])}'
                def tick(n,total,msg):
                    self.tick(n,total,f'{pos+1}/{len(chosen)}  •  {prefix[:22]}  •  {msg}')
                try:
                    tick(0,0,'Starting')
                    if j['mode']!='AI silhouettes':
                        out=root/'Originals';out.mkdir(exist_ok=True)
                        original(s,j['lo'],j['hi'],out/(prefix+'.mp4'),tick,j.get('view'))
                    if j['mode']!='Original':
                        out=root/'Silhouettes';out.mkdir(exist_ok=True)
                        with tempfile.TemporaryDirectory() as d:
                            if self.current is j and self.clip and len(self.clip.times)==j['hi']-j['lo']+1:c=self.clip
                            else:c=self.compute(j,d,0,settings,tick)
                            c.export(out/(prefix+'_720p.mp4'),lambda n,t:tick(n,t,'Exporting AI'))
                    j['status']='Saved'
                except Stop:
                    j['status']='Stopped';raise
                except Exception as e:
                    j['status']='Error';errors.append(prefix+'   '+str(e));traceback.print_exc()
            return errors
        def done(errors):
            self.refresh()
            self.status.setText(f'{len(chosen)-len(errors)} of {len(chosen)} clips saved in Exports / {root.name}')
            if errors:self.message('\n'.join(errors)[:1200])
            else:QDesktopServices.openUrl(QUrl.fromLocalFile(str(root.resolve())))
        self.launch('Preparing export',runbatch,done)
    def saveproject(self):
        self.pause()
        try:self.exportdir().parent.mkdir(parents=True,exist_ok=True)
        except OSError as exc:self.message(exc);return False
        p=QFileDialog.getSaveFileName(self,'Save project',str(self.exportdir().parent/(project_slug(self.title)+'.json')),'Project (*.json)')[0]
        if not p:return False
        try:
            data=dict(version=4,title=self.title,characters=self.characters,sources=[s.path for s in self.sources],jobs=self.jobs,settings=self.settings(),folder=self.folder.text())
            path=Path(p);tmp=path.with_name(uuid4().hex+'.tmp')
            tmp.write_text(json.dumps(data,indent=2),encoding='utf8');tmp.replace(path)
            self.dirty=False;self.status.setText('Project saved. Keep the original videos in place.');return True
        except Exception as e:self.message(e);return False
    def safeleave(self):
        if not self.dirty:return True
        q=QMessageBox.question(self,'Project','Save changes to your clip queue and settings?',QMessageBox.Save|QMessageBox.Discard|QMessageBox.Cancel)
        return q==QMessageBox.Discard or (q==QMessageBox.Save and self.saveproject())
    def openproject(self):
        self.pause()
        if not self.safeleave():return
        p=QFileDialog.getOpenFileName(self,'Open project','','Project (*.json)')[0]
        if not p:return
        def read():
            data=json.loads(Path(p).read_text(encoding='utf8'))
            if data['version'] not in (3,4):raise ValueError('Choose a V3 or V4 project.')
            names=data.get('characters',['Character 1','Character 2'])
            if not isinstance(names,list) or len(names)!=2 or not all(isinstance(n,str) and n.strip() and len(n)<=24 for n in names):raise ValueError('Invalid character names')
            sources=[Source(f) for f in data['sources']]
            for j in data['jobs']:
                import tracking
                tracking.validate(j)
                if not (0<=j['source']<len(sources) and 0<=j['lo']<=j['hi']<sources[j['source']].n and j['mode'] in MODES and all(0<=k<=j['hi']-j['lo'] for k in j['swaps'])):raise ValueError('Invalid saved range')
                j['status']='Ready';j['name']=safe(j['name'])
            k,z,r,col=data['settings']
            if k not in ('Medium','Nano') or z not in (384,512,640,960,1280) or len(col)!=3 or not all(re.fullmatch('#[a-fA-F0-9]{6}',x) for x in col):raise ValueError('Invalid project settings')
            return data,sources
        def opened(result):
            data,self.sources=result;self.src=None;self.iterator=None;self.reset_review()
            self.jobs=data['jobs'];k,z,r,self.colours=data['settings']
            self.kind.setCurrentText(k);self.sizebox.setCurrentText(str(z));self.repair.setChecked(r);self.swatches()
            self.title=str(data.get('title',Path(p).stem))[:56];self.characters=data.get('characters',['Character 1','Character 2']);self.apply_names()
            self.left.setCurrentIndex(0);self.name.setText(f'Clip {len(self.jobs)+1:02}');self.url.clear()
            self.folder.setText(data['folder'] if 'title' in data else str(self.home/'Projects'));self.libraryfill();self.refresh(0);self.go(3 if self.jobs else 0);self.dirty=False
        self.launch('Opening project',read,opened)
    def keyPressEvent(self,event):
        if not self.busy and self.stack.currentIndex() in (1,2):
            if event.key()==Qt.Key_Space:return self.toggle()
            if event.key()==Qt.Key_Left:return self.step(-1)
            if event.key()==Qt.Key_Right:return self.step(1)
        super().keyPressEvent(event)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'stack'):QTimer.singleShot(60,self.repaintvideo)
    def repaintvideo(self):
        if self.busy or self.timer.isActive():return
        if self.stack.currentIndex()==1:self.display()
        elif self.stack.currentIndex()==2:self.reviewdraw()
    def closeEvent(self,event):
        self.pause()
        if self.busy:
            self.stop.set();self.status.setText('Stopping. Close again when processing stops.');event.ignore();return
        if not self.safeleave():event.ignore();return
        self.media_cards.shutdown()
        self.scrubber.cancel();self.scrubber.pool.shutdown(wait=False,cancel_futures=True)
        self.reset_review();self.iterator=None;event.accept()
if __name__=='__main__':
    app=QApplication(sys.argv);app.setStyle('Fusion');app.setStyleSheet(STYLE)
    window=Studio();window.show();sys.exit(app.exec())
