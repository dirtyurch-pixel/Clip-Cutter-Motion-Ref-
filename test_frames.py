import json,tempfile,unittest,zipfile,time
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
import app,frames,media
from test_studio import make,tick
from PySide6.QtWidgets import QApplication,QFileDialog,QPushButton,QDialog
from PySide6.QtCore import QTimer

class FrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
        cls.path=cls.root/'Original title.mp4';make(cls.path);cls.src=media.Source(cls.path)
        cls.q=QApplication.instance() or QApplication([]);cls.q.setStyleSheet(app.STYLE)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def studio(self):
        w=app.Studio();w.message=lambda t:None;w.show();w.imported([self.src]);w.go(1);self.q.processEvents()
        self.addCleanup(lambda:(setattr(w,'dirty',False),w.close()))
        return w
    def wait(self,w):
        until=time.monotonic()+20
        while w.busy and time.monotonic()<until:self.q.processEvents();time.sleep(.01)
        self.assertFalse(w.busy)
    def test_selection(self):
        self.assertEqual(frames.indices(3,12,'Every N frames',4),[3,7,11])
        self.assertEqual(frames.indices(3,12,'Total count',3),[3,7,12])
        self.assertEqual(frames.indices(3,3,'Total count',50),[3])
        with self.assertRaises(ValueError):frames.indices(3,2,'Total count',4)
        with self.assertRaises(ValueError):frames.indices(0,2,'Every N frames',0)
    def test_exact_png_and_transform(self):
        out=frames.extract(self.src,3,12,[3,7,12],self.root,'range',tick,[10,True])
        info=json.loads((out/'frames.json').read_text())
        self.assertEqual([x['source_frame'] for x in info['frames']],[4,8,13])
        self.assertEqual(info['stop_seconds'],self.src.times[13])
        for i in [3,7,12]:
            expected=frames.original_image(next(self.src.frames(i,i)),self.src,[10,True],'Source pixels')
            with Image.open(out/'Original'/f'frame_{i+1:08d}.png') as image:
                self.assertEqual(image.size,(256,144));np.testing.assert_array_equal(image,expected)
        self.assertTrue((out/'contact_sheet.jpg').exists())
    def test_jpeg_zip_both(self):
        class Clip:
            times=[0,1,2]
            def render(self,i):return Image.new('RGB',(1280,720),(i*70,0,0))
        out=frames.extract(self.src,4,6,[4,6],self.root,'a.b',tick,[0,False],'Both','JPEG','720p preview',Clip(),True)
        self.assertTrue(out.name.startswith('a.b_frames_'));self.assertEqual(out.suffix,'.zip')
        with zipfile.ZipFile(out) as z:
            self.assertIsNone(z.testzip());self.assertEqual(len(z.namelist()),6)
            with Image.open(z.open('Silhouette/frame_00000007.jpg')) as im:self.assertAlmostEqual(im.getpixel((0,0))[0],140,delta=2)
    def test_cancel_and_no_overwrite(self):
        folder=self.root/'cancel';folder.mkdir()
        old=folder/'keep.txt';old.write_text('keep')
        def cancel(n,*args):
            if n>=3:raise media.Stop()
        with self.assertRaises(media.Stop):frames.extract(self.src,0,9,[0,4,9],folder,'keep',cancel)
        self.assertEqual(list(folder.iterdir()),[old]);self.assertEqual(old.read_text(),'keep')
        outputs=[frames.extract(self.src,0,0,[0],folder,'keep',tick) for _ in range(2)]
        self.assertNotEqual(*outputs);self.assertTrue(all(p.exists() for p in outputs))
    def test_invalid_clip(self):
        for values in ([4,2],[2,2],[-1],[24],[]):
            with self.assertRaises(ValueError):frames.extract(self.src,0,23,values,self.root,'invalid',tick)
        with self.assertRaises(ValueError):frames.extract(self.src,0,2,[0],self.root,'invalid',tick,mode='Silhouette')
    def test_variable_rate_and_rotation(self):
        import subprocess
        path=self.root/'variable.mp4'
        make(path,['-vf',"select=not(eq(mod(n\\,3)\\,1))",'-fps_mode','vfr'])
        source=media.Source(path)
        self.assertGreater(len(set(np.diff(source.pts))),1)
        out=frames.extract(source,2,9,[2,5,9],self.root,'variable',tick)
        data=json.loads((out/'frames.json').read_text())
        self.assertEqual([x['time_seconds'] for x in data['frames']],[source.times[i] for i in [2,5,9]])
        rotated=self.root/'rotated.mp4'
        subprocess.run([media.ffmpeg(),'-loglevel','error','-display_rotation:v:0','90','-i',str(self.path),'-c','copy',str(rotated)],check=True)
        source=media.Source(rotated)
        out=frames.extract(source,0,0,[0],self.root,'rotated',tick)
        with Image.open(out/'Original/frame_00000001.png') as image:self.assertEqual(image.size,(180,320))
    def test_corrected_ai(self):
        import engine
        from test_studio import people
        with tempfile.TemporaryDirectory() as temp:
            clip=engine.Clip(self.path,temp)
            clip.options={'edits':[dict(fighter=1,paths={'0':[[600,300]]},radius=8,erase=False)]}
            clip.swaps={0}
            with patch.object(engine,'detect',return_value=people([100,900])[1]):clip.analyse(None,512,self.src,2,3,tick)
            out=frames.extract(self.src,2,3,[2,3],self.root,'corrected',tick,mode='Silhouette',clip=clip)
            with Image.open(out/'Silhouette/frame_00000003.png') as image:
                np.testing.assert_array_equal(image,clip.render(0))
                self.assertEqual(image.getpixel((600,300)),(145,145,145))
    def test_titles(self):
        meta=Path(str(self.path)+'.motion.json')
        title='Original video title: hands & footwork, 日本語'
        meta.write_text(json.dumps({'title':title}),encoding='utf8')
        try:
            self.assertEqual(media.Source(self.path).title,title)
            meta.write_text('[]');self.assertEqual(media.Source(self.path).title,self.path.name)
        finally:meta.unlink()
    def test_layout_and_library(self):
        w=self.studio()
        for width,height in [(1100,700),(1366,768),(1600,900)]:
            w.resize(width,height);self.q.processEvents()
            self.assertEqual(w.width(),width);self.assertEqual(w.height(),height)
            self.assertGreater(w.preview.width(),380);self.assertGreater(w.preview.height(),140)
            self.assertLessEqual(w.inspector.mapTo(w,w.inspector.rect().bottomRight()).x(),w.width())
        until=time.monotonic()+5
        while not w.media_cards.cache and time.monotonic()<until:self.q.processEvents();time.sleep(.01)
        self.assertIn(self.src.path,w.media_cards.cache)
        w.lo=3;w.hi=7;w.enqueue();self.assertEqual(w.queue_cards.count(),1)
        w.queue_toggle.setChecked(False);self.assertTrue(w.queue_cards.isHidden())
        w.queue_toggle.setChecked(True);w.queue_cards.setCurrentRow(0);w.copyrange()
        self.assertEqual((w.lo,w.hi),(3,7))
    def test_dialog_export(self):
        w=self.studio();w.lo=2;w.hi=7
        def choose():
            dialog=w.findChildren(QDialog)[-1]
            next(b for b in dialog.findChildren(QPushButton) if b.text()=='Save frames').click()
        folder=self.root/'dialog'
        with patch.object(QFileDialog,'getExistingDirectory',return_value=str(folder)):
            QTimer.singleShot(50,choose);frames.open_dialog(w)
        self.wait(w)
        results=list(folder.glob('*/frames.json'));self.assertEqual(len(results),1)
        info=json.loads(results[0].read_text());self.assertEqual(info['start_frame'],3);self.assertEqual(info['end_frame'],8)
    def test_preview_failure_recovery(self):
        w=self.studio();errors=[];w.message=lambda msg:errors.append(str(msg))
        def start():
            d=w.findChildren(QDialog)[-1];button=next(b for b in d.findChildren(QPushButton) if b.text()=='Preview frames')
            button.click()
            def finish():
                if w.busy:QTimer.singleShot(10,finish);return
                self.assertTrue(button.isEnabled());d.reject()
            QTimer.singleShot(10,finish)
        with patch.object(frames,'original_image',side_effect=ValueError('decode failure')):
            QTimer.singleShot(30,start);frames.open_dialog(w)
        self.assertEqual(errors,['decode failure'])
