import os,tempfile,unittest,subprocess,time,json
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import app,engine,tracking,downloads,media,manager
from review import Review
import numpy as np,cv2,av
from PIL import Image
from PySide6.QtCore import QSettings,Qt,QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QFileDialog

def tick(*a):pass
def make(path,opts=()):
    subprocess.run([media.ffmpeg(),'-loglevel','error','-f','lavfi','-i','testsrc2=size=320x180:rate=12:duration=2','-f','lavfi','-i','sine=duration=2','-c:v','libx264','-c:a','aac',*opts,str(path)],check=True)

def people(xs):
    a=np.zeros((720,1280,3),np.uint8)
    items=[]
    for i,x in enumerate(xs):
        if x is None:continue
        m=np.zeros(a.shape[:2],np.uint8)
        m[100:400,x:x+120]=1
        a[m>0,i]=255
        items.append((m,.95))
    return a,items

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        cls.q=QApplication.instance() or QApplication([])
        cls.q.setStyleSheet(app.STYLE)
        cls.path=cls.root/'source.mp4'
        make(cls.path)
        cls.src=media.Source(cls.path)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def studio(self):
        w=app.Studio()
        w.prefs=QSettings(str(self.root/(self._testMethodName+'.ini')),QSettings.IniFormat)
        w.folder.setText(str(self.root/self._testMethodName))
        w.message=lambda text:self.fail(str(text))
        w.show();w.imported([self.src]);w.go(1);self.q.processEvents()
        self.addCleanup(w.hide)
        return w
    def wait(self,w):
        t=time.monotonic()
        while w.busy and time.monotonic()-t<30:time.sleep(.01);self.q.processEvents()
        self.assertFalse(w.busy)
    def test_timeline(self):
        w=self.studio()
        s=w.slider
        QTest.mousePress(s,Qt.LeftButton,pos=QPoint(*s.handles()[0]))
        QTest.mouseMove(s,QPoint(s.point(5),12))
        self.assertEqual(w.inbox.text(),app.clock(self.src.times[5]))
        QTest.mouseRelease(s,Qt.LeftButton,pos=QPoint(s.point(5),12))
        w.drag_edge(1,5)
        self.assertEqual(w.outbox.text(),app.clock(self.src.times[6]))
        s.setValue(23);self.assertEqual((w.lo,w.hi),(5,5))
        w.enqueue();w.mark(2);w.enqueue();w.duplicate()
        self.assertEqual(len(w.jobs),3)
        w.jobs[-1]['swaps'].append(3);self.assertFalse(w.jobs[1]['swaps'])
        w.thumbnails();self.wait(w);self.assertEqual(len(s.thumbs),24)
        w.zoom.setCurrentIndex(1);self.assertGreater(s.minimumWidth(),w.strip.width())
        w.speed.setCurrentIndex(1);w.loop.setChecked(True);w.toggle();w.started-=10;w.playstep()
        self.assertTrue(w.timer.isActive());self.assertEqual(s.value(),0);w.pause()
        w.flip.setChecked(True);w.crop.setValue(10)
        png=self.root/'image.png'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(png),'')):w.snapshot()
        with Image.open(png) as im:self.assertEqual(im.size,(1280,720))
    def test_project(self):
        w=self.studio();w.enqueue()
        w.jobs[0].update(seeds={'0':{'1':[11,12]}},edits=[dict(fighter=1,paths={'1':[[10,10]]},radius=10,erase=False)])
        p=self.root/'v4.json'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(p),'')):self.assertTrue(w.saveproject())
        for v in (4,3):
            data=json.loads(p.read_text());data['version']=v
            if v==3:
                for k in ('seeds','edits','view'):data['jobs'][0].pop(k)
            p.write_text(json.dumps(data))
            w.jobs=[]
            with patch.object(QFileDialog,'getOpenFileName',return_value=(str(p),'')):w.openproject();self.wait(w)
            self.assertEqual(w.jobs,data['jobs'])
    def test_media(self):
        out=self.root/'out.mp4'
        media.original(self.src,2,9,out,tick,[10,True])
        src=media.Source(out)
        self.assertEqual((src.n,src.audio,src.wh),(8,True,(256,144)))
        with self.assertRaises(ValueError):media.original(self.src,0,1,self.path,tick)
        with self.assertRaises(media.Stop):media.original(self.src,0,10,out,lambda *_:(_ for _ in ()).throw(media.Stop()))
        self.assertEqual(media.Source(out).n,8)
    def test_tracker(self):
        t=engine.Tracker(dict(seeds={'0':{'1':[150,150],'2':[950,150]}}))
        for i,xs in enumerate([[100,900,600],[300,700,600],[480,510,900],[None,400,900],[800,200,900]]):
            a,items=people(xs)
            lab,_,_,note=t.run(a,items,i)
            if i==3:self.assertIn('1 of 2',note)
            if i in [0,1,4]:
                self.assertEqual(lab[200,xs[0]+5],1)
                self.assertEqual(lab[200,xs[1]+5],2)
                self.assertEqual(lab[200,xs[2]+60],0)
        self.assertTrue(t.run(255-a,[],5)[2])
        a,items=people([100,900])
        self.assertEqual(engine.Tracker(dict(zones=[[0,0,500,720]])).run(a,items,0)[0][200,110],0)
    def test_repair(self):
        a,items=people([100,900])
        lab,g,*_=engine.Tracker().run(a,items,0)
        blank=lab*0
        frame=(lab,g,False,'')
        self.assertTrue(engine.refine(frame,(blank,g,False,''),frame)[0].any())
        self.assertFalse(engine.refine(frame,(blank,g,True,''),frame)[0].any())
        inv=np.where(lab,3-lab,0).astype('uint8')
        np.testing.assert_array_equal(engine.refine(frame,(inv,g,False,''),frame)[0],inv)
    def test_review(self):
        w=self.studio();w.enqueue();w.go(2)
        w.loaded='Medium'
        with patch.object(engine,'detect',return_value=people([100,900])[1]):
            w.analyse(12);self.wait(w)
        self.assertIsNotNone(w.clip)
        r=Review(w);r.show();self.q.processEvents()
        r.tool.setCurrentIndex(2);r.apply([[600,300]])
        self.assertEqual(w.clip.render(0).getpixel((600,300)),(255,255,255))
        r.debug.setChecked(True)
        r.tool.setCurrentIndex(3);r.apply([[600,300]])
        self.assertEqual(w.clip.render(0).getpixel((600,300)),(0,0,0))
        r.undo(False);r.accept()
        w.swap();self.assertEqual(w.clip.render(0).getpixel((600,300)),(145,145,145))
        w.swap(True)
        w.clip.cuts.add(1)
        self.assertEqual(len(tracking.propagate(w.clip,0,[[10,10]],5)),1)
        w.reset_review()
    def test_vfr(self):
        p=self.root/'vfr.mp4'
        make(p,['-vf',"select=not(eq(mod(n\\,3)\\,1))",'-fps_mode','vfr'])
        src=media.Source(p);self.assertGreater(len(set(np.diff(src.pts))),1)
        c=engine.Clip(p,self.root)
        with patch.object(engine,'detect',return_value=[]):c.analyse(None,512,src,0,src.n-1,tick)
        out=self.root/'silent.mp4';c.export(out,tick)
        media.original(src,2,9,self.root/'vfrtrim.mp4',tick)
        result=media.Source(out)
        self.assertFalse(result.audio)
        np.testing.assert_allclose(result.times,src.times)
    def test_downloads(self):
        fmt=dict(format_id='42',height=2160,fps=60,ext='webm',vcodec='av1',acodec='none',filesize=123000000)
        self.assertEqual(list(downloads.metadata(dict(formats=[fmt,dict(fmt,has_drm=True,format_id='99')]))[-1].values()),['42+ba'])
        job=dict(url='https://youtu.be/12345678901',format='42+ba',name='test',ranges=downloads.ranges('0-0.5\n1-2'))
        def fake(args,*_):
            out=Path(args[args.index('-o')+1]).parent/'media.mp4'
            out.write_bytes(self.path.read_bytes())
        with patch.object(downloads,'run',fake):
            self.assertEqual([media.Source(x).n for x in downloads.fetch(job,self.root,tick)],[6,12])
        with patch.object(downloads,'run',side_effect=ValueError('403')):
            with self.assertRaisesRegex(ValueError,'403'):downloads.fetch(job,self.root,tick)
        with patch.object(downloads,'run',return_value=None):
            with self.assertRaisesRegex(ValueError,'unreadable'):downloads.fetch(job,self.root,tick)
        with self.assertRaises(ValueError):downloads.ranges('1:70-2:30')
        with self.assertRaises(ValueError):downloads.bounds(self.src,0,30)
        w=self.studio();d=manager.Manager(w)
        d.urls.setPlainText(job['url']+'\n'+job['url'])
        with patch.object(w,'message'):d.add()
        self.assertEqual(len(d.jobs),1)
        self.assertEqual(manager.Manager(w).jobs,d.jobs)
    def test_propagation(self):
        from types import SimpleNamespace
        rng=np.random.default_rng(1)
        a=rng.integers(0,255,(270,480),np.uint8)
        with tempfile.TemporaryDirectory() as d:
            for i in range(6):cv2.imwrite(str(Path(d)/f'{i}.jpg'),np.roll(a,3*i,1))
            c=SimpleNamespace(folder=Path(d),last=5,cuts={4})
            paths=tracking.propagate(c,0,[[320,240]],5)
            self.assertEqual(len(paths),4)
            self.assertAlmostEqual(paths['3'][0][0],344,delta=2)
            self.assertEqual(len(tracking.propagate(c,0,[[320,240]],1)),2)
    def test_rotation(self):
        p=self.root/'rotate.mp4'
        subprocess.run([media.ffmpeg(),'-loglevel','error','-display_rotation:v:0','90','-i',str(self.path),'-c','copy',str(p)],check=True)
        s=media.Source(p)
        a=engine.fit(next(s.frames(0,0)),s.sar)
        self.assertFalse(a[:,:400].any())
        self.assertTrue(a[:,500:700].any())
    def test_controls(self):
        w=self.studio()
        with patch.object(app.QInputDialog,'getItem',side_effect=lambda *args:(args[3][0],True)):w.preset()
        self.assertEqual(w.settings()[:3],('Nano',384,True))
        w.use_palette(['#aa0000','#00aa00','#0000aa'])
        self.assertEqual(w.settings()[3][0],'#aa0000')
        w.enqueue()
        with patch.object(app.QMessageBox,'question',return_value=app.QMessageBox.Yes):
            w.lo=2;w.hi=4;w.replace_range()
        self.assertEqual(w.jobs[0]['lo'],2)
        w.copyrange();self.assertEqual(w.hi,4)
        with self.assertRaises(ValueError):tracking.validate(dict(view=[80,False]))
    def test_cut_split(self):
        p=self.root/'cut.mp4'
        subprocess.run([media.ffmpeg(),'-loglevel','error','-f','lavfi','-i','color=black:s=160x90:r=10:d=1','-f','lavfi','-i','color=white:s=160x90:r=10:d=1','-filter_complex','concat=n=2:v=1:a=0',str(p)],check=True)
        w=self.studio();w.imported([media.Source(p)]);w.go(1);w.split();self.wait(w)
        self.assertEqual([(j['source'],j['lo'],j['hi']) for j in w.jobs],[(1,0,9),(1,10,19)])
    def test_manager(self):
        w=self.studio();d=manager.Manager(w)
        d.urls.setPlainText('https://youtu.be/12345678902')
        d.add()
        with patch.object(manager,'fetch',side_effect=media.Stop()):
            d.start();self.wait(w)
        self.assertEqual(d.jobs[-1]['state'],'Paused')
        d.list.setCurrentRow(len(d.jobs)-1)
        with patch.object(manager,'fetch',return_value=[self.src.path]):
            d.retry();self.wait(w)
        self.assertEqual(d.jobs[-1]['state'],'Saved')
        d.close()
    def test_export_corrections(self):
        w=self.studio();w.hi=2;w.mode.setCurrentText('Both');w.enqueue();w.loaded='Medium'
        j=w.jobs[0]
        j['edits']=[dict(fighter=1,paths={'1':[[640,360]]},radius=40,erase=False)]
        with patch.object(engine,'detect',return_value=[]),patch.object(app.QDesktopServices,'openUrl'):
            w.batch(True);self.wait(w)
        self.assertEqual(j['status'],'Saved')
        path=next(w.exportdir().glob('*/Silhouettes/*.mp4'))
        s=media.Source(path)
        self.assertEqual(s.n,3)
        self.assertGreater(next(s.frames(1,1)).to_ndarray(format='rgb24')[360,640].min(),240)
        self.assertTrue(media.Source(next(w.exportdir().glob('*/Originals/*.mp4'))).audio)
    def test_audio_and_metadata(self):
        def fake(args,*_):
            path=Path(args[args.index('-o')+1]).parent
            if '--skip-download' in args:
                (path/'item.info.json').write_text(json.dumps(dict(title='Public sample',duration=20,chapters=[dict(start_time=3,title='Intro')])))
                Image.new('RGB',(12,12)).save(path/'item.jpg')
            else:subprocess.run([media.ffmpeg(),'-loglevel','error','-i',str(self.path),'-vn','-c:a','copy',str(path/'media.m4a')],check=True)
        job=dict(url='https://youtu.be/12345678903',format='ba/b',name='Audio',ranges=[])
        with patch.object(downloads,'run',fake):
            info,image=downloads.details(job['url'],tick)
            self.assertTrue(image);self.assertEqual(info[2],[(3,'Intro')])
            with av.open(downloads.fetch(job,self.root,tick)[0]) as result:self.assertFalse(result.streams.video)
    def test_cancel_batch(self):
        w=self.studio();w.mode.setCurrentText('Original');w.enqueue();w.enqueue()
        real=media.original
        def save_then_cancel(*args):
            real(*args);w.stop.set()
        with patch.object(app,'original',save_then_cancel):
            w.batch(True);self.wait(w)
        self.assertEqual([j['status'] for j in w.jobs],['Saved','Stopped'])
        self.assertEqual(len(list(w.exportdir().glob('*/Originals/*.mp4'))),1)

    def test_live_handles(self):
        w=self.studio();s=w.slider
        for edge,n in [(0,4),(1,16),(0,8),(1,13)]:
            QTest.mousePress(s,Qt.LeftButton,pos=QPoint(*s.handles()[edge]))
            QTest.mouseMove(s,QPoint(s.point(n),12))
            deadline=time.monotonic()+2
            while w.preview.property('seekFrame')!=n and time.monotonic()<deadline:
                time.sleep(.01);self.q.processEvents()
            self.assertEqual(w.preview.property('seekFrame'),n)
            self.assertEqual(s.drag,edge)
            self.assertEqual(s.value(),n)
            QTest.mouseRelease(s,Qt.LeftButton,pos=QPoint(s.point(n),12))
        self.assertEqual((w.lo,w.hi),(8,13))
        self.assertEqual(w.outbox.text(),app.clock(self.src.times[14]))

    def test_player(self):
        w=self.studio();w.lo=6;w.hi=17
        self.assertTrue(w.audio.isChecked() and w.audio.isEnabled())
        w.toggle()
        self.addCleanup(w.pause)
        positions=[]
        deadline=time.monotonic()+4
        while w.timer.isActive() and time.monotonic()<deadline:
            time.sleep(.005);self.q.processEvents()
            if w.native and w.received:positions.append(w.player.position())
        self.assertTrue(positions)
        self.assertGreaterEqual(min(positions),470)
        self.assertGreater(max(positions),1250)
        self.assertEqual(w.slider.value(),17)
        self.assertTrue(w.player.hasAudio())
        self.assertFalse(w.output.isMuted())
        w.audio.setChecked(False);self.assertTrue(w.output.isMuted())
        w.volume.setValue(45);self.assertAlmostEqual(w.output.volume(),.45,places=3)
        self.assertFalse(w.timer.isActive())

    def test_artwork(self):
        from io import BytesIO
        w=self.studio();a=w.artwork
        w.url.setText('https://youtu.be/12345678901')
        self.assertTrue(a.delay.isActive())
        self.assertEqual(a.key,'12345678901')
        buf=BytesIO();Image.new('RGB',(320,180),'teal').save(buf,'JPEG')
        a.paint_bytes(buf.getvalue());self.assertEqual(a.pixmap().width(),144)
        w.url.setText('https://notyoutube.example/watch?v=12345678901')
        self.assertTrue(a.pixmap().isNull())
        self.assertFalse(a.delay.isActive())

    def test_dis(self):
        a,items=people([100,900]);lab,g,*_=engine.Tracker().run(a,items,0)
        frame=(lab,g,False,'')
        dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
        out,_=engine.refine(frame,(lab*0,g,False,''),frame,dis)
        self.assertTrue(out.any())
        self.assertFalse(engine.refine(frame,(lab*0,g,True,''),frame,dis)[0].any())
        w=self.studio();w.enqueue();self.assertEqual(w.jobs[0]['flow'],'DIS')

    def test_adaptive(self):
        p=self.root/'adaptive.mp4'
        subprocess.run([media.ffmpeg(),'-loglevel','error','-f','lavfi','-i','color=black:s=160x90:r=10:d=1','-f','lavfi','-i','color=white:s=160x90:r=10:d=1','-filter_complex','concat=n=2:v=1:a=0',str(p)],check=True)
        self.assertEqual(media.Source(p).detect_cuts(2,18,'adaptive',tick),[(2,9),(10,18)])

    def test_norfair(self):
        t=engine.Tracker({'tracker':'Norfair','persistence':6})
        self.assertFalse(t.fallback)
        for i in range(5):
            a,items=people([100+i*12,900-i*12])
            lab,*_=t.run(a,items,i)
            self.assertEqual(lab[200,170],1)
            self.assertEqual(lab[200,930],2)
            self.assertEqual(len(set(t.links.values())),2)
        self.assertTrue(t.run(255-a,[],5)[2])
        self.assertFalse(t.links)

    def test_pose(self):
        import pose
        path=Path(os.environ.get('MOTION_TEST_POSE',pose.PATH))
        if not path.exists():self.skipTest('Provide verified RTMPose weights for inference')
        w=self.studio();w.hi=2;w.enqueue();w.go(2);w.loaded='Medium'
        with patch.object(engine,'detect',return_value=people([100,900])[1]):
            w.analyse(0);self.wait(w)
        clean=w.clip.render(0).tobytes()
        with patch.object(pose,'PATH',path):
            w.estimate_joints();self.wait(w)
        self.assertEqual(len(w.pose_data['frames']),3)
        self.assertEqual(len(w.pose_data['frames'][0]['masks']['1']),17)
        self.assertEqual(clean,w.clip.render(0).tobytes())
        p=self.root/'joints.json'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(p),'')):w.save_joints()
        self.assertEqual(json.loads(p.read_text())['joints'][9],'left_wrist')
        w.reset_review();self.assertIsNone(w.pose_data)

    def test_focus_and_title(self):
        from unittest.mock import Mock
        from PySide6.QtNetwork import QNetworkReply
        w=self.studio();w.resize(1200,720);self.q.processEvents()
        before=w.preview.height();w.focus_mode.setChecked(True);self.q.processEvents()
        self.assertGreater(w.preview.height(),before)
        self.assertTrue(w.editor_job.isHidden())
        w.focus_mode.setChecked(False);self.assertFalse(w.editor_job.isHidden())
        w.url.setText('https://youtu.be/12345678901')
        reply=Mock()
        reply.error.return_value=QNetworkReply.NoError
        reply.bytesAvailable.return_value=60
        reply.readAll.return_value=b'{"title":"Sample","author_name":"Studio"}'
        w.artwork.describe('00000000000',reply)
        self.assertNotIn('Sample',w.caption.text())
        w.artwork.describe('12345678901',reply)
        self.assertIn('Sample',w.caption.text())
