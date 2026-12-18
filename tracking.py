"""Optional CPU association and project-resident manual corrections."""
import cv2
import numpy as np
from types import SimpleNamespace
from pathlib import Path

def backend(name, persistence):
    if name == 'Lightweight':
        return None
    if name=='Norfair':
        return Norfair(persistence)
    from ultralytics.trackers import BYTETracker, BOTSORT
    args = SimpleNamespace(track_high_thresh=.25, track_low_thresh=.1,
        new_track_thresh=.25, track_buffer=persistence, match_thresh=.8,
        fuse_score=True, gmc_method='sparseOptFlow', proximity_thresh=.5,
        appearance_thresh=.8, with_reid=False)
    return {'ByteTrack': BYTETracker, 'BoT-SORT': BOTSORT}[name](args, frame_rate=30)

def associate(tracker, people, image):
    if isinstance(tracker,Norfair):return tracker.match(people)
    from ultralytics.engine.results import Boxes
    rows = []
    for p in people:
        x,y,w,h = cv2.boundingRect(p[2])
        rows.append([x,y,x+w,y+h,p[4],0])
    result = tracker.update(Boxes(np.asarray(rows,np.float32).reshape(-1,6),image.shape[:2]),image)
    return {id(people[int(row[-1])]):int(row[4]) for row in result}

def choose(people, seeds, anchors, cost):
    # Each click must land inside a distinct detection. Keep unmatched slots empty.
    from itertools import product
    options = []
    for k in (1,2):
        if str(k) in seeds:
            x,y = seeds[str(k)]
            hits = [p for p in people if p[2][y,x]]
            options.append(hits or [None])
        elif k in anchors:
            options.append([p for p in people if np.dot(anchors[k],p[1])>.48]+[None])
        else:
            options.append([None])
    def score(pair):
        return sum(5 if p is None else cost(k,p) for k,p in enumerate(pair,1))
    pairs = [pair for pair in product(*options) if pair[0] is None or pair[0] is not pair[1]]
    if not pairs:return [],[],True
    pairs.sort(key=score)
    chosen = [(k,p) for k,p in enumerate(pairs[0],1) if p is not None]
    for k,p in chosen:
        if str(k) in seeds:anchors[k]=p[1].copy()
    return [p for k,p in chosen],[k for k,p in chosen],len(pairs)>1 and score(pairs[1])-score(pairs[0])<.25

def propagate(clip, start, points, count, direction=1):
    def grey(i):
        return cv2.imread(str(clip.folder/f'{i}.jpg'),0)
    paths = {str(start):points}
    prev = grey(start)
    pts = np.array(points,np.float32).reshape(-1,1,2)*.375
    for step in range(1,count+1):
        i=start+direction*step
        if not 0<=i<=clip.last or max(i,i-direction) in clip.cuts:break
        cur = grey(i)
        nxt, ok, err = cv2.calcOpticalFlowPyrLK(prev,cur,pts,None)
        if not ok.all() or err.max()>25:
            # A second pass with smoothed tracking features suppresses JPEG noise.
            # Verify its residual against the original pixels before accepting.
            a,b=(cv2.GaussianBlur(g,(5,5),1.2) for g in (prev,cur))
            nxt,ok,err=cv2.calcOpticalFlowPyrLK(a,b,pts,None)
            if not ok.all() or err.max()>12:break
            if any(cv2.absdiff(cv2.getRectSubPix(prev,(15,15),tuple(p)),
                               cv2.getRectSubPix(cur,(15,15),tuple(q))).mean()>25
                   for p,q in zip(pts[:,0],nxt[:,0])):break
            back,valid,_=cv2.calcOpticalFlowPyrLK(b,a,nxt,None)
        else:
            back,valid,_=cv2.calcOpticalFlowPyrLK(cur,prev,nxt,None)
        if not valid.all() or np.linalg.norm(back-pts,axis=2).max()>2:break
        xy = np.rint(nxt.reshape(-1,2)/.375).astype(int)
        if (xy<0).any() or (xy>=[1280,720]).any():break
        paths[str(i)] = xy.tolist()
        prev,pts = cur,nxt
    return paths

def corrected(mask, edits, i):
    locked=np.zeros_like(mask,dtype=bool)
    for edit in edits:
        points = edit['paths'].get(str(i))
        if not points:continue
        brush = np.zeros_like(mask)
        r = edit['radius']
        mode=edit.get('mode','Brush')
        if mode=='Lasso':
            cv2.fillPoly(brush,[np.array(points,np.int32)],1)
        elif mode=='Edge':
            for y,l,h in edit.get('runs',{}).get(str(i),[]):brush[y,l:h+1]=1
        elif mode=='Pixel':
            cv2.polylines(brush,[np.array(points,np.int32)],False,1,1)
            x,y=points[0];brush[y,x]=1
        else:
            cv2.circle(brush,tuple(points[0]),r,1,-1)
            cv2.polylines(brush,[np.array(points,np.int32)],False,1,2*r)
        if mode=='Protect':
            for y,l,h,k in edit.get('frozen',{}).get(str(i),[]):
                row=mask[y,l:h+1]
                row[~locked[y,l:h+1]]=k
            locked[brush>0]=True
            continue
        brush[locked]=0
        k = edit['fighter']
        if edit['erase']:mask[(brush>0)&(mask==k)] = 0
        else:mask[brush>0] = k
    return mask

