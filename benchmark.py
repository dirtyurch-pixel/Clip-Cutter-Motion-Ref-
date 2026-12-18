"""Optional local CPU smoke comparison. No media is downloaded or exported."""
import engine
import time
import numpy as np
import cv2
import ultralytics
from pathlib import Path
a=cv2.imread(str(Path(ultralytics.__file__).parent/'assets/zidane.jpg'))
if a is None:raise RuntimeError('The Ultralytics sample image is missing.')
for model in ['Nano','Medium']:
 m=engine.load(model)
 for name in ['Lightweight','ByteTrack','BoT-SORT']:
    t=engine.Tracker(dict(tracker=name))
    if t.fallback:print(name,"unavailable");continue
    start=time.perf_counter()
    counts=[];flips=0;last=None;stability=[]
    for i in range(12):
        frame=np.roll(a,i*2,1)
        lab,*_=t.run(frame,engine.detect(m,frame,512),i)
        counts.append(len(set(np.unique(lab))-{0}))
        if last is not None:
            moved=np.roll(last,2,1)
            union=(lab>0)|(moved>0)
            stability.append(np.mean(lab[union]==moved[union]))
            flips+=int(np.sum((lab!=moved)&(lab>0)&(moved>0))>union.sum()/2)
        last=lab
    print(model,name,round(12/(time.perf_counter()-start),2),24-sum(counts),flips,round(np.mean(stability),3),flush=True)
