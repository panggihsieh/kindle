"""Local fault tests for radio-stream. Usage: faults.py <binary>"""
import os, signal, socket, subprocess, sys, tempfile, threading, time
BIN=sys.argv[1]; T=tempfile.mkdtemp(); hits={}; asked={}
AUDIO=bytes(i*7%251 for i in range(120000))
def tagged(every,texts):                       # audio with a title block after every `every` bytes
    out=b''; texts=list(texts)
    for i in range(0,len(AUDIO),every):
        out+=AUDIO[i:i+every]
        if len(AUDIO[i:i+every])==every:
            t=texts.pop(0) if texts else b''; n=(len(t)+15)//16; out+=bytes([n])+t.ljust(n*16,b'\0')
    return out
SONG="StreamTitle='\u5929 it's');alert(1)//</script>';StreamUrl='';".encode()
LONG=(b"StreamTitle='"+b'L'*5000)[:4080]
def client(c):
    try:
        req=c.recv(4096).decode(); path=req.split()[1]; hits[path]=hits.get(path,0)+1; n=hits[path]; asked[path]='Icy-MetaData: 1' in req
        ok=b"HTTP/1.1 200 OK\r\nContent-Type: audio/mpeg\r\n"
        if path=='/fast':                      # endless, as fast as we take it
            c.sendall(ok+b"\r\n")
            while True: c.sendall(b"a"*65536)
        elif path=='/drop':                    # closes after 100 KB, three times, then a full file
            if n<=3: c.sendall(ok+b"\r\n"+b"b"*100000)
            else: c.sendall(ok+b"Content-Length: 50000\r\n\r\n"+b"c"*50000)
        elif path=='/file': c.sendall(ok+b"Content-Length: 300000\r\n\r\n"+b"d"*300000)
        elif path=='/chunk': c.sendall(ok+b"Transfer-Encoding: chunked\r\n\r\n"+b"3e8;x=1\r\n"+b"e"*1000+b"\r\n0\r\n\r\n")
        elif path in ('/title','/split','/chunktitle'):
            body=tagged(1000,[b'',SONG,b'',LONG]); head=ok+b"icy-metaint: 1000\r\n"
            if path=='/title': c.sendall(head+b"Content-Length: %d\r\n\r\n"%len(body)+body)
            elif path=='/split':               # small pieces, so blocks are cut anywhere
                c.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1); c.sendall(head+b"Content-Length: %d\r\n\r\n"%len(body))
                for i in range(0,len(body),977): c.sendall(body[i:i+977]); time.sleep(.002)
            else: c.sendall(head+b"Transfer-Encoding: chunked\r\n\r\n"+b''.join(b"%x\r\n"%len(body[i:i+777])+body[i:i+777]+b"\r\n" for i in range(0,len(body),777))+b"0\r\n\r\n")
        elif path=='/again':                   # closes inside a title block, then a complete file
            if n==1: c.sendall(ok+b"icy-metaint: 1000\r\n\r\n"+AUDIO[:1000]+b"\x05StreamTi")
            else: b=tagged(1000,[SONG]); c.sendall(ok+b"icy-metaint: 1000\r\nContent-Length: %d\r\n\r\n"%len(b)+b)
        elif path in ('/bad','/zero','/huge'):
            c.sendall(ok+b"icy-metaint: "+{'/bad':b"-5x",'/zero':b"0",'/huge':b"99999999999"}[path]+b"\r\nContent-Length: %d\r\n\r\n"%len(AUDIO)+AUDIO)
        elif path=='/live':                    # keeps playing, so the title file can be read
            c.sendall(ok+b"icy-metaint: 1000\r\n\r\n"+tagged(1000,[SONG]))
            time.sleep(60)
        elif path=='/404': c.sendall(b"HTTP/1.1 404 No\r\n\r\n")
        elif path=='/html': c.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\r\n<html>")
        elif path=='/loop': c.sendall(b"HTTP/1.1 302 X\r\nLocation: /loop\r\n\r\n")
        elif path=='/header':
            c.sendall(b"HTTP/1.1 200 OK\r\nX: ")
            for _ in range(100): c.sendall(b"y"*10000)
        elif path=='/redir': c.sendall(b"HTTP/1.1 302 X\r\nLocation: file\r\n\r\n")
    except OSError: pass
    finally:
        try: c.close()
        except OSError: pass
srv=socket.create_server(('127.0.0.1',0)); P=srv.getsockname()[1]
def serve():
    while True:
        c,_=srv.accept(); threading.Thread(target=client,args=(c,),daemon=True).start()
threading.Thread(target=serve,daemon=True).start()
def script(name,body):
    p=f'{T}/{name}'; open(p,'w').write('#!/bin/sh\n'+body+'\n'); os.chmod(p,0o755); return p
