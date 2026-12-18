from PySide6.QtWidgets import *
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap,QImage
from PIL import Image,ImageDraw
import tracking
import numpy as np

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
    stroke=None
    pan=None
    def point(self,event):
        p=event.position()
        w,h=self.pixmap().width(),self.pixmap().height()
        u,v=p.x()-(self.width()-w)/2,p.y()-(self.height()-h)/2
        if w and h and 0<=u<w and 0<=v<h:
            x,y,r,b=self.editor.viewport()
            return [int(x+u*(r-x)/w),int(y+v*(b-y)/h)]
    def mousePressEvent(self,event):
        if event.button() in (Qt.RightButton,Qt.MiddleButton):
            self.pan=(event.position(),self.editor.cx,self.editor.cy)
            return
        p=self.point(event)
        self.stroke=[p] if p else []
    def mouseMoveEvent(self,event):
        if self.pan:
            origin,x,y=self.pan
            delta=event.position()-origin
            l,t,r,b=self.editor.viewport()
            self.editor.cx=x-delta.x()*(r-l)/max(1,self.pixmap().width())
            self.editor.cy=y-delta.y()*(b-t)/max(1,self.pixmap().height())
            self.editor.draw()
            return
        p=self.point(event)
        if p and self.stroke:
            self.stroke.append(p)
            self.editor.draw(self.stroke)
    def mouseReleaseEvent(self,event):
        if self.pan:
            self.pan=None
            return
        if self.stroke:
            p=self.point(event)
            if p and p!=self.stroke[-1]:self.stroke.append(p)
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
        self.cx,self.cy=640,360
        self.redos={1:[],2:[]}
        self.zoom=choices(['100%','200%','400%','800%'])
        self.brush=choices(['Brush','Pixel','Lasso','Edge','Protect'])
        self.direction=choices(['Forward','Backward','Both'])
        self.ghost=choices(['No overlay','Previous','Next','Previous + next'])
        self.canvas.setToolTip('Right-drag to pan. Use Paint or Erase with Pixel, Lasso or Edge. Protect blocks later strokes.')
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
        line(box,'Zoom',self.zoom,self.brush,self.direction,self.ghost,button('Redo',self.redo),button('Centre',self.centre))
        self.zoom.currentIndexChanged.connect(self.draw)
        self.ghost.currentIndexChanged.connect(self.draw)
        box.addWidget(self.canvas,1)
        box.addWidget(self.frame)
        box.addWidget(self.info)
        line(box,button('Clear locks',lambda:self.clear('seeds')),button('Clear zones',lambda:self.clear('zones')),button('Undo fighter',lambda:self.undo(False)),button('Reset fighter',lambda:self.undo(True)),button('Report',self.report),button('Done',self.accept))
        self.frame.valueChanged.connect(self.draw)
        self.debug.toggled.connect(self.draw)
        self.tool.currentIndexChanged.connect(self.draw)
        self.finished.connect(self.finish)
        self.draw()
    def centre(self):
        self.cx,self.cy=640,360
        self.draw()
    def viewport(self):
        scale=2**self.zoom.currentIndex()
        w,h=1280//scale,720//scale
        l=int(min(1280-w,max(0,self.cx-w/2)))
        t=int(min(720-h,max(0,self.cy-h/2)))
        return l,t,l+w,t+h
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
                self.redos[self.fighter.currentIndex()+1].append((i,edits.pop(i)))
                if not all_edits:break
        self.changed()
    def redo(self):
        stack=self.redos[self.fighter.currentIndex()+1]
        if stack:
            i,edit=stack.pop()
            self.job.setdefault('edits',[]).insert(i,edit)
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
            kind=self.brush.currentText()
            if kind=='Lasso' and len(points)<3:
                self.info.setText('Drag around an area to draw a lasso.')
                return
            paths={}
            directions=((1,),(-1,),(-1,1))[self.direction.currentIndex()]
            for direction in directions:
                paths.update(tracking.propagate(self.clip,i,points,self.count.value(),direction))
            edit=dict(paths=paths,radius=self.radius.value(),fighter=k,erase=mode==3,mode=kind)
            if kind=='Protect':
                edit['frozen']={}
                fine=self.job.get('anatomy',{}).get('style','Classic')!='Classic'
                for key,pts in paths.items():
                    i2=int(key)
                    mask=tracking.corrected(self.clip.labels(i2,fine),self.job.get('edits',[]),i2)
                    edit['frozen'][key]=tracking.freeze(mask,pts,self.radius.value())
            if kind=='Edge':
                edit['runs']={key:tracking.edge_runs(np.array(self.clip.original(int(key))),pts,self.radius.value())
                              for key,pts in paths.items()}
            self.redos={1:[],2:[]}
            self.job.setdefault('edits',[]).append(edit)
        self.changed(mode<2)
        if mode>=2:self.info.setText(f'Applied to {len(paths)} frame(s), including this frame. Check each result.')
    def draw(self,stroke=None):
        i=self.frame.value()
        im=self.clip.original(i)
        ghost=self.ghost.currentIndex()
        for offset in ([],[-1],[1],[-1,1])[ghost]:
            if 0<=i+offset<=self.clip.last and max(i,i+offset) not in self.clip.cuts:
                with Image.open(self.clip.folder/f'{i+offset}.jpg') as src:
                    im=Image.blend(im,src.resize(im.size),.25)
        if self.tool.currentIndex()>=2 or self.debug.isChecked():
            im=Image.blend(im,self.clip.render(i,self.debug.isChecked()),.75)
        d=ImageDraw.Draw(im)
        for edit in self.job.get('edits',[]):
            if edit.get('mode')!='Protect':continue
            pts=edit['paths'].get(str(i),[])
            if pts:
                r=edit['radius']
                for x,y in (pts[0],pts[-1]):d.ellipse((x-r,y-r,x+r,y+r),outline='#57e9e5',width=1)
        for zone in self.job.get('zones',[]):d.rectangle(zone,outline='red',width=4)
        for k,(x,y) in self.job.get('seeds',{}).get(str(i),{}).items():
            d.ellipse((x-12,y-12,x+12,y+12),fill='cyan' if k=='1' else 'orange')
        if isinstance(stroke,list):
            d.line([tuple(p) for p in stroke],fill='red',width=1 if self.brush.currentText() in ('Pixel','Lasso') else self.radius.value()*2)
        im=im.crop(self.viewport())
        q=QImage(im.tobytes(),im.width,im.height,im.width*3,QImage.Format_RGB888).copy()
        self.canvas.setPixmap(QPixmap.fromImage(q).scaled(self.canvas.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.info.setText(f'Frame {i+1} / {self.clip.last+1}   '+('Apply and analyse to see new locks or zones.' if self.rerun else ('Right-drag to pan. Protect blocks later strokes. Undo to remove protection.' if self.tool.currentIndex()>=2 else 'Click both subjects on the same frame. A and B refer to masks before colour swaps.')))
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
