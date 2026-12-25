"""Loopback-only helper. No frame files, external API, or remote fonts."""
import json
import secrets
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import numpy as np
from pipeline import W,H,SIM,detect,simulate

HERE=Path(__file__).resolve().parent
key=secrets.token_urlsafe(32)
lock=threading.Lock()
ocr=None


class Camera:
    def __init__(self):
        self.device=None
        self.latest=None
        self.deadline=0
        self.session=None
        self.guard=threading.Lock()

    def start(self):
        import pyvirtualcam
        with self.guard:
            if self.device:
                raise RuntimeError('Camera busy')
            self.device=pyvirtualcam.Camera(width=W,height=H,fps=20)
            self.session=secrets.token_hex(12)
            self.latest=None
            self.deadline=time.monotonic()+15
            threading.Thread(target=self.loop,args=(self.session,),daemon=True).start()
            return self.session

    def loop(self,session):
        black=np.zeros((H,W,3),np.uint8)
        while True:
            with self.guard:
                if self.session!=session:
                    return
                now=time.monotonic()
                if now>self.deadline:
                    self.close()
                    return
                try:
                    self.device.send(self.latest if self.latest is not None and now<self.deadline-12 else black)
                except Exception:
                    self.close()
                    return
            time.sleep(.05)

    def close(self):
        device=self.device
        self.session=self.latest=self.device=None
        if device:
            try:
                device.send(np.zeros((H,W,3),np.uint8))
            finally:
                device.close()

    def update(self,session,frame):
        with self.guard:
            if not self.session or session!=self.session:
                raise RuntimeError('Camera unavailable')
            if frame is None:
                self.close()
            else:
                self.latest=np.ascontiguousarray(frame[:,:,:3])
                self.deadline=time.monotonic()+15


camera=Camera()


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,data,mime='application/json',status=200):
        if not isinstance(data,bytes):
            data=json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get('Host')!=self.server.host:
            return self.send_error(403)
        if self.path=='/session':
            return self.reply(dict(key=key,rtl=SIM.exists()))
        files={'/':('index.html','text/html; charset=utf-8'),'/style.css':('style.css','text/css'),
               '/app.js':('app.js','text/javascript; charset=utf-8')}
        if self.path not in files:
            return self.send_error(404)
        filename,mime=files[self.path]
        self.reply((HERE/filename).read_bytes(),mime)

    def do_POST(self):
        global ocr
        if (self.headers.get('Host')!=self.server.host or
            self.headers.get('Origin')!='http://'+self.server.host or
            self.headers.get('X-Veil')!=key):
            return self.send_error(403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            needs_frame=self.path in ('/ocr','/rtl','/video')
            if size!=(W*H*4 if needs_frame else 0):
                raise ValueError()
            if needs_frame:
                frame=np.frombuffer(self.rfile.read(size),np.uint8).reshape(H,W,4)
            if self.path=='/ocr':
                with lock:
                    if ocr is None:
                        from rapidocr_onnxruntime import RapidOCR
                        ocr=RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1)
                    result=detect(frame,ocr)
                return self.reply(result)
            if self.path=='/rtl':
                result=simulate(frame,json.loads(self.headers['X-Regions']))
                return self.reply(result.tobytes(),'application/octet-stream')
            if self.path=='/start':
                return self.reply(camera.start())
            if self.path in ('/stop','/video'):
                camera.update(self.headers.get('X-Camera'),frame if needs_frame else None)
                return self.reply(True)
            self.send_error(404)
        except (BrokenPipeError,ConnectionResetError):
            pass
        except Exception as exc:
            print(self.path,type(exc).__name__,flush=True)
            self.reply({'error':'Processing failed'},status=422)


if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    server.host='127.0.0.1:'+str(server.server_port)
    url='http://'+server.host+'/'
    print('Veil Studio running at',url,flush=True)
    if '--headless' not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        with camera.guard:
            camera.close()
        server.server_close()
