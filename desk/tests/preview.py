"""生成只用示例数据的离线横竖屏预览。"""
import base64
import json
import os
import sys
import shutil
import subprocess
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from build import OUT, assets

MOCK = '''
window.deskLayout.night.enabled=false;
let offline=false, quiet=false, ping=0;
const start=Date.now(), minute=60000;
window.fetch=async url=>{
  if(!offline && url.startsWith('/wallpaper/')){
    const key=url.split('/').pop();
    if(key.startsWith('list-')){
      const data=domestic.data.concat(anime.data);
      return new Response(JSON.stringify(key==='list-new'?domestic:{data:data.filter(x=>x.class_id===key.slice(5))}));
    }
    if(key.startsWith('top-')) return new Response(JSON.stringify(samples));
    if(key.startsWith('rank-')||key.startsWith('hot-')) return new Response(Object.keys(bizhi).filter(
      id=>key.startsWith('hot-')||key.split('-')[1]===(bizhi[id].category||'fengjing')).map(
      id=>'<a href="https://www.bizhihui.com/p/'+id+'.html"></a>').join(''));
    if(key.startsWith('detail-')){
      const item=bizhi[key.slice(7)];
      return new Response('<img src="https://www.bizhihui.com/zb_users/cache/thumbs/'+item.file+'" alt="'+item.label+'">');
    }
    if(pictures[key]) return new Response(Uint8Array.from(atob(pictures[key]),c=>c.charCodeAt(0)),
        {headers:{'Content-Type':key.endsWith('.png')?'image/png':'image/jpeg'}});
  }
  if(url!=='/snapshot'||offline) throw new TypeError('离线');
  const usage={sampled:start,tokens:quiet?206350000:42360000,observed:start-3*minute,completed:0,
    windows:quiet?{'10080':{left:99,reset:start+5040*minute}}:
      {'300':{left:68,reset:start+102*minute},'10080':{left:17,reset:start+3960*minute}}};
  const events=quiet?null:[['版本出包',18],['回归验证',78],['提交周报',1488]].map(([title,n])=>
    ({title,start:start+n*minute,end:start+(n+30)*minute,allDay:false}));
  const badges=quiet?{wx:'',teams:''}:{wx:'3',teams:'2'};
  return new Response(JSON.stringify({usage,events,badges,locked:false}));
};
'''
ENTRY = '''
import './desk.js';
import {goPage,handleNotify,pages} from './main.js';
addEventListener('message',e=>{
  if(e.source!==parent) return;
  const index=['usage','desk','plan'].indexOf(e.data);
  if(index>=0)goPage(index);
  if(e.data==='offline'||e.data==='online'||e.data==='quiet'||e.data==='full'){
    if(e.data==='quiet'||e.data==='full') quiet=e.data==='quiet';
    else offline=e.data==='offline';
    document.dispatchEvent(new Event('visibilitychange'));
  }
  if(e.data==='notice')handleNotify({source:'computer',title:'微信 3  ·  Teams 2',seconds:4,sound:false,vibrate:false});
});
'''
def build_preview():
    esbuild=os.environ.get('ESBUILD') or shutil.which('esbuild')
    if not esbuild:
        esbuild=next((Path.home()/'.npm/_npx').glob('*/node_modules/.bin/esbuild'),None)
    if not esbuild:
        raise SystemExit('需指定本机 ESBUILD 文件路径')
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        stage=Path(tmp)
        assets(stage)
        root=stage/'panel'
        images=Path(__file__).with_name('wall-samples')
        pictures={p.name:base64.b64encode(p.read_bytes()).decode()
                  for p in images.iterdir() if p.suffix in ('.jpg','.png')}
        (root/'sample.js').write_text('const domestic='+(images/'domestic.json').read_text()+
                                      ',anime='+(images/'anime.json').read_text()+
                                      ',bizhi='+(images/'bizhihui.json').read_text()+
                                      ',samples='+(images/'catalog.json').read_text()+
                                      ',pictures='+json.dumps(pictures)+';\n'+MOCK)
        (root/'entry.js').write_text(ENTRY)
        subprocess.run([esbuild,'entry.js','--bundle','--format=iife','--platform=browser',
                        '--minify','--outfile=bundle.js','--log-level=error'],cwd=root,check=True)
        file=root/'index.html'
        src=file.read_text().replace('<script type="module" src="desk.js"></script>',
              '<script src="sample.js"></script>').replace('<script type="module" src="main.js"></script>',
              '<script defer src="bundle.js"></script>')
        file.write_text(src)
        shutil.copytree(stage,OUT/'preview',dirs_exist_ok=True)
    shutil.copyfile(Path(__file__).with_name('preview.html'),OUT/'预览.html')

if __name__=='__main__':
    build_preview()
