"""RTMPose-M, 17 COCO landmarks per selected mask. Review only."""
import hashlib
import json
import os
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4
import cv2
import numpy as np
from PIL import Image, ImageDraw
import tracking
from engine import fit

URL=('https://raw.githubusercontent.com/shilu-stha/rtmpose-onnx-example/'
     '7f45b733dbe1b371ab37634044414bacd202767e/model/20230831/rtmpose_onnx/'
     'rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504/end2end.onnx')
DIGEST='5c0a4bf67953e6d2ac43ce15e77dc9d5d354ae18430a47d2c5963a7bc5683e3c'
PATH=Path(__file__).with_name('rtmpose-m.onnx')
JOINTS=('nose left_eye right_eye left_ear right_ear left_shoulder right_shoulder '
        'left_elbow right_elbow left_wrist right_wrist left_hip right_hip '
        'left_knee right_knee left_ankle right_ankle').split()
EDGES=[(0,1),(0,2),(1,3),(2,4),(5,6),(5,7),(7,9),(6,8),(8,10),
       (5,11),(6,12),(11,12),(11,13),(12,14),(13,15),(14,16)]

def weights(tick):
    if not PATH.exists():
        temp=PATH.with_name(uuid4().hex+'.part')
        try:
            with urlopen(URL,timeout=25) as src, temp.open('xb') as out:
                while block:=src.read(262144):
                    out.write(block)
                    if out.tell()>54330655:raise ValueError('Unexpected pose model size')
                    tick(out.tell(),54330655,'Downloading RTMPose')
            if hashlib.sha256(temp.read_bytes()).hexdigest()!=DIGEST:
                raise ValueError('Incomplete or unrecognised pose download')
            os.replace(temp,PATH)
        finally:temp.unlink(missing_ok=True)
    if hashlib.sha256(PATH.read_bytes()).hexdigest()!=DIGEST:
        raise ValueError('Unrecognised rtmpose-m.onnx. Move it out of this folder and retry.')
    return PATH

def session(path):
    import onnxruntime as ort
    config=ort.SessionOptions()
    config.intra_op_num_threads=2
    config.inter_op_num_threads=1
    return ort.InferenceSession(str(path),sess_options=config,providers=['CPUExecutionProvider'])

def estimate(model,bgr,mask):
    result={}
    for k in (1,2):
        x,y,w,h=cv2.boundingRect((mask==k).astype('uint8'))
        if min(w,h)<8:continue
        scale=1.25*max(w/192,h/256)
        x0,y0=x+w/2-96*scale,y+h/2-128*scale
        transform=np.array([[scale,0,x0],[0,scale,y0]],np.float32)
        crop=cv2.warpAffine(bgr,transform,(192,256),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
        rgb=crop[:,:,::-1].astype(np.float32)
        rgb-=(123.675,116.28,103.53)
        rgb/=(58.395,57.12,57.375)
        xs,ys=model.run(['simcc_x','simcc_y'],{'input':np.ascontiguousarray(rgb.transpose(2,0,1)[None])})
        scores=np.minimum(xs[0].max(1),ys[0].max(1))
        points=np.stack([x0+xs[0].argmax(1)*scale/2,y0+ys[0].argmax(1)*scale/2,scores],axis=1)
        result[str(k)]=np.round(points,4).tolist()
    return result

def analyse(src,job,clip,tick):
    model=session(weights(tick))
    frames=[]
    for i,f in enumerate(src.frames(job['lo'],job['lo']+clip.last)):
        tick(i,clip.last+1,'Estimating joints on CPU')
        with Image.open(clip.folder/f'{i}.png') as im:
            mask=tracking.corrected(np.array(im),job.get('edits',[]),i)
        joints=estimate(model,fit(f,src.sar,job.get('view')),mask)
        frames.append(dict(source_frame=job['lo']+i+1,seconds=src.times[job['lo']+i],masks=joints))
    return dict(joints=JOINTS,coordinates='1280x720 pixels, x y score, mask IDs before swaps',frames=frames)

def overlay(im,frame):
    im=im.copy()
    d=ImageDraw.Draw(im)
    for k,points in frame['masks'].items():
        colour='#04d3c2' if k=='1' else '#ff923e'
        valid={i:(x,y) for i,(x,y,s) in enumerate(points) if s>=.35 and 0<=x<1280 and 0<=y<720}
        for a,b in EDGES:
            if a in valid and b in valid:d.line([valid[a],valid[b]],colour,6)
        for x,y in valid.values():d.ellipse((x-6,y-6,x+6,y+6),fill=colour,outline='#101827',width=2)
    return im
