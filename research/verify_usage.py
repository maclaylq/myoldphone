"""用临时会话验证既有状态栏的统计口径，无须连接真实账户。"""
import json
import os
import runpy
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from types import SimpleNamespace

SOURCE=Path('/Users/malin/.codex/compact_status.py')

def event(t,total,n):
    return json.dumps({'timestamp':datetime.fromtimestamp(t,timezone.utc).isoformat(),
        'payload':{'type':'token_count','info':{'total_token_usage':{'total_tokens':total},
        'last_token_usage':{'total_tokens':n,'cached_input_tokens':n//2}}}})+'\n'

def verify(folder):
    os.environ['CODEX_HOME']=str(folder)
    clock=time.time()
    api=runpy.run_path(str(SOURCE))
    read=api['rolling_tokens']
    g=read.__globals__
    g['time']=SimpleNamespace(time=lambda:clock)
    a,b=folder/'sessions',folder/'archived_sessions'
    a.mkdir()
    b.mkdir()
    p=a/'one.jsonl'
    p.write_text(event(clock-86405,8000,8000)+event(clock-86390,9000,1000)*2)
    (b/'archived.jsonl').write_text(event(clock-40,750,750))
    os.link(p,b/'alias.jsonl')
    state={'account':{'rate_limits':[{'limit_id':'test'},{'limit_id':'codex',
        'primary_limit':{'used_percent':32,'window_minutes':300},'secondary_limit':{'used_percent':83,'window_minutes':10080}}]}}
    def display():
        return [item['children'][0] for item in api['render'](state)['children'] if isinstance(item,dict)]
    assert read()==1750 and display()==['5h余68%','7d余17%','24h <0.01M']
    with p.open('a') as f:f.write(event(clock,42500,33500)+event(clock,43500,1000).rstrip())
    clock+=6
    assert read()==1750
    clock+=10
    assert read()==34250 and '24h 0.03M' in display()
    with p.open('a') as f:f.write('\n')
    clock+=16
    assert read()==35250
    p.rename(b/'moved.jsonl')
    clock+=16
    assert read()==35250
    clock+=86401
    assert read()==0
    print('滚动窗口、两类目录、相同文件和累计值去重、缓存输入、15 秒缓存、半行追加、归档移动、过期清零、剩余百分比及 M 格式均通过。')
    clock=time.time()
    os.environ['CODEX_HOME']=str(folder/'bench')
    a,b=folder/'bench/sessions',folder/'bench/archived_sessions'
    a.mkdir(parents=True)
    b.mkdir()
    for i in range(1000):
        old=b/f'old-{i}.jsonl'
        old.write_text('{}\n')
        os.utime(old,(clock-172800,clock-172800))
    rows=''.join(event(clock-i,i*1000,1000) for i in range(1,513))
    for i in range(8):
        (a/f'active-{i}.jsonl').write_text(rows)
    def measure(clear, rounds):
        costs=[]
        for _ in range(rounds):
            g['_refresh_at']=0
            if clear:g['_sessions']={}
            t=time.perf_counter()
            assert read()==8*512*1000
            costs.append((time.perf_counter()-t)*1000)
        return round(median(costs),2)
    stats={'数据':'模拟 1000 个过期文件，8 个活跃文件共 4096 条记录。耗时为单进程函数中位数，不含进程启动。','清空增量缓存后5次中位毫秒':measure(True,5),'保留增量缓存并强制刷新15次中位毫秒':measure(False,15)}
    print(stats)
    Path(__file__).with_name('usage-result.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='phonebox-tokens-') as temp:
        verify(Path(temp))
