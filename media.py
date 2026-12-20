from pathlib import Path
import os,sys,re,time,tempfile,shutil,subprocess,json,bisect
from urllib.parse import urlsplit,parse_qs
from uuid import uuid4
import av,cv2,numpy as np
from PIL import Image
import imageio_ffmpeg

class Stop(Exception):pass

def safe(name):
    s=re.sub(r'[^\w .()-]+','_',str(name)).strip(' .')[:70].strip(' .')
    return s or 'Exchange'

class Source:
    def __init__(self,path):
        self.path=str(Path(path).resolve())
        self.title=Path(self.path).name
        try:
            metadata=Path(self.path+'.motion.json')
            if metadata.stat().st_size<65536:
                title=json.loads(metadata.read_text(encoding='utf8')).get('title')
                if isinstance(title,str) and title.strip():self.title=title.strip()[:1000]
        except (OSError,ValueError,TypeError,AttributeError):pass
        with av.open(self.path) as v:
            s=v.streams.video[0]
            self.sar=s.sample_aspect_ratio
            self.base=s.time_base
            self.rate=s.average_rate or s.guessed_rate or 25
            self.audio=bool(v.streams.audio)
            self.wh=(s.width,s.height)
            self.pts=sorted(p.pts for p in v.demux(s) if p.pts is not None)
            if not self.pts or len(self.pts)!=len(set(self.pts)):raise ValueError('Cannot index this video. Try a standard MP4.')
            self.end=self.pts[0]+(s.duration or 0)
            if self.end<=self.pts[-1]:self.end=self.pts[-1]+round(1/self.rate/self.base)
        self.n=len(self.pts)
        self.times=[float((p-self.pts[0])*self.base) for p in self.pts+[self.end]]
    def frames(self,start,end):
        if not 0<=start<=end<self.n:raise ValueError('Invalid frame range')
        with av.open(self.path) as v:
            s=v.streams.video[0]
            if start:v.seek(self.pts[start],stream=s,backward=True)
            i=start
            for f in v.decode(s):
                if f.pts is None or f.pts<self.pts[start]:continue
                if f.pts!=self.pts[i]:raise ValueError('Could not seek accurately. Try a standard MP4.')
                yield f
                if i==end:return
                i+=1
            raise ValueError('Video ended early')
    def detect_cuts(self,lo,hi,threshold,tick):
        cuts=[lo]
        if threshold=='adaptive':
            from scenedetect import AdaptiveDetector
            detector=AdaptiveDetector(min_scene_len=1)
            for i,f in enumerate(self.frames(lo,hi),lo):
                image=f.reformat(width=320,height=180,format='bgr24').to_ndarray()
                for j in detector.process_frame(i,image):
                    if self.times[j]-self.times[cuts[-1]]>=.32 and self.times[hi+1]-self.times[j]>=.32:
                        cuts.append(j)
                if (i-lo)%5==0:tick(i-lo+1,hi-lo+1,'PySceneDetect adaptive scan')
            return list(zip(cuts,[j-1 for j in cuts[1:]]+[hi]))
        last=None
        for i,f in enumerate(self.frames(lo,hi),lo):
            a=f.reformat(width=96,height=54,format='rgb24').to_ndarray()
            if last is not None:
                delta=cv2.absdiff(a,last)
                if delta.mean()>=threshold and (delta>24).mean()>.32 and self.times[i]-self.times[cuts[-1]]>=.32 and self.times[hi+1]-self.times[i]>=.32:
                    cuts.append(i)
            last=a
            if i%5==0:tick(i-lo+1,hi-lo+1,'Scanning for cuts')
        return list(zip(cuts,[k-1 for k in cuts[1:]]+[hi]))

def video_url(url):
    u=urlsplit(url.strip())
    host=u.hostname or ''
    if u.scheme not in ('https','http') or host not in ('youtube.com','www.youtube.com','music.youtube.com','m.youtube.com','youtu.be'):
        raise ValueError('Use a single YouTube video link.')
    parts=u.path.strip('/').split('/')
    key=parts[0] if host=='youtu.be' else (parts[1] if parts[0] in ('shorts','live','embed') and len(parts)>1 else parse_qs(u.query).get('v',[''])[0])
    if not re.fullmatch('[A-Za-z0-9_-]{11}',key):raise ValueError('Paste the full link for one video.')
    return 'https://www.youtube.com/watch?v='+key

def ffmpeg():
    return imageio_ffmpeg.get_ffmpeg_exe()

