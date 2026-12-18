import unittest,tempfile,json,os
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import app,anatomy,engine,tracking,media
from review import Review
from PySide6.QtWidgets import QApplication,QDialog,QPushButton
from PySide6.QtCore import QTimer
from PIL import Image
import cv2,numpy as np,av

def tick(*args):pass

def hand():
    mask=np.zeros((720,1280),np.uint8)
    mask[240:540,350:550]=1
    mask[250:290,530:700]=1
    mask[225:300,690:760]=1
    for y in (229,245,261,277,293):mask[y:y+6,756:805]=1
    return mask

def joints():
    data=[[0,0,0] for _ in range(75)]
    for j,x,y in [(11,505,270),(13,620,270),(15,720,270),(33,720,270),(34,755,248),(35,778,248),(36,790,248),(37,802,248),(27,420,510)]:
        data[j]=[x,y,.94]
    return data

class PrecisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q=QApplication.instance() or QApplication([])
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)
        path=cls.root/'hands.mp4'
        w=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),10,(1920,1080))
        for _ in range(4):
            w.write(cv2.resize(np.repeat((hand()*230)[:,:,None],3,2),(1920,1080)))
        w.release()
        cls.src=media.Source(path)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def studio(self):
        w=app.Studio();w.imported([self.src]);w.go(1);w.enqueue();w.go(2)
        w.loaded='Medium'
        self.addCleanup(w.hide)
        self.addCleanup(w.reset_review)
        return w
    def compute(self,w,scope='Every frame',actual=False):
        j=w.jobs[0]
        j.update(anatomy=dict(scope=scope,style='Anatomical',start=2,end=3,edge=7,detail=2,smooth=0))
        mask=hand();mask[225:301,750:805]=1
        w.temp=tempfile.TemporaryDirectory()
        with patch.object(engine,'detect',return_value=[(mask,.97)]):
            if actual:c=w.compute(j,w.temp.name,0,w.settings(),tick)
            else:
                with patch.object(anatomy,'landmarks',return_value=joints()):
                    c=w.compute(j,w.temp.name,0,w.settings(),tick)
        w.current=j
        w.reviewready(c)
        return c
    def test_hand_gaps(self):
        m=hand()
        coarse=m.copy();coarse[225:301,750:805]=1
        image=cv2.resize(np.repeat((m*220)[:,:,None],3,2),(2560,1440))
        fine=anatomy.refine(image,(0,0,1280,720),coarse,m*0,anatomy.valid(joints()),dict(edge=10,detail=2,smooth=0))
        self.assertLess(np.count_nonzero(fine!=m),np.count_nonzero(coarse!=m))
        self.assertEqual(fine[248,783],1)
        self.assertEqual(fine[241,783],0)
    def test_roi(self):
        f=next(self.src.frames(0,0))
        a,rect=engine.fit(f,1,[10,True],native=True)
        self.assertEqual(a.shape[:2],(864,1536))
        block,coords=anatomy.region(a,rect,(0,0,640,360))
        self.assertEqual(block.shape[:2],(432,768))
        self.assertEqual(coords,(0,0,640,360))
    def test_modes(self):
        w=self.studio();c=self.compute(w)
        gold=c.render(0,style='Classic').tobytes()
        for v in anatomy.VIEWS:self.assertEqual(anatomy.preview(c,0,v).size,(1280,720))
        for style in anatomy.STYLES:
            w.current['anatomy']['style']=style
            im=c.render(0);self.assertEqual(im.size,(1280,720))
            if style!='Classic':self.assertNotEqual(im.tobytes(),gold,style)
        dest=self.root/'out.mp4';c.export(dest,tick)
        self.assertEqual(media.Source(dest).times,self.src.times)
        self.assertEqual(c.render(0,style='Classic').tobytes(),gold)
    def test_range(self):
        c=self.compute(self.studio(),'Frame range')
        self.assertEqual(set(c.landmarks),{1,2})
        np.testing.assert_array_equal(c.labels(0),c.labels(0,False))
    def test_mediapipe(self):
        c=self.compute(self.studio(),'Flagged frames',True)
        self.assertEqual(len(c.flags),4)
        self.assertTrue((c.folder/'fine0.png').exists())
    def test_warnings(self):
        issues=anatomy.inspect(hand(),{15:(100,100),27:(110,120),13:(130,150)},np.ones_like(hand()))
        self.assertIn('Possible missing hand',issues)
        self.assertIn('Possible missing foot',issues)
        self.assertIn('Shape instability',issues)
    def test_brush(self):
        w=self.studio();c=self.compute(w);d=Review(w)
        d.tool.setCurrentText('Paint');d.brush.setCurrentText('Pixel');d.apply([[32,32]])
        self.assertEqual(np.asarray(c.render(0))[32,32,0],255)
        self.assertEqual(np.asarray(c.render(0))[32,33,0],0)
        d.brush.setCurrentText('Protect');d.apply([[32,32]])
        d.tool.setCurrentText('Erase');d.brush.setCurrentText('Brush');d.apply([[32,32]])
        self.assertEqual(np.asarray(c.render(0))[32,32,0],255)
        d.tool.setCurrentText('Paint');d.brush.setCurrentText('Lasso')
        d.apply([[80,80],[110,80],[110,110],[80,110]])
        self.assertEqual(np.asarray(c.render(0))[95,95,0],255)
        d.undo(False);self.assertEqual(np.asarray(c.render(0))[95,95,0],0)
        d.redo();self.assertEqual(np.asarray(c.render(0))[95,95,0],255)
        d.brush.setCurrentText('Edge');d.apply([[230,200]])
        self.assertTrue(w.current['edits'][-1]['runs']['0'])
        d.zoom.setCurrentText('800%');self.assertEqual(d.viewport(),(560,315,720,405))
        d.ghost.setCurrentIndex(3)
        tracking.validate(json.loads(json.dumps(w.current)))
        d.accept()
    def test_reverse(self):
        from types import SimpleNamespace
        rng=np.random.default_rng(9)
        a=rng.integers(0,255,(270,480),np.uint8)
        for i in range(5):cv2.imwrite(str(self.root/f'{i}.jpg'),np.roll(a,i,1))
        c=SimpleNamespace(folder=self.root,last=4,cuts={2})
        paths=tracking.propagate(c,4,[[300,300]],4,-1)
        self.assertEqual(set(paths),{'2','3','4'})
    def test_preset(self):
        w=self.studio()
        def choose():
            d=QApplication.activeModalWidget()
            for b in d.findChildren(QPushButton):
                if b.text() in ('Martial arts precision','Save settings'):b.click()
        QTimer.singleShot(20,choose)
        w.precision()
        self.assertEqual(w.jobs[0]['anatomy']['style'],'Anatomical')
        self.assertEqual(w.jobs[0]['anatomy']['smooth'],0)
        for size in ('960','1280'):
            w.sizebox.setCurrentText(size);self.assertEqual(w.editsize.currentText(),size)
    def test_frozen(self):
        base=hand()
        pts=[[783,248]]
        op=dict(mode='Protect',paths={'0':pts},radius=10,erase=False,fighter=1,frozen={'0':tracking.freeze(base,pts,10)})
        changed=tracking.corrected(np.full_like(base,2),[op],0)
        self.assertEqual(changed[248,783],1)
        self.assertEqual(changed[242,783],0)
        self.assertEqual(changed[200,783],2)
    def test_failed_track(self):
        from types import SimpleNamespace
        c=SimpleNamespace(folder=self.root,last=1,cuts=set())
        for i in (0,1):cv2.imwrite(str(self.root/f'{i}.jpg'),np.full((270,480),255*i,np.uint8))
        self.assertEqual(len(tracking.propagate(c,0,[[300,300]],1)),1)
    def test_hand_retry(self):
        from types import SimpleNamespace as NS
        class HandModel:
            def process(self,crop):
                hand=NS(landmark=[NS(x=.5,y=.5) for _ in range(21)])
                return NS(multi_hand_landmarks=[hand])
        points=joints()
        points[33:54]=[[0,0,0]]*21
        anatomy.retry_hands(HandModel(),np.zeros((1440,2560,3),np.uint8),(0,0,1280,720),hand(),points)
        self.assertEqual(len([p for p in points[33:54] if p[2]>.52]),21)
        self.assertEqual(points[33][:2],[720,270])
    def test_guide(self):
        w=self.studio()
        with patch.object(app.QDesktopServices,'openUrl',return_value=True) as opener:w.open_guide()
        self.assertTrue(opener.call_args.args[0].toLocalFile().endswith('Motion_Studio_Guide.pdf'))
