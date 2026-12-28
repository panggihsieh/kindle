from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import time
import os, ipaddress
host=os.getenv('KINDLE_HOST','127.0.0.1')
network=ipaddress.ip_network(host+'/24',strict=False)
audio=Path('ClockTest.mp3').read_bytes()
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  if ipaddress.ip_address(self.client_address[0]) not in network:return self.send_error(403)
  path=self.path.split('?')[0]
  if path not in ['/','/ClockTest.mp3','/voice.wav','/live.mp3']+['/event/'+s for s in 'ready calendar start failed unsupported progress timeout heard stop'.split()]:return self.send_error(404)
  who='local' if self.client_address[0]==host else 'Kindle' if 'kindle' in self.headers.get('User-Agent','').lower() else 'LAN'
  print(time.strftime('%H:%M:%S'),who,path,flush=True)
  if path.startswith('/event/'):
   self.send_response(204);self.end_headers();return
  data,mime=(Path('touch.html').read_bytes(),'text/html; charset=UTF-8') if path=='/' else (Path('radio-test.wav').read_bytes(),'audio/wav') if path=='/voice.wav' else (audio,'audio/mpeg')
  self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store')
  if path!='/live.mp3':self.send_header('Content-Length',str(len(data)))
  self.end_headers()
  try:
   if path!='/live.mp3':self.wfile.write(data);return
   for n in range(8):
    for i in range(0,len(audio),4096):
     part=audio[i:i+4096];self.wfile.write(part);time.sleep(len(part)/16000)
  except OSError:pass
ThreadingHTTPServer((host,8765),Handler).serve_forever()
