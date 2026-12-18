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

def propagate(clip, start, points, count):
    def grey(i):
        return cv2.imread(str(clip.folder/f'{i}.jpg'),0)
    paths = {str(start):points}
    prev = grey(start)
    pts = np.array(points,np.float32).reshape(-1,1,2)*.375
    for i in range(start+1,min(start+count,clip.last)+1):
        if i in clip.cuts:break
        cur = grey(i)
        nxt, ok, err = cv2.calcOpticalFlowPyrLK(prev,cur,pts,None)
        if not ok.all() or err.max()>25:break
        back, valid, _ = cv2.calcOpticalFlowPyrLK(cur,prev,nxt,None)
        if not valid.all() or np.linalg.norm(back-pts,axis=2).max()>2:break
        xy = np.rint(nxt.reshape(-1,2)/.375).astype(int)
        if (xy<0).any() or (xy>=[1280,720]).any():break
        paths[str(i)] = xy.tolist()
        prev,pts = cur,nxt
    return paths

def corrected(mask, edits, i):
    for edit in edits:
        points = edit['paths'].get(str(i))
        if not points:continue
        brush = np.zeros_like(mask)
        r = edit['radius']
        cv2.circle(brush,tuple(points[0]),r,1,-1)
        cv2.polylines(brush,[np.array(points,np.int32)],False,1,2*r)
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
