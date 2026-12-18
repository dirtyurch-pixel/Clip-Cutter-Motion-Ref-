from PySide6.QtWidgets import *
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap,QImage
from PIL import Image,ImageDraw
import tracking

def spin(low,high,value):
    w=QSpinBox()
    w.setRange(low,high)
    w.setValue(value)
    return w

def choices(names):
    w=QComboBox()
    w.addItems(names)
    return w

def button(name,fn):
    b=QPushButton(name)
    b.clicked.connect(lambda:fn())
    return b

def line(layout,*widgets):
    row=QHBoxLayout()
    for w in widgets:row.addWidget(QLabel(w) if isinstance(w,str) else w)
    layout.addLayout(row)

class Canvas(QLabel):
    def point(self,event):
        p=event.position()
        w,h=self.pixmap().width(),self.pixmap().height()
        x=int((p.x()-(self.width()-w)/2)*1280/w)
        y=int((p.y()-(self.height()-h)/2)*720/h)
        if 0<=x<1280 and 0<=y<720:return [x,y]
    def mousePressEvent(self,event):
        p=self.point(event)
        self.stroke=[p] if p else []
    def mouseMoveEvent(self,event):
        p=self.point(event)
        if p and self.stroke:
            self.stroke.append(p)
            self.editor.draw(self.stroke)
    def mouseReleaseEvent(self,event):
        if self.stroke:
            self.editor.apply(self.stroke)
            self.stroke=[]

class Review(QDialog):
    def __init__(self,studio):
        super().__init__(studio)
        self.setWindowTitle('Tracking and corrections')
        self.resize(960,670)
        self.studio=studio
        self.clip=studio.clip
        self.job=self.clip.options
        self.canvas=Canvas()
        self.canvas.editor=self
        self.canvas.setAlignment(Qt.AlignCenter)
        self.canvas.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        self.canvas.setMinimumSize(400,220)
        self.canvas.setCursor(Qt.CrossCursor)
        self.frame=QSlider(Qt.Horizontal)
        self.frame.setRange(0,self.clip.last)
        self.frame.setValue(studio.reviewslider.value())
        self.tool=choices(['Lock by click','Exclude rectangle','Paint','Erase'])
        self.fighter=choices(['A (mask 1)','B (mask 2)'])
        self.radius=spin(1,90,12)
        self.count=spin(0,30,0)
        self.debug=QCheckBox('Centre lines')
        self.flow=choices(['Farneback','DIS'])
        self.flow.setCurrentText(self.job.get('flow','Farneback'))
        self.flow.setToolTip('Motion repair method. DIS uses faster dense optical flow.')
        self.conf=spin(10,900,round(self.job.get('confidence',.105)*1000))
        self.keep=spin(1,120,self.job.get('persistence',6))
        self.tracker=choices(['Lightweight','ByteTrack','BoT-SORT','Norfair'])
        self.tracker.setCurrentText(self.job.get('tracker','Lightweight'))
        self.info=QLabel()
        self.info.setWordWrap(True)
        self.rerun=False
        box=QVBoxLayout(self)
        line(box,self.tracker,'Confidence / 1000',self.conf,'Persistence (frames)',self.keep,button('Apply and analyse',self.run))
        line(box,self.tool,self.fighter,'Radius',self.radius,'Follow frames',self.count,self.debug,self.flow)
        box.addWidget(self.canvas,1)
        box.addWidget(self.frame)
        box.addWidget(self.info)
        line(box,button('Clear locks',lambda:self.clear('seeds')),button('Clear zones',lambda:self.clear('zones')),button('Undo fighter',lambda:self.undo(False)),button('Reset fighter',lambda:self.undo(True)),button('Report',self.report),button('Done',self.accept))
        self.frame.valueChanged.connect(self.draw)
        self.debug.toggled.connect(self.draw)
        self.tool.currentIndexChanged.connect(self.draw)
        self.finished.connect(self.finish)
        self.draw()
    def changed(self,rerun=False):
        self.rerun |= rerun
        self.job['status']='Ready'
        self.studio.clear_pose()
        self.studio.modified()
        self.draw()
    def clear(self,key):
        self.job.pop(key,None)
        self.changed(True)
    def undo(self,all_edits):
        edits=self.job.get('edits',[])
        for i in reversed(range(len(edits))):
            if edits[i]['fighter']==self.fighter.currentIndex()+1:
                edits.pop(i)
                if not all_edits:break
        self.changed()
    def apply(self,points):
        i=self.frame.value()
        k=self.fighter.currentIndex()+1
        mode=self.tool.currentIndex()
        if mode==0:
            self.job.setdefault('seeds',{}).setdefault(str(i),{})[str(k)]=points[0]
        elif mode==1:
            (x,y),(u,v)=points[0],points[-1]
            self.job.setdefault('zones',[]).append([min(x,u),min(y,v),max(x,u),max(y,v)])
        else:
            paths=tracking.propagate(self.clip,i,points,self.count.value())
            self.job.setdefault('edits',[]).append(dict(paths=paths,radius=self.radius.value(),fighter=k,erase=mode==3))
        self.changed(mode<2)
        if mode>=2:self.info.setText(f'Applied to {len(paths)} frame(s), including this frame. Check each result.')
    def draw(self,stroke=None):
        i=self.frame.value()
        with Image.open(self.clip.folder/f'{i}.jpg') as src:
            im=src.resize((1280,720))
        if self.tool.currentIndex()>=2 or self.debug.isChecked():
            im=Image.blend(im,self.clip.render(i,self.debug.isChecked()),.75)
        d=ImageDraw.Draw(im)
        for zone in self.job.get('zones',[]):d.rectangle(zone,outline='red',width=4)
        for k,(x,y) in self.job.get('seeds',{}).get(str(i),{}).items():
            d.ellipse((x-12,y-12,x+12,y+12),fill='cyan' if k=='1' else 'orange')
        if isinstance(stroke,list):
            d.line([tuple(p) for p in stroke],fill='red',width=self.radius.value()*2)
        q=QImage(im.tobytes(),1280,720,QImage.Format_RGB888)
        self.canvas.setPixmap(QPixmap.fromImage(q).scaled(self.canvas.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.info.setText(f'Frame {i+1} / {self.clip.last+1}   '+('Apply and analyse to see new locks or zones.' if self.rerun else 'Click both subjects on the same frame. A and B refer to masks before colour swaps.'))
    def resizeEvent(self,e):
        if hasattr(self,'frame'):self.draw()
    def report(self):
        text=[f'{len(self.clip.flags)} flagged of {self.clip.last+1} analysed before manual edits. {self.clip.speed:.2f} fps.']
        text.extend(f'Source {self.job["lo"]+i+1}   {reason}' for i,reason in self.clip.flags.items())
        dialog=QDialog(self)
        box=QVBoxLayout(dialog)
        report=QPlainTextEdit('\n'.join(text))
        report.setReadOnly(True)
        box.addWidget(report)
        dialog.resize(520,400)
        dialog.exec()
    def run(self):
        name=self.tracker.currentText()
        try:tracking.backend(name,self.keep.value())
        except Exception as exc:
            QMessageBox.warning(self,'Optional tracker',f'{exc}\nRun Optional.cmd or select Lightweight.')
            return
        self.job.update(flow=self.flow.currentText(),confidence=self.conf.value()/1000,persistence=self.keep.value(),tracker=name)
        self.changed(True)
        self.accept()
        self.studio.analyse(0)
    def finish(self,*args):
        if self.rerun:self.studio.reset_review()
        else:
            self.studio.reviewslider.setValue(self.frame.value())
            self.studio.reviewdraw()
