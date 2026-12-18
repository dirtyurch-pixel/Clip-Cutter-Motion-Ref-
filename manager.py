import json
from PySide6.QtWidgets import *
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt,QTimer
from review import button,line
from downloads import *

class Manager(QDialog):
    def __init__(self,studio):
        super().__init__(studio)
        self.setWindowTitle('Download manager')
        self.resize(810,610)
        self.studio=studio
        self.jobs=json.loads(studio.prefs.value('queue4','[]'))
        self.urls=QPlainTextEdit(studio.url.text())
        self.urls.setPlaceholderText('Permitted YouTube links, one per line')
        self.urls.setMaximumHeight(74)
        self.times=QPlainTextEdit()
        self.times.setPlaceholderText('Optional ranges, one per line, e.g. 00:31 - 00:38')
        self.times.setMaximumHeight(65)
        self.name=QLineEdit()
        self.format=QComboBox()
        self.reset()
        self.urls.textChanged.connect(self.reset)
        self.info=QPlainTextEdit()
        self.info.setReadOnly(True)
        self.info.setMaximumHeight(85)
        self.thumb=QLabel()
        self.list=QListWidget()
        self.list.setStyleSheet('QListWidget { background:#202938; }')
        box=QVBoxLayout(self)
        line(box,self.urls,button('Fetch details',self.inspect))
        line(box,self.thumb,self.info)
        line(box,'Save as',self.name,self.format)
        box.addWidget(self.times)
        line(box,'Ranges download the full video first, then trim locally. Audio saves separately.',button('Queue',self.add))
        box.addWidget(self.list)
        line(box,button('Rename',self.rename),button('Forget row',self.remove),button('Retry / resume',self.retry),button('Start queue',self.start))
        self.refresh()
    def reset(self):
        self.format.clear()
        self.format.addItem('Automatic to 1080p',AUTO)
        self.format.addItem('Audio only (M4A)','ba/b')
        if hasattr(self,'info'):self.info.clear();self.thumb.clear()
    def refresh(self):
        self.studio.prefs.setValue('queue4',json.dumps(self.jobs))
        self.list.clear()
        for j in self.jobs:
            self.list.addItem(f"{j['state']}  |  {j['name']}  |  {j['url'][-11:]}  |  {j['label']}  {j['ranges']}  "+' '.join(j.get('files',[])))
    def inspect(self):
        try:url=video_url(self.urls.toPlainText())
        except Exception as e:return self.studio.message(e)
        if len(self.urls.toPlainText().strip().splitlines())!=1:return self.studio.message('Fetch details for one link at a time.')
        def done(result):
            (title,duration,chapters,formats),image=result
            self.reset()
            self.name.setText(title)
            self.info.setPlainText(f'{title}\n{duration or "?"} seconds. Approximate video sizes before merge.\n'+'\n'.join(f'{t}s  {name}' for t,name in chapters))
            if image:
                pix=QPixmap()
                if pix.loadFromData(image):self.thumb.setPixmap(pix.scaledToWidth(126))
            for label,code in formats.items():self.format.addItem(label,code)
            self.open()
        self.hide()
        self.studio.launch('Fetching details',lambda:details(url,self.studio.tick),done)
    def add(self):
        try:
            urls=[video_url(x) for x in self.urls.toPlainText().splitlines() if x.strip()]
            if not urls:raise ValueError('Enter at least one link.')
            cuts=ranges(self.times.toPlainText())
            fmt=self.format.currentData()
            if fmt=='ba/b' and cuts:raise ValueError('Clear ranges for audio only.')
            skipped=0
            for url in urls:
                if any((j['url'],j['format'],j['ranges'])==(url,fmt,cuts) for j in self.jobs):
                    skipped+=1
                    continue
                self.jobs.append(dict(url=url,format=fmt,label=self.format.currentText(),ranges=cuts,name=safe(self.name.text().strip() or url[-11:]),state='Queued'))
            self.refresh()
            if skipped:self.studio.message(f'Skipped {skipped} duplicate(s). Forget an old row to download again.')
        except Exception as e:self.studio.message(e)
    def remove(self):
        i=self.list.currentRow()
        if i>=0:self.jobs.pop(i);self.refresh()
    def rename(self):
        i=self.list.currentRow()
        if i>=0 and self.jobs[i]['state']!='Saved':
            name,ok=QInputDialog.getText(self,'Rename','Output name')
            if ok:self.jobs[i]['name']=safe(name);self.refresh()
    def retry(self):
        i=self.list.currentRow()
        if i>=0 and self.jobs[i]['state']!='Saved':
            self.jobs[i]['state']='Queued';self.refresh();self.start()
    def start(self):
        job=next((j for j in self.jobs if j['state']=='Queued'),None)
        if not job:return self.open()
        self.hide()
        folder=self.studio.downpath.text()
        def work():
            try:return fetch(job,folder,self.studio.tick),None
            except Stop:return [],'Paused'
            except Exception as e:return [],'Failed: '+re.sub(r'https?://\S+','[link]',str(e))[-320:]
        def done(result):
            paths,error=result
            job.update(state=error or 'Saved',files=paths)
            self.refresh()
            if paths and job['format']!='ba/b':self.studio.imported([Source(p) for p in paths])
            if error:self.open()
            else:QTimer.singleShot(0,self.start)
        self.studio.launch('Cancel pauses the queue',work,done)
