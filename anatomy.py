"""Optional native-pixel refinement. Geometry guides the search, never fills a limb."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

STYLES=['Classic','Anatomical','Internal contour','Shaded limbs','Colour-coded anatomy','Skeleton','Hand emphasis']
VIEWS=['Output','Original','Standard','Anatomical','Skeleton','Outline','Transparent overlay','Difference','Hand detail','Foot detail','Split screen']
SCOPES=['Off','Every frame','Flagged frames','Frame range']
ARMS=[(11,13),(13,15),(12,14),(14,16)]
LEGS=[(23,25),(25,27),(24,26),(26,28)]
BODY=ARMS+LEGS+[(11,12),(11,23),(12,24),(23,24),(27,29),(29,31),(28,30),(30,32)]
FINGERS=[(base+a,base+b) for base in (33,54) for j in (1,5,9,13,17)
         for a,b in ((0,j),(j,j+1),(j+1,j+2),(j+2,j+3))]
HANDS=[15,16,17,18,19,20,21,22]+list(range(33,75))
FEET=[27,28,29,30,31,32]

def validate(opts,length):
    if opts.get('scope','Off') not in SCOPES or opts.get('style','Classic') not in STYLES:
        raise ValueError('Invalid anatomy options')
    for key,default,lo,hi in [('edge',6,0,16),('smooth',1,0,3),('detail',6,1,100),('start',1,1,length),('end',length,1,length)]:
        v=opts.get(key,default)
        if type(v)!=int or not lo<=v<=hi:raise ValueError('Invalid anatomy setting: '+key)
    if opts.get('start',1)>opts.get('end',length):raise ValueError('Start must precede End')

def valid(points):
    return {i:(int(round(x)),int(round(y))) for i,(x,y,s) in enumerate(points)
            if s>=.52 and 0<=x<1279.5 and 0<=y<719.5}

def region(native,rect,box):
    """Map a 720p rectangle into the rotated, cropped source before reduction."""
    ox,oy,w,h=rect
    x,y,r,b=box
    a=max(0,x-ox);t=max(0,y-oy);u=min(w,r-ox);v=min(h,b-oy)
    if a>=u or t>=v:return None
    H,W=native.shape[:2]
    patch=native[t*H//h:(v*H+h-1)//h,a*W//w:(u*W+w-1)//w]
    return np.ascontiguousarray(patch),(ox+a,oy+t,u-a,v-t)

def landmarks(model,native,rect,mask):
    x,y,w,h=cv2.boundingRect(mask)
    pad=max(15,round(max(w,h)*.16))
    roi=region(native,rect,(x-pad,y-pad,x+w+pad,y+h+pad))
    if not roi or min(w,h)<10:return []
    patch,(l,t,bw,bh)=roi
    # Restore display aspect for non-square pixels.
    scale=min(2.0,max(patch.shape[:2])/max(bw,bh))
    patch=cv2.resize(patch,(max(1,round(bw*scale)),max(1,round(bh*scale))))
    result=model.process(cv2.cvtColor(patch,cv2.COLOR_BGR2RGB))
    if not result.pose_landmarks:return []
    points=[[l+p.x*bw,t+p.y*bh,p.visibility] for p in result.pose_landmarks.landmark]
    for hand,wrist in [(result.left_hand_landmarks,15),(result.right_hand_landmarks,16)]:
        points.extend([[l+p.x*bw,t+p.y*bh,points[wrist][2]] for p in hand.landmark] if hand else [[0,0,0]]*21)
    # Reject a neighbouring person's pose when the torso misses the selected mask.
    visible=valid(points)
    if not any(i in visible and mask[visible[i][1],visible[i][0]] for i in (11,12,23,24)):return []
    return points

def retry_hands(detector,native,rect,mask,points):
    pts=valid(points)
    size=max(cv2.boundingRect(mask)[2:])
    for wrist,offset in ((15,33),(16,54)):
        if wrist not in pts or offset in pts:continue
        x,y=pts[wrist]
        radius=max(32,int(size*.19))
        roi=region(native,rect,(x-radius,y-radius,x+radius,y+radius))
        if roi is None:continue
        patch,(l,t,w,h)=roi
        if min(patch.shape[:2])<16:continue
        crop=cv2.resize(patch,(max(1,int(w*320/max(w,h))),max(1,int(h*320/max(w,h)))))
        result=detector.process(cv2.cvtColor(crop,cv2.COLOR_BGR2RGB))
        if not result.multi_hand_landmarks:continue
        candidates=[[[l+p.x*w,t+p.y*h,points[wrist][2]] for p in hand.landmark]
                    for hand in result.multi_hand_landmarks]
        def distance(hand):
            return np.linalg.norm(np.subtract(hand[0][:2],(x,y)))
        chosen=min(candidates,key=distance)
        if distance(chosen)<radius*.45:
            points[offset:offset+21]=chosen

def grow(m,r):
    return cv2.dilate(m,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*r+1,2*r+1)))

def partmap(m,pts):
    parts=np.zeros_like(m)
    x,y,w,h=cv2.boundingRect(m)
    thick=max(4,min(48,round(max(w,h)*.065)))
    for idx,edges in enumerate((ARMS[0:2],ARMS[2:],LEGS[:2],LEGS[2:]),1):
        for a,b in edges:
            if a in pts and b in pts:cv2.line(parts,pts[a],pts[b],idx,thick)
    for j in HANDS+FEET:
        if j in pts:cv2.circle(parts,pts[j],max(4,thick//2),5 if j in HANDS else 6,-1)
    parts[m==0]=0
    return parts

def inspect(m,pts,previous=None):
    notes=[]
    if not pts:return ['Pose uncertain']
    near=grow(m,4)
    for name,ids in [('hand',HANDS),('foot',FEET),('limb',[13,14,25,26])]:
        visible=[pts[i] for i in ids if i in pts]
        if not visible or (name=='hand' and not any(i>=33 for i in pts)):notes.append(name+' detail uncertain')
        if any(not near[y,x] for x,y in visible):notes.append('Possible missing '+name)
    radius=cv2.distanceTransform(m,cv2.DIST_L2,3)
    span=max(cv2.boundingRect(m)[2:])
    for a,b in ARMS+LEGS:
        if a not in pts or b not in pts:continue
        x,y=((np.array(pts[a])+pts[b])//2).tolist()
        if not near[y,x]:notes.append('Possible limb gap')
        if radius[y,x]>max(9,span*.082):notes.append('Check merged arm' if a<20 else 'Check limb thickness')
    if previous is not None and previous.any():
        ratio=m.sum()/previous.sum()
        if ratio<.64 or ratio>1.55:notes.append('Shape instability')
    return list(dict.fromkeys(notes))

def boundary(patch,seed,blocked,band,hints=None):
    """Constrain GrabCut to an uncertain band, protecting the core and other fighter."""
    if band<1 or not seed.any() or seed.all():return seed
    scale=min(1.0,960/max(patch.shape[:2]))
    shape=(max(1,round(patch.shape[1]*scale)),max(1,round(patch.shape[0]*scale)))
    image=cv2.resize(patch,shape,interpolation=cv2.INTER_AREA)
    s=cv2.resize(seed,shape,interpolation=cv2.INTER_NEAREST)
    r=max(1,min(50,round(band*shape[0]/seed.shape[0])))
    inner=1-grow(1-s,max(1,r//2))
    outer=grow(s,r)
    gc=np.where(s,cv2.GC_PR_FGD,cv2.GC_PR_BGD).astype(np.uint8)
    if hints is not None:
        # A landmark extends only the search area. It is never a definite foreground pixel.
        possible=cv2.resize(hints,shape,interpolation=cv2.INTER_NEAREST)
        outer|=possible
        gc[possible>0]=cv2.GC_PR_FGD
    # Thin negative spaces may be entirely within the initial silhouette.
    # Release core pixels only when they match a locally uniform background
    # and the subject has strong contrast. Never assume this on textured sets.
    bg=image[(outer==0)&(s==0)]
    uniform=None
    if len(bg)>30 and inner.any():
        colour=np.median(bg,axis=0)
        base=np.median(image[inner>0],axis=0)
        if np.percentile(np.abs(bg-colour),95)<10 and np.linalg.norm(base-colour)>85:
            uniform=np.max(np.abs(image-colour),axis=2)<18
            inner[uniform]=0
            gc[uniform]=cv2.GC_BGD
    gc[inner>0]=cv2.GC_FGD
    gc[(outer==0)|(cv2.resize(blocked,shape,interpolation=cv2.INTER_NEAREST)>0)]=cv2.GC_BGD
    if not (gc==1).any() or not (gc==0).any():return seed
    try:cv2.grabCut(image,gc,None,None,None,1,cv2.GC_INIT_WITH_MASK)
    except cv2.error:return seed
    proposal=cv2.resize(gc%2,seed.shape[::-1],interpolation=cv2.INTER_NEAREST)
    if uniform is not None:
        # Resolve subpixel rounding from the working mask against original pixels.
        sampled=cv2.resize(patch,seed.shape[::-1],interpolation=cv2.INTER_AREA)
        trusted_bg=np.max(np.abs(sampled-colour),axis=2)<35
        trusted_fg=np.max(np.abs(sampled-base),axis=2)<35
        proposal[trusted_bg]=0
        proposal[trusted_fg & (grow(seed,band)>0)]=1
    proposal[blocked>0]=0
    if not .65*seed.sum()<=proposal.sum()<=1.65*seed.sum():return seed
    # Reject changes that would detach the proposed region from the subject.
    if np.count_nonzero(proposal & seed)<.6*seed.sum():return seed
    return proposal

def refine(native,rect,m,blocked,pts,opts):
    out=m.copy()
    edge=opts.get('edge',6)
    x,y,w,h=cv2.boundingRect(m)
    size=max(w,h)
    margin=edge+10
    boxes=[(x-margin,y-margin,x+w+margin,y+h+margin,edge)]
    protect=np.zeros_like(m)
    for j in [15,16,27,28]:
        if j not in pts:continue
        u,v=pts[j]
        radius=max(20,round(size*.145))
        boxes.append((u-radius,v-radius,u+radius,v+radius,edge*2))
        cv2.circle(protect,(u,v),radius,1,-1)
    hints=np.zeros_like(m)
    for a,b in FINGERS+[(15,33),(16,54),(27,29),(28,30),(29,31),(30,32),(15,19),(16,20)]:
        if a in pts and b in pts and np.linalg.norm(np.subtract(pts[a],pts[b]))<size*.23:
            cv2.line(hints,pts[a],pts[b],1,max(3,size//36))
    for index,(l,t,r,b,band) in enumerate(boxes):
        roi=region(native,rect,(l,t,r,b))
        if not roi:continue
        patch,(left,top,bw,bh)=roi
        sel=np.s_[top:top+bh,left:left+bw]
        # Each hand/foot starts from the original detection, independent of torso smoothing.
        seed=m[sel]
        if seed.any():
            proposal=boundary(patch,seed,blocked[sel],band,hints[sel] if index else None)
            if index:
                # Avoid discontinuities where a regional crop meets the body.
                central=np.zeros_like(seed)
                cv2.circle(central,((l+r)//2-left,(t+b)//2-top),max(1,(r-l)//2-3),1,-1)
                out[sel][central>0]=proposal[central>0]
            else:out[sel]=proposal
    if opts.get('smooth',1):
        strength=opts.get('smooth',1)
        limbs=partmap(m,pts)
        blurred=cv2.medianBlur(out,strength*2+1)
        change=(protect==0)&(limbs==0)
        if 0 in pts:cv2.circle(protect,pts[0],max(12,size//8),1,-1)
        change &= protect==0
        out[change]=blurred[change]
    n,ids,stats,_=cv2.connectedComponentsWithStats(out)
    keep=stats[:,4]>=opts.get('detail',6)
    keep[0]=False
    for u,v in pts.values():
        if ids[v,u]:keep[ids[v,u]]=True
    out=keep[ids].astype('uint8')
    out[blocked>0]=0
    return out if out.any() else m

def process(clip,src,lo,tick):
    from engine import fit
    opts=clip.options['anatomy']
    try:from mediapipe.python.solutions import holistic,hands
    except (ImportError,OSError) as exc:raise RuntimeError('Run Optional.cmd for MediaPipe or choose Off in Anatomy. '+str(exc)) from exc
    previous={}
    last_points={}
    with hands.Hands(static_image_mode=True,max_num_hands=2,min_detection_confidence=.52) as detector, holistic.Holistic(static_image_mode=True,model_complexity=1,smooth_landmarks=False,min_detection_confidence=.35) as model:
        for i,f in enumerate(src.frames(lo,lo+clip.last)):
            tick(i+1,clip.last+1,'Inspecting body and hand detail')
            if i in clip.cuts:previous={};last_points={}
            if opts['scope']=='Frame range' and not opts['start']<=i+1<=opts['end']:
                previous={}
                continue
            native,rect=fit(f,src.sar,clip.options.get('view'),native=True)
            raw=clip.labels(i,False)
            out=raw.copy()
            with Image.open(clip.folder/f'detail{i}.png') as im:detail=np.array(im)
            clip.landmarks[i]={}
            for k in (1,2):
                m=(raw==k).astype('uint8')
                if not m.any():
                    previous.pop(k,None);last_points.pop(k,None)
                    continue
                points=landmarks(model,native,rect,m)
                retry_hands(detector,native,rect,m,points)
                clip.landmarks[i][k]=points
                pts=valid(points)
                issues=inspect(m,pts,previous.get(k))
                if k in last_points:
                    old=last_points[k]
                    span=max(cv2.boundingRect(m)[2:])
                    for j in [15,16,27,28,33,54]:
                        if j in old and j not in pts:
                            issues.append('Hand or foot landmark lost')
                            break
                        if j in old and j in pts and np.linalg.norm(np.subtract(old[j],pts[j]))>span*.45:
                            issues.append('Check sudden joint movement')
                            break
                previous[k]=m
                last_points[k]=pts
                if issues:clip.flags[i]=(clip.flags.get(i,'')+'  '+str(k)+': '+', '.join(issues)).strip()
                if opts['scope']=='Flagged frames' and i not in clip.flags:continue
                blocked=((out!=0)&(out!=k)).astype('uint8')
                blocked[(raw!=0)&(raw!=k)]=1
                # Recover small original model fragments close to wrists and ankles.
                local=np.zeros_like(m)
                for j in HANDS+FEET:
                    if j in pts:cv2.circle(local,pts[j],max(8,max(cv2.boundingRect(m)[2:])//16),1,-1)
                seed=m.copy()
                seed[(local!=0)&(detail==k)&(blocked==0)]=1
                refined=refine(native,rect,seed,blocked,pts,opts)
                out[out==k]=0
                out[refined>0]=k
            if len(clip.landmarks[i])==2:
                a,b=(valid(clip.landmarks[i][j]) for j in (1,2))
                shared=[j for j in (11,12,23,24) if j in a and j in b]
                if len(shared)>=2 and np.mean([np.linalg.norm(np.subtract(a[j],b[j])) for j in shared])<18:
                    clip.flags[i]=clip.flags.get(i,'')+'  Overlap: check duplicate pose'
                    clip.landmarks[i].clear()
                    out=raw
            Image.fromarray(out).save(clip.folder/f'fine{i}.png',compress_level=1)

def style_image(image,mask,people,style):
    rgb=np.array(image)
    for k,points in people.items():
        pts=valid(points)
        m=(mask==k).astype('uint8')
        if not pts or not m.any():continue
        if style=='Skeleton':
            for a,b in BODY+FINGERS:
                if a in pts and b in pts:cv2.line(rgb,pts[a],pts[b],(0,202,190) if k==1 else (255,160,68),2 if a>=33 else 4)
            for j,p in pts.items():cv2.circle(rgb,p,2 if j>=33 else 4,(40,80,150),-1)
            continue
        parts=partmap(m,pts)
        if style=='Internal contour':
            edges=(cv2.dilate(parts,None)!=cv2.erode(parts,None))&(cv2.erode(m,None)>0)
            rgb[edges]=255-rgb[edges]
        if style=='Shaded limbs':
            for j,mul in enumerate([.62,.8,.7,.9,.55,.75],1):rgb[parts==j]=rgb[parts==j]*mul
        if style=='Colour-coded anatomy':
            palette=[(22,173,255),(243,92,96),(100,216,142),(252,184,60),(229,101,240),(154,135,255)]
            for j,colour in enumerate(palette,1):rgb[parts==j]=colour
        if style=='Hand emphasis':rgb[parts==5]=(0,207,200) if k==1 else (255,143,34)
    return Image.fromarray(rgb)

def preview(clip,i,view):
    import tracking
    if view=='Output':return clip.render(i)
    if view=='Standard':return clip.render(i,style='Classic')
    if view in ('Anatomical','Skeleton'):return clip.render(i,style=view)
    original=clip.original(i)
    if view=='Original':return original
    fine=clip.render(i,style='Anatomical')
    if view=='Transparent overlay':return Image.blend(original,fine,.48)
    if view=='Split screen':
        im=Image.new('RGB',(1280,720))
        im.paste(clip.render(i,style='Classic').resize((640,360)),(0,180))
        im.paste(fine.resize((640,360)),(640,180))
        return im
    mask=tracking.corrected(clip.labels(i),clip.options.get('edits',[]),i)
    if view=='Difference':
        raw=tracking.corrected(clip.labels(i,False),clip.options.get('edits',[]),i)
        rgb=np.array(original)//3
        rgb[(raw!=mask)&(mask>0)]=(40,255,146)
        rgb[(raw!=mask)&(mask==0)]=(255,82,85)
        return Image.fromarray(rgb)
    if view=='Outline':
        rgb=np.zeros((720,1280,3),np.uint8)
        for k,col in ((1,(80,245,210)),(2,(255,165,45))):
            contours,_=cv2.findContours((mask==k).astype('uint8'),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(rgb,contours,-1,col,1)
        return Image.fromarray(rgb)
    from PIL import ImageDraw
    im=Image.new('RGB',(1280,720),'#101722')
    d=ImageDraw.Draw(im)
    for k in (1,2):
        points=valid(clip.landmarks.get(i,{}).get(k,[]))
        for side,j in enumerate([15,16] if view=='Hand detail' else [27,28]):
            x0,y0=side*640,(k-1)*360
            if j in points:
                x,y=points[j]
                box=(x-100,y-100,x+100,y+100)
                for offset,source in [(0,original),(320,fine)]:
                    im.paste(source.crop(box).resize((320,320)),(x0+offset,y0+32))
            name=f'Mask {k}   '+('Right' if side else 'Left')
            d.text((x0+8,y0+6),name+('   /   Source and refined' if j in points else '   /   No confident landmark'),fill='white')
    return im
