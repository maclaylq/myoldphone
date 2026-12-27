// 在 PhoneBox 初始化前挂载只读接口。原面板每秒的本地心跳不直接触发网络请求。
const config = window.deskLayout;
if (!window.Android) window.Android = {};
try { localStorage.setItem('cfg', JSON.stringify(config)); } catch (_) {}
const cacheKey = 'desk-v1';
let cached = {};
try {
  if (window.deskBrowser) localStorage.removeItem(cacheKey);
  else cached = JSON.parse(localStorage.getItem(cacheKey)) || {};
} catch (_) {}
export let current = cached;
export let connected = false;
export let revision = 0;
let previous = null, due = 0, notifiedEvent = null, lockVersion = 0;
const net = window.fetch.bind(window);
// 浏览器使用与原生层相同的 10 字节姿势帧。网络分块可能截断或合并多帧。
if (window.deskBrowser) {
  let active=null, retry;
  async function connect() {
    const stream=active=new AbortController();
    let timer;
    function heartbeat() {
      clearTimeout(timer);
      timer=setTimeout(()=>stream.abort(),4000);
    }
    heartbeat();
    try {
      const r=await net('/motion',{signal:stream.signal,cache:'no-store',headers:{'X-PhoneBox-Panel':'1'}});
      if (!r.ok || !r.body) return;
      const reader=r.body.getReader();
      const bytes=new Uint8Array(10), frame=new DataView(bytes.buffer);
      let used=0;
      while (active===stream) {
        const {value,done}=await reader.read();
        if (done || active!==stream) break;
        heartbeat();
        for (let i=0;i<value.length;i++) {
          bytes[used++]=value[i];
          if (used!==10) continue;
          used=0;
          const mask=frame.getInt32(0)*4294967296+frame.getUint32(4);
          window.deskPose?.(mask,frame.getInt8(8),frame.getInt8(9));
          if (active!==stream || mask===-1) return;
        }
      }
    } catch (_) {
      // 切页主动断开，仍在显示时才重连。
    } finally {
      clearTimeout(timer);
      stream.abort();
      if (active===stream) {
        window.deskPose?.(-3,0,0);
        retry=setTimeout(connect,1200);
      }
    }
  }
  window.Android.watchPet=visible=>{
    clearTimeout(retry);
    active?.abort();
    active=null;
    if (visible) connect();
  };
}

export async function wallpaperResource(name, signal) {
  const r = await net('/wallpaper/'+name,{signal,cache:'no-store',headers:{'X-PhoneBox-Panel':'1'}});
  if (!r.ok) throw Object.assign(new Error('图库暂不可用'),{status:r.status});
  return r;
}
const json = x => new Response(JSON.stringify(x), {headers:{'Content-Type':'application/json'}});
const status = document.createElement('div');
status.id = 'desk-status';
if (window.Android?.chooseComputer) {
  status.style.pointerEvents='auto';
  status.addEventListener('click',()=>{if(!connected) window.Android.chooseComputer();});
}
document.body.appendChild(status);
const shield = document.createElement('div');
shield.id = 'desk-lock';
document.body.appendChild(shield);

function updatePrivacy() {
  const locked = current.locked === true;
  document.body.classList.toggle('desk-locked',locked);
  if (locked) {
    const d = new Date();
    shield.textContent = d.toTimeString().slice(0,5);
  }
  status.textContent = connected ? '' : '离线';
  window.dispatchEvent(new Event('desk-connection'));
}
updatePrivacy();
setInterval(() => { if (current.locked) updatePrivacy(); }, 10000);

// 动作通道会先于下一次快照发现锁屏。丢弃仍在途的旧快照。
export function lockNow() {
  lockVersion++;
  previous = current = {locked:true};
  try { localStorage.removeItem(cacheKey); } catch (_) {}
  revision++;
  updatePrivacy();
}

async function notify(before, data) {
  if (!before || before.locked || data.locked || document.hidden) return;
  const messages = [];
  for (const [key,name] of [['wx','微信'],['teams','Teams']]) {
    const a = before.badges?.[key], b = data.badges?.[key];
    if (a != null && b && a !== b && (!a || parseInt(b) > parseInt(a)))
      messages.push(name+(b==='•'?' 有新提醒':' '+b));
  }
  if (data.usage?.completed > (before.usage?.completed || 0) && Date.now()-data.usage.completed < 60000)
    messages.push('Codex 任务完成');
  if (data.claude?.waiting > (before.claude?.waiting || 0)) messages.push('Claude Code 待处理');
  if (data.claude?.completed > (before.claude?.completed || 0)) messages.push('Claude Code 已空闲');
  const next = data.events?.find(e => !e.allDay && e.start>Date.now());
  if (next && next.start-Date.now() <= 600000 && next.start!==notifiedEvent) {
    notifiedEvent = next.start;
    messages.push('安排即将开始');
  }
  if (messages.length) {
    const panel = await import('./main.js');
    if (!panel.nightOn && !current.locked)
      panel.handleNotify({source:'computer',title:messages.join('  ·  '),seconds:4,sound:false,vibrate:false});
  }
}

async function refresh(signal) {
  if (performance.now() < due) return;
  due = performance.now()+6000;
  const started = lockVersion;
  try {
    const r = await net('/snapshot',{signal,cache:'no-store',headers:{'X-PhoneBox-Panel':'1'}});
    if (!r.ok) throw new Error('断开');
    const data = await r.json();
    if (started !== lockVersion) return;
    if (typeof data.locked !== 'boolean') throw new Error('无有效快照');
    if (connected) notify(previous,data);
    previous = current = data;
    connected = true;
    if (window.deskBrowser) {
      const version=r.headers.get('X-Desk-Panel');
      if (version && version!==window.deskBrowser && !data.locked && window.deskCanReload?.())
        location.reload();
    } else {
      // 手机离线重开只保留额度汇总，锁屏时连汇总一起清除。
      const saved = JSON.stringify({locked:data.locked,usage:data.usage});
      try { if (localStorage.getItem(cacheKey)!==saved) localStorage.setItem(cacheKey,saved); } catch (_) {}
    }
  } catch (_) {
    connected = false;
    previous = null;
  }
  revision++;
  updatePrivacy();
}

window.fetch = async (url, opts={}) => {
  const u = new URL(typeof url==='string'?url:url.url,location.href);
  if (u.origin!==location.origin || (opts.method || 'GET')!=='GET') return new Response('',{status:403});
  switch (u.pathname) {
    case '/agent/api/state':
      await refresh(opts.signal);
      if (!connected) throw new TypeError('离线');
      return json({host:current.host || 'Mac',cfgVersion:1,evSeq:0,sessionLocked:current.locked});
    case '/agent/api/config': return json({version:1,config});
    case '/agent/api/calendar': return json({events:current.events||[]});
    case '/agent/api/push': return json({version:1,items:{}});
    case '/agent/api/quotas': return json({providers:[]});
    case '/agent/api/approvals': return json({items:[]});
    case '/agent/api/work': return json({sessions:[]});
    default: return new Response('',{status:404});
  }
};
document.addEventListener('visibilitychange',()=>{due=0;});
