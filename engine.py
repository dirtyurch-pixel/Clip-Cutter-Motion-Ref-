import tracking
import hashlib, os, time
from pathlib import Path
from itertools import permutations
from uuid import uuid4
os.environ.update(YOLO_OFFLINE='true', YOLO_AUTOINSTALL='false', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')
import av, cv2, numpy as np
from PIL import Image
cv2.setNumThreads(1)
WEIGHTS=Path(__file__).with_name('yolo11n-seg.pt')

def load(kind='Nano'):
    if kind=='Medium':
        weights=WEIGHTS.with_name('yolo11m-seg.pt')
        expected='eb9a06f63e2206c35d68d839b08c362429ebecf933ad54c1ad68b2fd001c17cf'
    else:
        weights=WEIGHTS
        expected='55ed65c56c91713d23e8402371c6c49a6fd84f257f7dce452e8d70e41dcbe152'
    if hashlib.sha256(weights.read_bytes()).hexdigest()!=expected:
        raise ValueError('Model check failed. Extract the original ZIP again.')
    import torch
    from ultralytics import YOLO
    torch.set_num_threads(2)
    model=YOLO(str(weights))
    model.predict(np.zeros((288,512,3),np.uint8),device='cpu',imgsz=512,verbose=False)
    torch.set_num_threads(2)
    return model

def fit(frame,sar,view=None,native=False):
    a=frame.to_ndarray(format='bgr24')
    ratio=a.shape[1]*float(sar or 1)/a.shape[0]
    if frame.rotation:
        a=np.rot90(a,round(frame.rotation/90))
        if frame.rotation%180: ratio=1/ratio
    crop,flip=(view or [0,False])
    h,w=a.shape[:2]
    x,y=int(w*crop/100),int(h*crop/100)
    a=a[y:h-y,x:w-x]
    if flip:a=a[:,::-1]
    ratio*=a.shape[1]*h/(w*a.shape[0])
    w=max(1,min(1280,round(720*ratio)))
    h=max(1,min(720,round(1280/ratio)))
    x,y=(1280-w)//2,(720-h)//2
    if native:return a,(x,y,w,h)
    canvas=np.zeros((720,1280,3),np.uint8)
    canvas[y:y+h,x:x+w]=cv2.resize(a,(w,h))
    return canvas

def detect(model,a,size,confidence=.105):
    r=model.predict(a,device='cpu',imgsz=size,classes=[0],conf=confidence,max_det=8,
                    retina_masks=True,verbose=False)[0]
    if r.masks is None: return []
    return list(zip(r.masks.data.numpy().astype(np.uint8),r.boxes.conf.numpy()))

def clean(m):
    # Keep separated limb-sized pieces, remove isolated specks.
    n,cc,stats,_=cv2.connectedComponentsWithStats(m)
    if n<=2:return m
    area=stats[:,4]
    keep=area>=max(100,area[1:].max()*.009)
    keep[0]=False
    return keep[cc].astype(np.uint8)

class Tracker:
    def __init__(self,options=None):
        self.options=options or {}
        self.persistence=self.options.get('persistence',6)
        self.fallback=False
        try:self.external=tracking.backend(self.options.get('tracker','Lightweight'),self.persistence)
        except (ImportError,OSError):
            self.external=None
            self.fallback=True
        self.links={}
        self.locked=False
        self.tracks={}
        self.anchors={}
        self.last=None
    def run(self,a,items,i):
        thumb=cv2.resize(a,(80,45),interpolation=cv2.INTER_AREA)
        delta=cv2.absdiff(thumb,self.last) if self.last is not None else np.zeros_like(thumb)
        cut=delta.mean()>34 or (delta.mean()>22 and np.mean(delta>24)>.42)
        self.last=thumb
        if cut:
            self.tracks.clear()
            self.links.clear()
            if self.external:self.external.reset()
        self.tracks={k:v for k,v in self.tracks.items() if i-v[0]<=self.persistence}
        people=[]
        for m,conf in items:
            area=cv2.countNonZero(m)
            if area<900:continue
            x,y,w,h=cv2.boundingRect(m)
            pos=np.array([x+w*.5,y+h*.5])
            if any(l<=pos[0]<=r and t<=pos[1]<=b for l,t,r,b in self.options.get('zones',[])):continue
            hist=cv2.calcHist([a],[0,1,2],m,[8]*3,[0,256]*3).flatten()
            hist=cv2.GaussianBlur(hist.reshape(64,8),(3,1),.65).ravel()
            hist=np.sqrt(hist/hist.sum())
            people.append((pos,hist,m,area*float(conf),conf,area))
        people.sort(key=lambda p:-p[3])
        selected=[]
        for p in people:
            if selected and p[5]<selected[0][5]*.048:continue
            if selected and cv2.countNonZero(cv2.bitwise_and(p[2],selected[0][2]))>.65*min(p[5],selected[0][5]):continue
            if p[4]<.20 and (not self.tracks or p[5]<7000):continue
            selected.append(p)
            if len(selected)==2:break
        selected.sort(key=lambda p:p[0][0])
        links=tracking.associate(self.external,people,a) if self.external else {}
        def cost(k,p):
            bonus=.75 if self.links.get(k,-1)==links.get(id(p)) else 0
            anchor=1-np.dot(p[1],self.anchors[k]) if k in self.anchors else .48
            if k not in self.tracks:return .64-bonus+1.6*anchor
            t,pos,hist,vel=self.tracks[k]
            dist=np.linalg.norm(p[0]-pos-vel*min(3,i-t))
            return -bonus+min(1.1,dist/480)+.85*(1-np.dot(hist,p[1]))+1.6*anchor
        opts=list(permutations([1,2],len(selected)))
        scores=[sum(cost(k,p) for k,p in zip(opt,selected)) for opt in opts]
        ids=opts[int(np.argmin(scores))]
        uncertain=len(scores)>1 and abs(scores[0]-scores[1])<.19
        seeds=self.options.get('seeds',{}).get(str(i),{})
        if seeds and not self.locked:
            self.anchors.clear()
            self.tracks.clear()
            self.locked=True
        if self.locked:
            selected,ids,uncertain=tracking.choose(people,seeds,self.anchors,cost)
        labels=np.zeros(a.shape[:2],np.uint8)
        self.unfiltered=np.zeros_like(labels) if self.options.get("anatomy",{}).get("scope","Off")!="Off" else None
        for k,person in sorted(zip(ids,selected),key=lambda pair:pair[1][4]):
            pos,hist,m,_,conf,area=person
            if id(person) in links:self.links[k]=links[id(person)]
            if k not in self.anchors and len(selected)==2 and conf>.4:
                self.anchors[k]=hist.copy()
            vel=np.zeros(2)
            if k in self.tracks:
                t,old,h,v=self.tracks[k]
                vel=.55*v+.45*(pos-old)/(i-t)
                hist=.8*h+.2*hist
                hist/=max(1e-6,np.linalg.norm(hist))
            self.tracks[k]=(i,pos,hist,vel)
            if self.unfiltered is not None:self.unfiltered[m>0]=k
            labels[clean(m)>0]=k
        reason=''
        if len(selected)!=2:reason=f'{len(selected)} of 2 detected'
        elif cut:reason='Camera cut'
        elif uncertain:reason='Check identities'
        elif min(p[4] for p in selected)<.4:reason='Low confidence'
        elif len(people)>2 and sorted([p[3] for p in people])[-3]>.35*min(p[3] for p in selected):reason='Extra people'
        if self.fallback and i==0:reason+=' Optional tracker unavailable. Using Lightweight.'
        if len(selected)==2 and cv2.countNonZero(cv2.bitwise_and(selected[0][2],selected[1][2]))>.12*min(p[5] for p in selected):
            reason+=' Check overlap'
        grey=cv2.cvtColor(cv2.resize(a,(320,180),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2GRAY)
        return labels,grey,cut,reason

GRID=np.stack(np.meshgrid(np.arange(320),np.arange(180)),axis=2).astype(np.float32)
def align(center,other,dis=None):
    flow=dis.calc(center,other[1],None) if dis is not None else cv2.calcOpticalFlowFarneback(center,other[1],None,.5,3,13,3,5,1.1,0)
    coords=GRID+flow
    grey=cv2.remap(other[1],coords,None,cv2.INTER_LINEAR)
    m=cv2.remap(other[0],coords*4+1.5,None,cv2.INTER_NEAREST)
    m[cv2.absdiff(center,grey)>26]=0
    return m

def refine(left,mid,right,dis=None):
    labels,grey,cut,note=mid
    if left is None or right is None or cut or right[2]:return labels,note
    # Only repair gaps supported by BOTH neighbouring frames after motion alignment.
    before,after=align(grey,left,dis),align(grey,right,dis)
    agree=(before==after)&(before!=0)
    low=cv2.resize(labels,(320,180),interpolation=cv2.INTER_NEAREST)
    inverse=agree & (low!=0) & (low!=before)
    if inverse.sum()>max(300,.78*np.count_nonzero(low)):
        return labels,'Check possible reversal'
    fill=cv2.resize(np.where(agree,before,0).astype(np.uint8),(1280,720),interpolation=cv2.INTER_NEAREST)
    mask=(labels==0)&(fill>0)
    out=labels.copy()
    out[mask]=fill[mask]
    if mask.sum()>max(5000,.08*cv2.countNonZero(labels)):note='Check recovered area'
    # Remove detached islands introduced by motion repair.
    for k in (1,2):
        channel=(out==k).astype(np.uint8)
        if not channel.any():continue
        kept=clean(channel)
        out[(channel>0)&(kept==0)]=0
    out=cv2.medianBlur(out,5)
    out[labels!=0]=labels[labels!=0]
    return out,note

class Clip:
    def __init__(self,path,folder):
        self.path=Path(path)
        self.folder=Path(folder)
        self.times=[]
        self.flags={}
        self.swaps=set()
        self.first=0
        self.last=None
        self.repair=True;self.options={};self.cuts=set();self.landmarks={}
    colours=('#ffffff','#919191','#000000')
    def analyse(self,model,size,src,lo,hi,tick):
        self.src=src;self.offset=lo;self.cached_index=-1
        tracker=Tracker(self.options)
        dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST) if self.options.get('flow')=='DIS' else None
        start=time.perf_counter()
        self.rate,self.base=src.rate,src.base
        self.total=hi-lo+1
        self.end=(src.pts+[src.end])[hi+1]-src.pts[lo]
        left=mid=None
        def finish(index,right):
            output,note=refine(left,mid,right,dis) if self.repair else (mid[0],mid[3])
            if index in self.cuts and 'Camera cut' not in note:note+=' Camera cut'
            if not output.any() and not note.startswith('0 of'):note='0 of 2 detected '+note
            if note:self.flags[index]=note
            Image.fromarray(output).save(self.folder/f'{index}.png',compress_level=1)
            self.speed=(index+1)/(time.perf_counter()-start)
            tick(index+1,self.total,f'AI  /  {self.speed:.2f} fps  /  {round((self.total-index-1)/self.speed)} s left')
        with av.open(self.path.as_posix()) as container:
            sar=container.streams.video[0].sample_aspect_ratio
        for i,f in enumerate(src.frames(lo,hi)):
            a=fit(f,sar,self.options.get("view"))
            current=tracker.run(a,detect(model,a,size,self.options.get('confidence',.105)),i)
            if tracker.unfiltered is not None:
                Image.fromarray(tracker.unfiltered).save(self.folder/f'detail{i}.png',compress_level=1)
            if current[2]:self.cuts.add(i)
            Image.fromarray(cv2.resize(a,(480,270))[:,:,::-1]).save(self.folder/f'{i}.jpg',quality=86)
            self.times.append(f.pts-src.pts[lo])
            if mid is not None:finish(i-1,current)
            left,mid=mid,current
        self.last=len(self.times)-1
        finish(self.last,None)
        if self.options.get('anatomy',{}).get('scope','Off')!='Off':
            import anatomy
            anatomy.process(self,src,lo,tick)
            self.speed=len(self.times)/max(.001,time.perf_counter()-start)
    def original(self,i):
        if self.cached_index!=i:
            f=next(self.src.frames(self.offset+i,self.offset+i))
            self.cached_image=Image.fromarray(fit(f,self.src.sar,self.options.get('view'))[:,:,::-1])
            self.cached_index=i
        return self.cached_image.copy()
    def labels(self,i,fine=True):
        path=self.folder/f'fine{i}.png'
        if not fine or not path.exists():path=self.folder/f'{i}.png'
        with Image.open(path) as im:return np.array(im)
    def render(self,i,debug=False,style=None):
        from PIL import ImageColor
        from anatomy import style_image
        if style is None:style=self.options.get('anatomy',{}).get('style','Classic')
        mask=tracking.corrected(self.labels(i,style!='Classic'),self.options.get('edits',[]),i)
        im=Image.fromarray(mask)
        a,b,bg=self.colours
        if sum(j<=i for j in self.swaps)%2:a,b=b,a
        im.putpalette([n for colour in (bg,a,b) for n in ImageColor.getrgb(colour)])
        rgb=im.convert('RGB')
        if style not in ('Classic','Anatomical'):rgb=style_image(rgb,mask,self.landmarks.get(i,{}),style)
        if debug:
            pixels=np.array(rgb)
            pixels[tracking.skeleton(mask)]=(0,230,190)
            rgb=Image.fromarray(pixels)
        return rgb
    def export(self,path,tick):
        path=Path(path)
        if path.resolve()==self.path.resolve() or (path.exists() and path.samefile(self.path)):
            raise ValueError('Choose a separate output file.')
        tmp=path.with_name(uuid4().hex+'.mp4')
        try:
            last=self.last if self.last is not None else len(self.times)-1
            if not 0<=self.first<=last<len(self.times):raise ValueError('Check the trim range')
            start=self.times[self.first]
            times=[t-start for t in self.times[self.first:last+1]]
            end=(self.times[last+1] if last+1<len(self.times) else self.end)-start
            ends=times[1:]+[end]
            durations={p:e-p for p,e in zip(times,ends)}
            with av.open(str(tmp),'w',options={'movflags':'+faststart'}) as out:
                s=out.add_stream('libx264',rate=self.rate)
                s.width,s.height,s.pix_fmt=1280,720,'yuv420p'
                s.time_base=s.codec_context.time_base=self.base
                s.options={'crf':'15','preset':'veryfast','bf':'0','threads':'2'}
                def write(packets):
                    for p in packets:
                        p.duration=durations[p.pts]
                        out.mux(p)
                for i,t in enumerate(times):
                    frame=av.VideoFrame.from_image(self.render(i+self.first).convert('RGB'))
                    frame.pts,frame.time_base=t,self.base
                    write(s.encode(frame))
                    tick(i+1,len(times))
                write(s.encode())
            with av.open(str(tmp)) as check:
                stream=check.streams.video[0]
                actual=[p.pts*stream.time_base for p in check.demux(stream) if p.pts is not None]
                if actual!=[t*self.base for t in times] or stream.duration*stream.time_base!=end*self.base:
                    raise ValueError('Timing verification failed. Output was not saved.')
            os.replace(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)

if __name__=='__main__':
    print('Checking the model on this CPU...',flush=True)
    load()
    av.codec.Codec('libx264','w')
    print('CPU and video encoder checks passed.')
