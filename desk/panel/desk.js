import { W } from './registry.js';
import { current as data, revision } from './feed.js';
import { bindFrame, clockFace } from './instrument.js';
import { createPet } from './pet.js';
import './wallpaper.js';

// 工作屏组件和上游布局都已挂载，原生层才把此版本设为下次启动入口。
document.addEventListener('DOMContentLoaded',async()=>{
  const pager=document.getElementById('pager');
  // 上游会捕获单个组件的初始化错误，布局建好时也可能只剩错误提示。
  if (!window.__pbUp || !pager?.querySelector('.ds') || pager.querySelector('.w > .empty')) return;
  bindFrame(await import('./main.js'));
  if (document.querySelector('link[href="desk.css"]')?.sheet)
    window.Android?.panelReady?.(location.pathname);
},{once:true});

const pad = n=>String(n).padStart(2,'0');
const hm = ms=>{const d = new Date(ms);return pad(d.getHours())+':'+pad(d.getMinutes());};
const md = d=>(d.getMonth()+1)+'月'+d.getDate()+'日';
const day = d=>'周'+'日一二三四五六'[d.getDay()];
const escape = t=>String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
function until(ms) {
  const v = Math.max(0,Math.ceil((ms-Date.now())/60000));
  if (v>=1440) return Math.floor(v/1440)+'天 '+Math.floor((v%1440)/60)+'小时';
  if (v>=60) return Math.floor(v/60)+'小时 '+v%60+'分';
  return v+'分钟';
}
function when(ms) {
  const d = new Date(ms), today=new Date();
  return (d.toDateString()===today.toDateString()?'今天':(d.getMonth()+1)+'/'+d.getDate())+' '+hm(ms);
}
const svg = (body, kind='')=>'<svg viewBox="0 0 24 24" aria-hidden="true" class="'+kind+'">'+body+'</svg>';
const chevron = svg('<path d="M8 7 3 12l5 5m8-10 5 5-5 5M14 4l-4 16"/>');
const calendar = svg('<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18M8 15h3"/>');
const meter = svg('<path d="M4 18v-5M10 18V6m6 12V9m5 9V4" stroke-width="2.6"/>');
const wx = svg('<path d="M2 10a8.5 7 0 1 1 16 3Q15 17 9 17l-4 2 1-3Q2 14 2 10" fill="currentColor" stroke="none"/><circle cx="7.5" cy="9" r="1" class="ds-hole"/><circle cx="13.5" cy="9" r="1" class="ds-hole"/><path d="M10 15a6.5 5.5 0 1 1 11 4l.6 3-3.3-1.8Q10 21 10 15Z" fill="currentColor" stroke="#050707" stroke-width="1.3"/><circle cx="15" cy="15" r=".8" class="ds-hole"/><circle cx="19" cy="15" r=".8" class="ds-hole"/>','ds-wx');
const teams = svg('<g stroke="none" fill="currentColor"><circle cx="13" cy="5" r="3.2"/><circle cx="20" cy="7" r="2.3"/><path d="M18 10h5v5q0 4-5 4Z" opacity=".67"/><path d="M9 10h9v7a5 5 0 0 1-10 0Z"/><rect x="1" y="7" width="13" height="13" rx="2" stroke="#050707" stroke-width=".7"/></g><path d="M5 11h5m-2.5 0v5" stroke="#050707"/>','ds-teams');
const muted = t=>'<span class="ds-muted">'+t+'</span>';
const head = (icon,label)=>'<div class="ds-head">'+icon+label+'</div>';
function limit(minutes) {
  const w = data.usage?.windows?.[minutes], label = minutes===300?'5 小时':'本周';
  const missing = !w ? (data.usage?.observed?'未提供':'暂无数据') : w.reset<=Date.now()?'待刷新':'';
  const cls = missing ? 'ds-muted' : w.left<=5?'ds-red':w.left<=20?'ds-amber':'ds-mint';
  return {w,label,missing,cls};
}
function amount() {
  const n = data.usage?.tokens;
  if (n==null) return '—';
  return (n>0 && n<10000?'&lt;0.01':(n/1000000).toFixed(2))+'<small>M</small>';
}
function clock() {
  const today = new Date(), t=hm(today);
  const values = [300,10080].map(limit).filter(q=>q.w);
  return '<div class="ds-date">'+md(today)+'<span>'+day(today)+'</span></div>'+
    clockFace(t)+
    '<div class="ds-summary">'+chevron+'Codex'+(values.length?values.map(q=>
      '<span>'+q.label+'余 <b class="'+q.cls+'">'+(q.missing||q.w.left+'%')+'</b></span>').join(''):muted('  暂无额度'))+'</div>';
}
function app(key, name, icon) {
  const n = data.badges?.[key];
  return '<div class="ds-app">'+icon+'<span>'+name+'</span>'+
    (n==null?muted('—'):n?'<b>'+escape(n)+'</b>':'')+'</div>';
}
function upcoming() {
  return data.events?.find(e=>!e.allDay && e.end>Date.now());
}
function focus() {
  const next = upcoming();
  const top = data.claude?.waiting ? head(chevron,'Claude Code')+
    '<div class="ds-title ds-amber">'+data.claude.waiting+' 项待处理</div>' :
    next ? head(calendar,next.start<=Date.now()?'进行中':'下一项')+
    '<div class="ds-title">'+escape(next.title)+'</div><div class="ds-sub">'+when(next.start)+
    (next.start>Date.now()?' · 还有 '+until(next.start):' 结束于 '+hm(next.end))+'</div>' :
    head(meter,'近 24 小时 Token')+'<div class="ds-count">'+amount()+'</div>';
  return '<div class="ds-readout"><div class="ds-feature">'+top+'</div><div class="ds-apps">'+app('wx','微信',wx)+app('teams','Teams',teams)+'</div></div>';
}
function quotas() {
  return head(chevron,'Codex 剩余额度')+[300,10080].map(limit).map(({w,label,missing,cls})=>
    '<div class="ds-limit '+cls+'"><div class="ds-line"><span>'+label+'</span>'+
      (missing?'<span class="ds-na">'+missing+'</span>':'<b>'+w.left+'<small>%</small></b>')+'</div>'+
      '<div class="ds-track"><div style="width:'+(missing?0:w.left)+'%"></div></div>'+
      '<div class="ds-detail">'+(missing?(w?'已到重置时间':'等待本地额度记录'):when(w.reset)+' 重置　·　还有 '+until(w.reset))+'</div></div>').join('');
}
function usage() {
  return head(meter,'近 24 小时 Token')+'<div class="ds-count">'+amount()+'</div>'+
    '<div class="ds-sub">'+(data.usage?.observed?'额度采样 '+when(data.usage.observed):'暂无额度记录')+'</div>';
}
function nextUp() {
  const next = upcoming();
  if (!next) return head(calendar,day(new Date()))+'<div class="ds-title">'+md(new Date())+'</div>'+
    '<div class="ds-sub">'+(data.events?'暂无定时安排':'日历未接入')+'</div>';
  const started = next.start<=Date.now();
  return head(calendar,started?'进行中':'下一项')+'<div class="ds-title">'+escape(next.title)+'</div>'+
    '<div class="ds-sub">'+when(next.start)+'</div><div class="ds-eta">'+(started?'距结束 ':'还有 ')+until(started?next.end:next.start)+'</div>';
}
function week() {
  const start = new Date();
  start.setHours(0,0,0,0);
  const end = new Date(start);
  end.setDate(end.getDate()+7-(end.getDay()+6)%7);
  const events = (data.events||[]).filter(e=>e.end>Date.now() && e.start<+end);
  const rows = events.slice(0,4);
  const caption = head(calendar,'本周安排');
  if (!rows.length) return null;
  return caption+rows.map(e=>'<div class="ds-event"><time>'+
    (e.start<+start+86400000?'今天':day(new Date(e.start)))+'　'+(e.allDay?'全天':hm(e.start))+'</time>'+
    '<span>'+escape(e.title)+'</span></div>').join('')+
    (events.length>4?muted('另有 '+(events.length-4)+' 项'):'');
}

