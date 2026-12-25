"""Veil policy and transport. Coordinates use exclusive right/bottom edges."""
import re
import struct
import subprocess
from pathlib import Path

import numpy as np

W,H = 1280,720
ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT/'build/axis/Vveil_axis'
if not SIM.exists() and SIM.with_suffix('.exe').exists():
    SIM = SIM.with_suffix('.exe')


def validate(boxes):
    if not isinstance(boxes,list) or len(boxes)>4:
        raise ValueError('Requires zero to four masks')
    for box in boxes:
        if len(box)!=4 or not all(type(v) is int for v in box):
            raise ValueError('Integer coordinates required')
        a,b,c,d=box
        if not (0<=a<c<=W and 0<=b<d<=H):
            raise ValueError('Invalid rectangle')


def packet(frame,boxes):
    validate(boxes)
    if frame.shape!=(H,W,4) or frame.dtype!=np.uint8:
        raise ValueError('Expected RGBA8')
    bits=sum(v<<(12*i) for i,v in enumerate(v for r in boxes for v in r))
    header=struct.pack('<I',0x56454900 | ((1<<len(boxes))-1))+bits.to_bytes(24,'little')
    return header+frame.tobytes()


def reference(frame,boxes):
    validate(boxes)
    out=frame.copy()
    out[:,:,3]=0
    if boxes:
        for x,y,r,b in boxes:
            out[y:b,x:r]=[0,0,0,1]
    else:
        out[:]=[0,0,0,3]
    out[:,-1,3]|=4
    out[0,0,3]|=8
    return out


def simulate(frame,boxes):
    raw=subprocess.run([str(SIM)],input=packet(frame,boxes),stdout=subprocess.PIPE,
                       check=True,timeout=15).stdout
    result=np.frombuffer(raw,np.uint8).reshape(H,W,4)
    if not np.array_equal(result,reference(frame,boxes)):
        raise ValueError('RTL output mismatch')
    return result


def sensitive(text):
    # Deliberately broad. Drop punctuation inserted by OCR in long numbers.
    s=text.lower()
    return ('@' in s or bool(re.search(r'(?<![a-z])(otp|pin|passcode|password|cvv|verification code|account no|roll no)\b',s))
            or bool(re.search(r'(?:\d[ .()-]*){6,}',s))
            or bool(re.search(r'\b[a-z]{2}[-– ]?20\d\d[-– ]?\d+',s)))


def detect(frame,engine):
    bgr=np.ascontiguousarray(frame[:,:,:3][:,:,::-1])
    results,_=engine(bgr,use_cls=False)
    regions=[]
    for points,text,_ in results or []:
        if sensitive(text):
            x,y=np.array(points).T
            top=max(0,int(min(y))-10)
            bottom=min(H,int(max(y))+11)
            # Labels such as OTP may sit beside a separately recognized value.
            # Email addresses and lab identifiers occupy standalone cells.
            cell=('@' in text or re.match(r'(?i)^(?:roll\s*no|[a-z]{2}[-– ]?20\d\d)',text))
            left=max(0,int(min(x))-14) if cell else 0
            right=min(W,int(max(x))+15) if cell else W
            regions.append([left,top,right,bottom])
    merged=[]
    for left,top,right,bottom in sorted(regions,key=lambda r:r[1]):
        for row in merged:
            same_column=abs(left-row[0])<45 and top-row[3]<=32 and right-left<W and row[2]-row[0]<W
            intersects=top<=row[3] and left<=row[2] and right>=row[0]
            if same_column or intersects:
                row[0]=min(row[0],left)
                row[2]=max(row[2],right)
                row[3]=max(row[3],bottom)
                break
        else:
            merged.append([left,top,right,bottom])
    return merged
