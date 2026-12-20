"""Single-video yt-dlp jobs. Keep verified full files separate from local trims."""
import bisect,hashlib,json,os,re,shutil,sys,tempfile
from pathlib import Path
from uuid import uuid4
from media import Source,original,run,video_url,ffmpeg,safe,Stop
import av

def command():
    tools=Path(os.environ.get('MOTION_TOOLS',Path(__file__).resolve().parent/'.tools'))
    py=tools/'Scripts/python.exe' if os.name=='nt' else sys.executable
    return [str(py),'-m','yt_dlp','--ignore-config','--no-playlist','--socket-timeout','20','--retries','2','--extractor-retries','2','--no-colors']

def metadata(data):
    formats={}
    for f in data.get('formats',[]):
        h=f.get('height') or 0
        code=str(f.get('format_id',''))
        if not 360<=h<=2160 or f.get('has_drm') or f.get('vcodec') in (None,'none') or not re.fullmatch(r'[\w.-]+',code):continue
        size=f.get('filesize') or f.get('filesize_approx')
        desc=f"{h}p   {f.get('fps') or '?'} fps   {f.get('ext')}   {round(size/1e6) if size else '?'} MB   #{code}"
        formats[desc]=code+('+ba' if f.get('acodec')=='none' else '')
    return data.get('title','Untitled'),data.get('duration'),[(c['start_time'],c.get('title','')) for c in data.get('chapters') or []],formats

def details(url,tick):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)
        run(command()+['--skip-download','--write-info-json','--write-thumbnail','-o',str(path/'item.%(ext)s'),video_url(url)],tick,'Fetching video details')
        data=json.loads((path/'item.info.json').read_text(encoding='utf8'))
        image=next((p.read_bytes() for p in path.glob('item.*') if p.suffix in ('.jpg','.webp','.png') and p.stat().st_size<8000000),None)
        return metadata(data),image

def seconds(s):
    parts=s.strip().split(':')
    if not re.fullmatch(r'(?:\d+:){0,2}\d+(?:\.\d+)?',s.strip()) or any(float(x)>=60 for x in parts[1:]):
        raise ValueError('Use seconds or hh:mm:ss.sss')
    return sum(float(x)*60**i for i,x in enumerate(reversed(parts)))

def ranges(text):
    result=[]
    for line in text.splitlines():
        if not line.strip():continue
        a,b=map(seconds,line.split('-'))
        if b<=a:raise ValueError('End must follow Start.')
        if [a,b] not in result:result.append([a,b])
    return result

def bounds(src,a,b):
    if not 0<=a<b<=src.times[-1]+.001:raise ValueError('Check the range against the downloaded duration.')
    def nearest(t):
        j=bisect.bisect_left(src.times,t)
        return min((max(0,j-1),min(src.n,j)),key=lambda i:abs(src.times[i]-t))
    lo,stop=nearest(a),nearest(b)
    if stop<=lo:raise ValueError('Range is shorter than a frame.')
    return lo,stop-1

AUTO='bv[height<=1080][ext=mp4]+ba[ext=m4a]/b[height<=1080][ext=mp4]/bv[height<=1080]+ba/b[height<=1080]'
def fetch(job,folder,tick):
    url=video_url(job['url'])
    audio=job['format']=='ba/b'
    key=hashlib.sha256((url+':'+job['format']).encode()).hexdigest()[:24]
    root=Path(folder)
    cache=root/'.motion-parts'/key
    cache.mkdir(parents=True,exist_ok=True)
    suffix='.m4a' if audio else '.mp4'
    with tempfile.TemporaryDirectory() as folder:
        binary=Path(folder)/('ffmpeg.exe' if os.name=='nt' else 'ffmpeg')
        shutil.copy2(ffmpeg(),binary)
        opts=['-x','--audio-format','m4a'] if audio else ['--merge-output-format','mp4','--remux-video','mp4']
        args=command()+['--write-info-json','--newline','--continue','--progress-delta','1','--ffmpeg-location',str(binary),'-f',job['format'],*opts,'-o',str(cache/'media.%(ext)s'),url]
        try:run(args,tick,'Downloading full source for local trim' if job['ranges'] else 'Downloading')
        except ValueError as e:
            if '403' in str(e):raise ValueError('HTTP 403. Try Update YouTube.cmd or use a permitted local copy.') from e
            raise
    file=cache/('media'+suffix)
    try:
        if audio:
            with av.open(str(file)) as reader:
                if not reader.streams.audio or reader.streams.video:raise ValueError('Invalid audio result')
                next(reader.decode(audio=0))
        else:
            src=Source(file)
            next(src.frames(0,0))
            next(src.frames(src.n-1,src.n-1))
    except Exception as e:
        if file.exists():file.rename(cache/(uuid4().hex+'.invalid'))
        raise ValueError('Missing or unreadable output. Retry or import a local file.') from e
    try:title=json.loads((cache/'media.info.json').read_text(encoding='utf8')).get('title')
    except (OSError,ValueError):title=None
    def remember_title(dest):
        if isinstance(title,str):
            try:Path(str(dest)+'.motion.json').write_text(json.dumps({'title':title},ensure_ascii=False),encoding='utf8')
            except OSError:pass
    name=safe(job['name'] or url[-11:])+'_'+uuid4().hex[:8]
    if not job['ranges']:
        dest=root/(name+suffix)
        file.replace(dest)
        remember_title(dest)
        return [str(dest)]
    cuts=[bounds(src,*ab) for ab in job['ranges']]
    outputs=[]
    with tempfile.TemporaryDirectory(dir=root) as temp:
        for i,(lo,hi) in enumerate(cuts,1):
            out=Path(temp)/f'{name}_{i:02}.mp4'
            original(src,lo,hi,out,tick)
            check=Source(out)
            if check.n!=hi-lo+1 or (src.audio and not check.audio):raise ValueError('Trim verification failed.')
            outputs.append(out)
        for out in outputs:
            out.replace(root/out.name);remember_title(root/out.name)
    file.unlink(missing_ok=True)
    return [str(root/out.name) for out in outputs]