for (const [kind, render] of Object.entries({clock, focus, quota:quotas, usage, next:nextUp, week})) {
  W['desk-'+kind]={needs:['tick','state'],bare:true,create(box){
    const root = document.createElement('div');
    root.className='ds ds-'+kind;
    box.appendChild(root);
    let key='', last='', month=null;
    function update() {
      const stamp = revision+'-'+Math.floor(Date.now()/60000);
      if (key===stamp) return;
      key=stamp;
      const html = render();
      // 没有可读日程时沿用 PhoneBox 月历，翻月不需要系统日历权限。
      if (html===null) {
        if (!month) {
          root.classList.add('w-calendar');
          month=W.calendar.create(root);
        }
        month.update();
        return;
      }
      if (month) {
        month.destroy();
        month=null;
        last='';
        root.classList.remove('w-calendar');
      }
      if (html!==last) root.innerHTML=last=html;
    }
    update();
    return {update,destroy(){month?.destroy();}};
  }};
}

const bell=svg('<path d="M4 17c2-3 2-4 2-8a6 6 0 0 1 12 0c0 4 0 5 2 8ZM10 20q2 3 4 0"/>');
const keysIcon=svg('<rect x="1" y="5" width="22" height="14" rx="2"/><path d="M5 9h.5M9.5 9h.5M14 9h.5M18.5 9h.5M5 12h.5M9.5 12h.5M14 12h.5M18.5 12h.5M8 15h8"/>');
const codeIcon=svg('<path d="M9 6 3 12l6 6m6-12 6 6-6 6M14 3l-4 18"/>','ds-code');
const sun=svg('<path d="M12 2v20M2 12h20M5 5l14 14M5 19 19 5M8 3l8 18M3 8l18 8M3 16l18-8M8 21l8-18"/>','ds-sun');
const shirt=svg('<path d="M8 3a4 4 0 0 0 8 0l6 4-3 5-2-1v10H7V11l-2 1-3-5Z"/>');
function notices() {
  const row=(icon,name,value)=>'<div class="ds-channel">'+icon+name+value+'</div>';
  function badge(key) {
    const n=data.badges?.[key];
    if (n==null) return muted('未读取');
    if (!n) return muted('无角标');
    return n==='•'?'<b>有提醒</b>':'<b class="ds-badge">'+escape(n)+'</b>';
  }
  function recent(source,label,none) {
    if (!source) return muted('未读取');
    if (!source.completed || new Date(source.completed).toDateString()!==new Date().toDateString())
      return muted(none);
    return '<span class="ds-finished">'+hm(source.completed)+' '+label+'</span>';
  }
  return row(wx,'微信',badge('wx'))+row(teams,'Teams',badge('teams'))+
    row(codeIcon,'Codex',recent(data.usage,'已完成','今日暂无完成'))+
    row(sun,'Claude Code',data.claude?.waiting?'<b>'+data.claude.waiting+' 项待处理</b>':
      recent(data.claude,'已空闲','暂无待处理'));
}

W['desk-cabin']={needs:['tick','state'],bare:true,create(box,{page}) {
  box.innerHTML=`<div class="ds-cabin">
    <div class="ds ds-receiver">
      <header><h2>${bell}通知</h2><time></time></header>
      <div class="ds-channels"></div>
      <div class="ds-actions">
        <button class="ds-signal" type="button">${keysIcon}<span></span><i></i></button>
        <button class="ds-dress" type="button" aria-expanded="false">${shirt}换形象</button>
      </div>
      <div class="ds-skins" role="group" aria-label="桌宠形象" hidden></div>
    </div>
    <div class="ds-scene"></div>
  </div>`;
  const get=s=>box.querySelector(s), list=get('.ds-channels');
  const pet=createPet(get('.ds-scene'),get('.ds-receiver'),page.id);
  let key='', last='';
  function update() {
    pet.sync();
    const stamp=revision+'-'+Math.floor(Date.now()/60000);
    if (key===stamp) return;
    key=stamp;
    get('time').textContent=hm(Date.now());
    const html=notices();
    if (last!==html) list.innerHTML=last=html;
  }
  update();
  return {update,destroy:pet.destroy};
}};
