"""Editor-only playback, seek previews and public YouTube artwork."""
import json
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import Qt, QObject, Signal, QTimer, QUrl
from PySide6.QtGui import QPixmap, QImage
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PySide6.QtWidgets import QLabel
from engine import fit
from media import video_url

class Artwork(QLabel):
    def __init__(self, field, caption):
        super().__init__('Paste link')
        self.caption=caption
        self.setAlignment(Qt.AlignCenter)
        self.setObjectName('screen')
        self.setFixedSize(144,81)
        self.network=QNetworkAccessManager(self)
        self.key=None
        self.reply=None
        self.delay=QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.fetch)
        field.textChanged.connect(self.changed)
        self.changed(field.text())
    def changed(self,value):
        self.delay.stop()
        if self.reply:
            old,self.reply=self.reply,None
            old.abort()
        self.key=None
        self.caption.setText("YouTube  /  Paste a video link to preview")
        try:self.key=video_url(value)[-11:]
        except ValueError:
            self.setText('Check link' if value.strip() else 'Paste link')
            return
        self.caption.setText('YouTube  /  '+self.key)
        self.setText('Loading…')
        self.delay.start(350)
    def fetch(self):
        if not self.key:return
        key=self.key
        meta=QNetworkRequest(QUrl('https://www.youtube.com/oembed?format=json&url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3D'+key))
        meta.setTransferTimeout(6500)
        result=self.network.get(meta)
        result.finished.connect(lambda:self.describe(key,result))
        req=QNetworkRequest(QUrl('https://i.ytimg.com/vi/'+self.key+'/mqdefault.jpg'))
        req.setTransferTimeout(7000)
        reply=self.network.get(req)
        self.reply=reply
        reply.finished.connect(lambda:self.finish(reply))
    def describe(self,key,reply):
        reply.deleteLater()
        if self.key!=key or reply.error()!=QNetworkReply.NoError or reply.bytesAvailable()>65536:return
        try:
            info=json.loads(bytes(reply.readAll()))
            text=info['title']+'   /   '+info['author_name']
        except (KeyError,TypeError,ValueError):return
        self.caption.setText(self.caption.fontMetrics().elidedText(text,Qt.ElideRight,max(180,self.caption.width()-8)))
    def finish(self,reply):
        reply.deleteLater()
        if self.reply is not reply:return
        self.reply=None
        if reply.error()!=QNetworkReply.NoError or reply.bytesAvailable()>2000000:
            self.setText('No preview')
            return
        self.paint_bytes(bytes(reply.readAll()))
    def paint_bytes(self,data):
        pix=QPixmap()
        if pix.loadFromData(data,'JPG'):
            self.setPixmap(pix.scaled(self.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        else:self.setText('No preview')

class Scrubber(QObject):
    ready=Signal(object,object)
    def __init__(self,studio):
        super().__init__(studio)
        self.studio=studio
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.pending=None
        self.running=False
        self.epoch=0
        self.ready.connect(self.finished,Qt.QueuedConnection)
    def cancel(self):
        self.epoch+=1
        self.pending=None
    def request(self):
        w=self.studio
        self.pending=(self.epoch,w.src,w.slider.value(),w.view())
        if not self.running:self.start()
    def start(self):
        task,self.pending=self.pending,None
        self.running=True
        self.pool.submit(self.decode,task)
    def decode(self,task):
        _,src,index,view=task
        try:
            f=next(src.frames(index,index))
            a=fit(f,src.sar,view)
            image=QImage(a.data,1280,720,a.strides[0],QImage.Format_BGR888).copy()
        except Exception as exc:image=str(exc)
        try:self.ready.emit(task,image)
        except RuntimeError:pass
    def finished(self,task,image):
        self.running=False
        w=self.studio
        if task[0]==self.epoch and task[1] is w.src and w.slider.drag is not None:
            if isinstance(image,str):w.status.setText(image)
            else:
                present(w,image)
                w.preview.setProperty('seekFrame',task[2])
        if self.pending:self.start()

def present(w,image):
    w.preview.setPixmap(QPixmap.fromImage(image.scaled(w.preview.size(),Qt.KeepAspectRatio,Qt.FastTransformation)))

def start_player(w,index):
    from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput,QVideoSink,QMediaDevices
    if w.player is None:
        w.player=QMediaPlayer(w)
        w.output=QAudioOutput(w)
        w.sink=QVideoSink(w)
        w.player.setAudioOutput(w.output)
        w.player.setVideoSink(w.sink)
        w.sink.videoFrameChanged.connect(w.native_frame)
        w.player.errorOccurred.connect(w.native_error)
        w.player.mediaStatusChanged.connect(w.native_status)
    w.output.setMuted(not w.audio.isChecked())
    w.output.setVolume(w.volume.value()/100)
    if w.src.audio and w.audio.isChecked() and QMediaDevices.defaultAudioOutput().isNull():
        w.status.setText('No audio output detected. Check your Windows sound device.')
    url=QUrl.fromLocalFile(w.src.path)
    w.native=True
    w.start_ms=round(w.playtimes[index]*1000)
    w.waiting_media=True
    if w.player.source()!=url:w.player.setSource(url)
    if w.player.mediaStatus()!=QMediaPlayer.MediaStatus.LoadingMedia:w.begin_native()