def skeleton(mask):
    # Morphological centre lines, not estimated anatomical joints.
    out = np.zeros_like(mask)
    kernel = cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
    for k in (1,2):
        a = (mask==k).astype(np.uint8)
        while a.any():
            b = cv2.erode(a,kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)
            out |= a-cv2.dilate(b,kernel)
            a = b
    return cv2.dilate(out,kernel)>0

def validate(job):
    def integer(n,a,b):
        if type(n) is not int or not a<=n<=b:raise ValueError('Invalid project number')
    def point(p):
        x,y=p
        integer(x,0,1279)
        integer(y,0,719)
    def frame(key):
        integer(int(key),0,job['hi']-job['lo'])
    import anatomy
    if 'anatomy' in job:anatomy.validate(job['anatomy'],job['hi']-job['lo']+1)
    crop,flip=job.get('view',[0,False])
    integer(crop,0,40)
    integer(job.get('persistence',6),1,120)
    if type(flip) is not bool or not .01<=job.get('confidence',.105)<=.9 or job.get('tracker','Lightweight') not in ('Lightweight','ByteTrack','BoT-SORT','Norfair'):
        raise ValueError('Invalid tracking or crop settings')
    for l,t,r,b in job.get('zones',[]):
        point((l,t));point((r,b))
    for i,seeds in job.get('seeds',{}).items():
        frame(i)
        for k,p in seeds.items():
            integer(int(k),1,2);point(p)
    for edit in job.get('edits',[]):
        integer(edit['fighter'],1,2)
        if edit.get('mode','Brush') not in ('Brush','Pixel','Lasso','Edge','Protect'):raise ValueError('Invalid stroke')
        for i,runs in edit.get('frozen',{}).items():
            frame(i)
            for y,l,h,k in runs:point((l,y));point((h,y));integer(k,0,2)
        for i,runs in edit.get('runs',{}).items():
            frame(i)
            for y,l,h in runs:point((l,y));point((h,y))
        integer(edit['radius'],1,90)
        if type(edit['erase']) is not bool:raise ValueError('Invalid brush')
        for i,points in edit['paths'].items():
            frame(i)
            for p in points:point(p)


class Norfair:
    def __init__(self,persistence):
        self.persistence=persistence
        self.reset()
    def reset(self):
        from norfair import Tracker
        self.model=Tracker(distance_function='euclidean',distance_threshold=175,
                           hit_counter_max=self.persistence,initialization_delay=0)
    def match(self,people):
        from norfair import Detection
        detections=[Detection(points=p[0][None].astype(np.float32),data=id(p)) for p in people]
        tracks=self.model.update(detections=detections)
        visible={id(d) for d in detections}
        return {t.last_detection.data:t.id for t in tracks if id(t.last_detection) in visible}


def edge_runs(image,points,radius):
    # Extend a stroke only into neighbouring pixels with similar source colour.
    area=np.zeros(image.shape[:2],np.uint8)
    for x,y in points:
        l,t=max(x-radius,0),max(y-radius,0)
        crop=image[t:y+radius+1,l:x+radius+1]
        h,w=crop.shape[:2]
        buf=np.zeros((h+2,w+2),np.uint8)
        cv2.floodFill(crop,buf,(x-l,y-t),0,(24,24,24),(24,24,24),
                      cv2.FLOODFILL_MASK_ONLY|cv2.FLOODFILL_FIXED_RANGE|4)
        disk=np.zeros((h,w),np.uint8)
        cv2.circle(disk,(x-l,y-t),radius,1,-1)
        area[t:t+h,l:l+w]|=buf[1:-1,1:-1]&disk
    rows,cols=np.nonzero(np.diff(np.pad(area,((0,0),(1,1))),axis=1))
    return [[int(y),int(a),int(b)-1] for y,a,b in zip(rows[::2],cols[::2],cols[1::2])]


def freeze(mask,points,r):
    # Store confirmed pixels compactly so re-analysis cannot change them.
    brush=np.zeros_like(mask)
    cv2.circle(brush,tuple(points[0]),r,1,-1)
    cv2.polylines(brush,[np.array(points,np.int32)],False,1,2*r)
    runs=[]
    for k in range(3):
        area=brush & (mask==k)
        rows,cols=np.nonzero(np.diff(np.pad(area,((0,0),(1,1))),axis=1))
        runs.extend([int(y),int(a),int(b)-1,k] for y,a,b in zip(rows[::2],cols[::2],cols[1::2]))
    return runs
