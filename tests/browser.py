from playwright.sync_api import sync_playwright
import subprocess,sys,os,pathlib
server=subprocess.Popen([sys.executable,'studio/server.py','--headless'],stdout=subprocess.PIPE,text=True)
url=server.stdout.readline().split()[-1]
try:
 with sync_playwright() as s:
  b=s.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox','--disable-dev-shm-usage'])
  p=b.new_page(viewport={'width':1440,'height':1040})
  p.on('pageerror',lambda e:print('ERROR',e,flush=True))
  p.goto(url)
  p.wait_for_selector('.zone',timeout=5000)

  print('sample',p.locator('#status').inner_text(),p.locator('#total').inner_text(),flush=True)
  with p.expect_popup() as pop:p.click('#output')
  q=pop.value
  pixel="document.querySelector('canvas').getContext('2d').getImageData(150,140,1,1).data[0]"
  assert q.evaluate(pixel)>0
  p.click('#edit')
  assert q.evaluate(pixel)==0
  p.click('#clear')
  p.click('#edit')
  p.wait_for_timeout(150)
  assert q.evaluate(pixel)==0
  p.click('#ocr')

  p.wait_for_function("document.querySelector('#status').innerText==='Masked preview'",timeout=50000)
  print('OCR',p.locator('#list').inner_text(),flush=True)
  assert q.evaluate(pixel.replace('150,140','1000,52'))==0
  assert q.evaluate(pixel.replace('150,140','270,352'))==0
  assert q.evaluate(pixel.replace('150,140','530,352'))>0
  assert p.evaluate('combined([[0,0,2,2],[3,0,5,2],[6,0,8,2],[9,0,11,2],[12,0,14,2]])')==[[0,0,1280,720]]
  p.click('#verify')
  p.wait_for_function("document.querySelector('#checkText').innerText.includes('PASS')",timeout=18000)
  print(p.locator('#checkText').inner_text(),flush=True)
  p.click('#demo')
  if os.environ.get('VEIL_TEST_NO_CAMERA'):
   p.click('#camera')
   p.wait_for_function("document.querySelector('#notice').innerText.includes('unavailable')",timeout=5000)
  p.evaluate("""() => {const c=document.createElement('canvas');c.width=640;c.height=360;let g=c.getContext('2d');setInterval(()=>{g.fillStyle='white';g.fillRect(0,0,640,360)},50);Object.defineProperty(navigator.mediaDevices,'getDisplayMedia',{value:async()=>c.captureStream(25)})}""")
  p.click('#capture')
  p.wait_for_selector('canvas.edit',timeout=5000)
  r=p.locator('canvas').bounding_box()
  p.mouse.move(r['x']+5,r['y']+5);p.mouse.down();p.mouse.move(r['x']+200,r['y']+200);p.mouse.up()
  p.click('#edit')
  p.wait_for_timeout(300)
  p.wait_for_function("document.querySelector('#status').innerText==='Masked preview'",timeout=18000)
  print(p.locator("#list").inner_text(),q.evaluate(pixel),q.evaluate(pixel.replace("150,140","800,600")),flush=True)
  assert q.evaluate(pixel)==0 and q.evaluate(pixel.replace('150,140','800,600'))==255
  p.click('#stop')
  assert q.evaluate(pixel.replace('150,140','800,600'))==0
  p.goto(pathlib.Path('studio/index.html').resolve().as_uri());p.wait_for_selector('.zone',timeout=5000)
  print('PASS window isolation, OCR, RTL, synthetic capture, drag, stop and offline mode')
  b.close()
finally:server.terminate()
