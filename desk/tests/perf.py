"""短测，单独子进程运行真实采集服务。客户端仅访问回环接口。"""
from pathlib import Path
import json
import signal
import ssl
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from host import HERE, PORT, PRIVATE, USB, access_key

def stats(pid):
    cpu,rss = subprocess.check_output(['/bin/ps','-o','time=,rss=','-p',str(pid)],text=True).split()
    m,s=cpu.split(':')
    return int(m)*60+float(s),int(rss)/1024

def probe():
    service = subprocess.Popen([sys.executable,'-B',str(HERE/'run.py')],stdout=subprocess.PIPE,text=True)
    try:
        output = service.stdout.readline()
        assert '前台工作屏' in output and service.poll() is None,output
        context=ssl.create_default_context(cafile=str(PRIVATE/'cert.pem'))
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=context))
        req = urllib.request.Request(f'https://{USB}:{PORT}/snapshot',headers={'Authorization':'Bearer '+access_key()})
        results=[]
        for mode,seconds,live in [('无设备',30,False),('首次读取',6,True),('连接',120,True)]:
            start=time.monotonic()
            cpu,rss=stats(service.pid)
            peak=rss
            times=[]
            for idx in range(seconds//6):
                if live:
                    t=time.monotonic()
                    with client.open(req,timeout=4) as r: obj=json.load(r)
                    times.append(round((time.monotonic()-t)*1000,1))
                    assert obj.get('route')=='usb'
                time.sleep(max(0,start+6*(idx+1)-time.monotonic()))
                curr,mem=stats(service.pid)
                peak=max(peak,mem)
            elapsed=time.monotonic()-start
            item={'阶段':mode,'秒':round(elapsed,2),'单核平均百分比':round((curr-cpu)*100/elapsed,3),
                  '驻留起止与抽样峰值MiB':[round(n,1) for n in (rss,mem,peak)],'请求耗时毫秒':times}
            print(item,flush=True)
            results.append(item)
            (HERE/'out/performance.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    finally:
        if service.poll() is None:
            service.send_signal(signal.SIGINT)
        service.wait(timeout=8)

if __name__=='__main__':
    probe()