def run(args,tick,msg):
    with tempfile.TemporaryDirectory() as logs, open(Path(logs)/'progress.log','wb') as log:
        def suffix():
            with open(log.name,'rb') as reader:
                reader.seek(max(0,os.path.getsize(log.name)-3000))
                return reader.read().decode('utf8','replace').strip()
        p=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            while p.poll() is None:
                time.sleep(.2)
                matches=re.findall(r'\[download\]\s+([\d.]+)%',suffix())
                if matches:tick(int(float(matches[-1])),100,msg)
                else:tick(0,0,msg)
        finally:
            if p.poll() is None:
                if os.name=='nt':
                    subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True)
                else:p.terminate()
                p.wait()
        result=suffix()
        if p.returncode:raise ValueError(re.sub(r'https?://\S+', '[link]', result)[-900:] or 'The video tool stopped unexpectedly.')
        return result

def download(url,folder,tick):
    url=video_url(url)
    d=Path(folder)
    d.mkdir(exist_ok=True,parents=True)
    tools=Path(os.environ.get('MOTION_TOOLS',Path(__file__).resolve().parent/'.tools'))/'Scripts'
    py=tools/'python.exe' if os.name=='nt' else Path(sys.executable)
    with tempfile.TemporaryDirectory(dir=d) as tmp:
        binary=Path(tmp)/('ffmpeg.exe' if os.name=='nt' else 'ffmpeg')
        shutil.copy2(ffmpeg(),binary)
        cmd=[str(py),'-m','yt_dlp','--ignore-config','--no-playlist','--newline','--progress-delta','1','--no-simulate','--write-info-json','--restrict-filenames','--windows-filenames','--socket-timeout','20','--retries','2','--ffmpeg-location',str(binary),'-f','bv[height<=1080][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv[height<=1080]+ba/b','--merge-output-format','mp4','--remux-video','mp4','-o',str(Path(tmp)/'%(title).75s_%(id)s.%(ext)s'),url]
        try:run(cmd,tick,'Downloading from YouTube')
        except ValueError as exc:
            if '403' in str(exc):raise ValueError('YouTube declined the download (HTTP 403). Try Update YouTube.cmd or use Add videos with a local copy.') from exc
            raise
        videos=list(Path(tmp).glob('*.mp4'))
        if len(videos)!=1:raise ValueError('Could not produce a single MP4. Try importing a local copy.')
        target=d/(safe(videos[0].stem)+'_'+uuid4().hex[:5]+'.mp4')
        info=next(Path(tmp).glob('*.info.json'),None)
        title=json.loads(info.read_text(encoding='utf8')).get('title') if info else None
        videos[0].replace(target)
        if isinstance(title,str):
            try:Path(str(target)+'.motion.json').write_text(json.dumps({'title':title},ensure_ascii=False),encoding='utf8')
            except OSError:pass
        return str(target)

def original(src,lo,hi,dest,tick,view=None):
    # Keep original resolution and any source audio, with exact decoded video boundaries.
    dest=Path(dest)
    if dest.resolve()==Path(src.path).resolve() or (dest.exists() and dest.samefile(src.path)):
        raise ValueError('Choose a separate output file.')
    temp=dest.with_name(uuid4().hex+'.mp4')
    try:
        a,b=src.times[lo],src.times[hi+1]
        with av.open(src.path) as v:
            offset=float(src.pts[0]*src.base)-(v.start_time or 0)/1000000
        start=max(0,a+offset)
        args=[ffmpeg(),'-loglevel','error','-nostdin','-ss',str(start),'-i',src.path,'-t',str(b-a),'-map','0:v:0','-map','0:a:0?','-c:a','aac','-c:v','libx264','-threads','2','-preset','veryfast','-crf','16','-fps_mode','passthrough','-enc_time_base:v','demux','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-pix_fmt','yuv420p','-movflags','+faststart',str(temp)]
        crop,flip=view or [0,False]
        idx=args.index('-vf')+1
        if flip:args[idx]='hflip,'+args[idx]
        if crop:args[idx]=f'crop=iw-2*trunc(iw*{crop}/100):ih-2*trunc(ih*{crop}/100):exact=1,'+args[idx]
        run(args,tick,'Encoding original footage')
        def verified():
            check=Source(temp)
            if check.n!=hi-lo+1 or (src.audio and not check.audio):return False
            tolerance=max(float(check.base),float(src.base))+.00001
            return all(abs(check.times[i]-(src.times[lo+i]-a))<=tolerance for i in range(check.n))
        if not verified():
            temp.unlink()
            args[args.index('-ss')+1]='0'
            pos=args.index('-t')
            del args[pos:pos+2]
            idx=args.index('-vf')+1
            args[idx]=f'trim=start_frame={lo}:end_frame={hi+1},setpts=PTS-STARTPTS,'+args[idx]
            if src.audio:args[-1:-1]=['-af',f'atrim=start={start}:duration={b-a},asetpts=PTS-STARTPTS']
            run(args,tick,'Checking frame boundaries')
            if not verified():raise ValueError('Original trim failed frame count, timestamp or audio checks.')
        temp.replace(dest)
    finally:temp.unlink(missing_ok=True)