SINK=script('sink','exec cat > "$OUT"'); SLOW=script('slow','exec sleep 100')
CRASH=script('crash','head -c 5000 >/dev/null; exit 3')
HOG=script('hog','exec python3 -c "import time;time.sleep(12);x=bytearray(80<<20);time.sleep(99)"')
def meminfo(mb,tag=''):
    open(f'{T}/mem{tag}','w').write(f'MemFree: {mb*1024} kB\nBuffers: 0 kB\nCached: 0 kB\n')
def start(path,dec,tag,mem=''):
    env=dict(os.environ,RADIO_DECODER=dec,OUT=f'{T}/{tag}.out',RADIO_MEMINFO=f'{T}/mem{mem}')
    return subprocess.Popen([BIN,f'http://127.0.0.1:{P}{path}',f'{T}/{tag}.stat'],env=env,stderr=subprocess.PIPE,text=True)
def rss(pid): return int([l for l in open(f'/proc/{pid}/status') if l.startswith('VmRSS')][0].split()[1])
bad=[]
def expect(name,cond,info=''):
    print(('PASS ' if cond else 'FAIL ')+name,info); cond or bad.append(name)
meminfo(100); meminfo(3,'steady'); meminfo(20,'falling')
steady=start('/fast',SLOW,'steady','steady'); falling=start('/fast',SLOW,'falling','falling'); began=time.time()
runs={p:start(p,SINK,p[1:]) for p in ('/404','/html','/loop','/header','/file','/redir','/drop','/chunk')}
TITLED=('/title','/split','/chunktitle','/again','/bad','/zero','/huge')
runs.update({p:start(p,SINK,p[1:]) for p in TITLED}); live=start('/live',SINK,'live')
crash=start('/fast',CRASH,'crash'); hog=start('/fast',HOG,'hog')
for p,code in (('/404',1),('/html',1),('/loop',1),('/header',1),('/file',0),('/redir',0)):
    r=runs[p]; err=r.communicate(timeout=30)[1]; expect(f'{p} exits {code}',r.returncode==code,err.strip().splitlines()[0])
for p in TITLED:
    if p=='/chunktitle': continue
    r=runs[p]; r.communicate(timeout=30); got=open(f'{T}{p}.out','rb').read(); want=AUDIO[:1000]+AUDIO if p=='/again' else AUDIO
    expect(f'{p} audio is unchanged',r.returncode==0 and got==want,f'{r.returncode} {len(got)} bytes')
runs['/chunktitle'].kill(); expect('/chunktitle audio is unchanged',open(f'{T}/chunktitle.out','rb').read().startswith(AUDIO))
expect('titles are asked for',all(asked[p] for p in TITLED))
want='%E5%A4%A9%20it%27s%27%29%3Balert%281%29%2F%2F%3C%2Fscript%3E'
got=open(f'{T}/live.stat.title').read(); expect('title is written encoded',got==want+'\n',got.strip()); live.kill(); live.wait()
for t in ('file','redir'): expect(f'{t} complete',open(f'{T}/{t}.out','rb').read()==b'd'*300000)
err=crash.communicate(timeout=20)[1]; expect('decoder crash exits 4',crash.returncode==4,err.strip())
err=hog.communicate(timeout=30)[1]; expect('decoder using too much memory is stopped',hog.returncode==76,err.strip())
s=start('/fast',SLOW,'slow'); time.sleep(3)
a=rss(s.pid); expect('full buffer stays small',a<2500,f'{a} KB'); st=open(f'{T}/slow.stat').read(); print('  ',st.strip())
meminfo(20); time.sleep(6); expect('limit shrinks to 128K at 20 MB','/128K' in open(f'{T}/slow.stat').read())
s.kill(); s.wait()
time.sleep(max(0,began+12-time.time())); meminfo(4,'falling'); t=time.time(); err=falling.communicate(timeout=20)[1]
expect('stops when memory keeps falling',falling.returncode==75,f'{err.strip()} after {time.time()-t:.0f}s')
expect('low but steady memory keeps playing',steady.poll() is None,f'{time.time()-began:.0f}s'); steady.kill(); steady.wait()
meminfo(100); k=start('/fast',SLOW,'kill'); time.sleep(2)
kids=subprocess.run(['pgrep','-P',str(k.pid)],capture_output=True,text=True).stdout.split(); k.send_signal(signal.SIGKILL); k.wait(); time.sleep(.5)
expect('kill -9 leaves no decoder behind',kids and not any(os.path.exists(f'/proc/{c}') for c in kids),kids)
r=runs['/drop']; err=r.communicate(timeout=40)[1]; expect('/drop reconnects and finishes',r.returncode==0 and os.path.getsize(f'{T}/drop.out')==350000,f"{r.returncode} {os.path.getsize(f'{T}/drop.out')} hits={hits['/drop']}")
r=runs['/chunk']; time.sleep(0); r.kill(); expect('/chunk decoded',set(open(f'{T}/chunk.out','rb').read())<={101} and os.path.getsize(f'{T}/chunk.out')%1000==0,os.path.getsize(f'{T}/chunk.out'))
print('FAILED: '+', '.join(bad) if bad else 'ALL PASS',flush=True); os._exit(bool(bad))
