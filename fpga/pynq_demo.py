"""On-board smoke test for a Veil AXI DMA overlay. Uses synthetic pixels."""
import argparse
import json
from pathlib import Path
import sys
import time
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'studio'))
from pipeline import packet,reference,W,H


def run(dma,allocate,boxes,repeat):
    frame=np.random.default_rng(24).integers(0,256,(H,W,4),dtype=np.uint8)
    encoded=packet(frame,boxes)
    expected=reference(frame,boxes)
    with allocate(shape=(W*H+7,),dtype=np.uint32) as src, \
            allocate(shape=(W*H,),dtype=np.uint32) as dst:
        src[:]=np.frombuffer(encoded,'<u4')
        times=[]
        for n in range(repeat):
            tick=time.perf_counter()
            dma.recvchannel.transfer(dst)
            dma.sendchannel.transfer(src)
            dma.sendchannel.wait()
            dma.recvchannel.wait()
            times.append(time.perf_counter()-tick)
            result=dst.view(np.uint8).reshape(H,W,4)
            if not np.array_equal(result,expected):
                raise RuntimeError('DMA output or flags differ from reference')
        print('PASS',repeat,'frames, median DMA round trip (ms)',round(1000*np.median(times),3))


if __name__=='__main__':
    from pynq import Overlay,allocate
    parser=argparse.ArgumentParser()
    parser.add_argument('bitfile')
    parser.add_argument('policy',type=Path)
    args=parser.parse_args()
    policy=json.loads(args.policy.read_text())
    if (policy['width'],policy['height'])!=(W,H):
        raise ValueError('Policy must be 1280 x 720')
    overlay=Overlay(args.bitfile)
    run(overlay.axi_dma_0,allocate,policy['boxes'],5)
