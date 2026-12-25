import sys
import subprocess
from pathlib import Path
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'studio'))
from pipeline import packet,reference,detect,sensitive,W,H,SIM
from server import Camera

class StudioTests(unittest.TestCase):
    def setUp(self):
        self.frame=np.random.default_rng(12).integers(0,256,(H,W,4),dtype=np.uint8)

    def test_rules(self):
        for word in ['name@example.org','OTP 1204','1234 5678','EC-2026-012','Password']:
            self.assertTrue(sensitive(word))
        self.assertFalse(sensitive('Sem 5'))
        def mock(image,**kwargs):
            return [([[12,2],[70,2],[70,24],[12,24]],'OTP',.9),
                    ([[90,4],[130,4],[130,26],[90,26]],'123456',.8)],None
        self.assertEqual(detect(self.frame,mock),[[0,0,W,37]])

    def test_invalid(self):
        for boxes in ([[0,0,0,8]],[[0,0,1,H+1]],[[0,0,1,1]]*5,[[0,0,1.2,5]]):
            with self.assertRaises(ValueError):
                packet(self.frame,boxes)

    def test_camera(self):
        c=Camera()
        c.session='demo'
        with self.assertRaises(RuntimeError):
            c.update('wrong',self.frame)
        c.update('demo',self.frame)
        self.assertEqual(c.latest.shape,(H,W,3))
        c.update('demo',None)
        self.assertIsNone(c.latest)

    @unittest.skipUnless(SIM.exists(),'Run bash fpga/build.sh first')
    def test_axis(self):
        policies=[[],[[0,0,1,1],[W-1,H-1,W,H],[50,30,200,90],[100,80,800,600]],
                  [[0,0,W,H]],[[17,8,555,66]]]
        packets=[packet(self.frame,p) for p in policies]
        # Malformed policy marker followed by a good frame.
        bad=bytearray(packets[-1])
        bad[3]=0
        packets.insert(3,bytes(bad));policies.insert(3,[])
        raw=subprocess.run([str(SIM),'jitter'],input=b''.join(packets),
                           stdout=subprocess.PIPE,check=True,timeout=90).stdout
        actual=np.frombuffer(raw,np.uint8).reshape(len(policies),H,W,4)
        for frame,boxes in zip(actual,policies):
            self.assertTrue(np.array_equal(frame,reference(self.frame,boxes)))
        print('Matched',len(policies)*W*H,'AXI pixels including status flags')

if __name__=='__main__':
    unittest.main(verbosity=2)
