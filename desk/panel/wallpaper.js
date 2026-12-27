import { categories, decodePhoto, fetchPhoto, importPhoto, openPhotos } from './photos.js';

const originals = [
  ['eva','太空作业','1976','50% 68%','49% 50%'],
  ['mars','火星任务','1989','50% 54%','74% 50%'],
  ['torus','环形空间站','约 1975','50% 45%','54% 50%'],
  ['garden','太空城','1970 年代','50% 53%','57% 50%'],
  ['hexagon','旧版舱门','AI 生成'],
  ['black','纯黑','无壁纸']
].map(([id,label,note,wide,tall])=>({id,label,note,wide,tall,thumb:'desk-media/'+id+'.jpg'}));
const key='desk-wallpaper-v2', limit=30, body=document.body;
const pad=n=>String(n).padStart(2,'0');
function day(d=new Date()) {
  return d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate());
}
function preferences() {
  try {
    const saved=JSON.parse(localStorage.getItem(key));
    if (saved && typeof saved.daily==='boolean') return saved;
    const id=localStorage.getItem('desk-wallpaper-v1');
    if (originals.some(x=>x.id===id)) return {id,day:day(),daily:id!=='black'};
  } catch (_) {}
  return {id:'eva',day:'',daily:true};
}
const prefs=preferences();
const localOnly=Boolean(window.deskBrowser);
if (localOnly && !prefs.day) prefs.day=day();
if (!['cn','bh','wh','hao'].includes(prefs.source)) prefs.source='cn';
function categoryFor(site,choice) {
  return categories[choice]?.[site==='hao'?'bh':site]?choice:'anime';
}
// 升级后首次启用分类，仅替换正在自动轮换的在线图，保留手选内置和本地壁纸。
if (!prefs.category && prefs.daily && /^(bh|cn|wh)-/.test(prefs.id)) prefs.day='';
prefs.category=categoryFor(prefs.source,prefs.category);
const fromSource=photo=>photo.id.startsWith(prefs.source+'-') &&
  (prefs.category==='all' || photo.category===prefs.category);
let panel, library, history=[], personal=[], upcoming, fetching, retryAt=0;
let current, imageUrl, generation=0, heldForPanel=false, noticeTimer;
let importing=false, managing=false, deleting, tabName;
const find=id=>history.find(x=>x.id===id)||personal.find(x=>x.id===id)||originals.find(x=>x.id===id);
const backdrop=document.createElement('div'), movie=document.createElement('video');
backdrop.id='ds-backdrop';
backdrop.setAttribute('aria-hidden','true');
movie.id='ds-video';
movie.setAttribute('aria-hidden','true');
movie.muted=movie.defaultMuted=movie.loop=movie.playsInline=true;
movie.volume=0;
movie.disablePictureInPicture=true;
backdrop.append(movie);
document.getElementById('pager').before(backdrop);
function syncMotion() {
  const hold=!active() || !sheet.hidden || Boolean(document.querySelector('.ds-skins:not([hidden])'));
  backdrop.classList.toggle('resting',hold);
  // 所有临时暂停共用一处恢复逻辑，避免从文件选择器回来时解除用户的固定。
  if (panel && hold && !panel.pagePaused) {
    heldForPanel=panel.setPagePaused(true);
  } else if (!hold && heldForPanel) {
    heldForPanel=false;
    panel.noteFrameTouch();
    panel.setPagePaused(false);
  }
  if (!movie.hasAttribute('src')) return;
  if (hold) movie.pause();
  else if (movie.paused && !movie.error) {
    const src=movie.src;
    movie.play().catch(e=>{
      if (e.name!=='AbortError' && movie.src===src && active()) notify('动态壁纸播放失败，已显示封面');
    });
  }
}
movie.addEventListener('playing',()=>{if (movie.hasAttribute('src')) movie.classList.add('show');});
movie.addEventListener('error',()=>movie.classList.remove('show'));
function paint(photo,url) {
  if (movie.hasAttribute('src')) {
    movie.pause();
    movie.classList.remove('show');
    movie.removeAttribute('src');
    movie.load();
  }
  current=photo.id;
  body.dataset.deskWall=current;
  backdrop.classList.toggle('photo',!photo.video && current!=='black');
  const still=photo.video?photo.thumb:url||photo.thumb;
  body.style.setProperty('--desk-image',current==='black'?'none':'url("'+still+'")');
  body.style.setProperty('--wide-crop',photo.wide||'center');
  body.style.setProperty('--tall-crop',photo.tall||'center');
  if (imageUrl) URL.revokeObjectURL(imageUrl);
  imageUrl=url;
  if (photo.video) {
    movie.src=url;
    syncMotion();
  }
}
paint(find(prefs.id)||originals[0]);

body.insertAdjacentHTML('beforeend',`
  <div id="ds-wall-tools" role="group" aria-label="壁纸">
    <button type="button" id="ds-refresh" aria-label="刷新壁纸" title="换一张" disabled>
      <svg viewBox="0 0 20 20" aria-hidden="true">
        <path d="M3 9a7 7 0 0 1 12-4l2 2m0-5v5h-5M17 11a7 7 0 0 1-12 4l-2-2m0 5v-5h5"/>
      </svg>
    </button>
    <button type="button" id="ds-wallkey" aria-haspopup="dialog" aria-label="壁纸库" title="壁纸库" aria-expanded="false" disabled>
      <svg viewBox="0 0 20 20" aria-hidden="true">
        <path d="M2 3h16v14H2zM2 14l5-6 4 5 3-3 4 4"/>
        <circle cx="13.5" cy="7" r="1.55" fill="currentColor" stroke="none"/>
      </svg>
    </button>
  </div>
  <div id="ds-wall-note" role="status" hidden></div>
  <div id="ds-chooser" role="dialog" aria-label="壁纸库" aria-modal="true" hidden>
    <div class="ds-catalog">
      <header><b>壁纸库</b>
        <button type="button" role="switch" data-daily>每日更换<i></i></button>
        <button type="button" data-close aria-label="关闭">×</button>
      </header>
      <div class="ds-collections">
        <button type="button" data-list="history">最近 <span></span></button>
        <button type="button" data-list="originals">内置</button>
        <button type="button" data-list="personal">导入</button>
        <div class="ds-filters">
          <label class="ds-source">来源<select aria-label="壁纸来源">
            <option value="cn">360 壁纸</option>
            <option value="bh">壁纸汇热门</option>
            <option value="hao">哲风 · 导入</option>
            <option value="wh">Wallhaven</option>
          </select></label>
          <label class="ds-kind">分类<select aria-label="壁纸分类"></select></label>
        </div>
      </div>
      <div class="ds-import" hidden>
        <div>
          <button type="button" data-site>哲风官网 ↗</button>
          <button type="button" data-pick>＋ 导入图片或视频</button>
          <button type="button" data-manage>管理</button>
          <input type="file" accept="image/jpeg,image/png,image/webp,video/mp4,video/webm" multiple hidden>
        </div>
        <small></small>
      </div>
      <div class="ds-swatches"></div>
    </div>
  </div>`);
const refresh=document.querySelector('#ds-refresh'), button=document.querySelector('#ds-wallkey');
const sheet=document.querySelector('#ds-chooser'), grid=sheet.querySelector('.ds-swatches');
const daily=sheet.querySelector('[data-daily]'), note=document.querySelector('#ds-wall-note');
const source=sheet.querySelector('.ds-source select'), kind=sheet.querySelector('.ds-kind select');
const importer=sheet.querySelector('.ds-import'), files=importer.querySelector('input');
if (localOnly) {
  sheet.querySelector('.ds-filters').remove();
  sheet.querySelector('[data-list="history"]').style.display='none';
  importer.querySelector('[data-site]').remove();
}
function showFilters(site=prefs.source) {
  source.value=site;
  kind.parentElement.hidden=site==='hao';
  kind.replaceChildren();
  for (const [key,choice] of Object.entries(categories))
    if (choice[site]) kind.add(new Option(choice.label,key));
  kind.value=prefs.category;
}
showFilters();
function notify(text) {
  clearTimeout(noticeTimer);
  note.textContent=text;
  note.hidden=false;
  noticeTimer=setTimeout(()=>{note.hidden=true;},2600);
}
function remember() {
  try { localStorage.setItem(key,JSON.stringify(prefs)); }
  catch (_) { notify('偏好仅本次有效'); }
}
function save(photo,remove) {
  if (library) library.save(photo,remove).catch(()=>notify('存储空间不足，壁纸仅本次有效'));
  else if (photo?.used) notify('无法保存，壁纸仅本次有效');
}
function active() {
  return panel && !panel.idle() && !panel.nightOn && !body.matches('.desk-locked,.night');
}
function prepare() {
  if (upcoming || fetching) return upcoming || fetching.promise;
  const task={controller:new AbortController()};
  fetching=task;
  task.promise=fetchPhoto(history,prefs.source,prefs.category,task.controller).then(photo=>{
    if (fetching!==task) return null;
    upcoming=photo;
    retryAt=0;
    save(photo);
    return photo;
  }).catch(()=>{
    if (fetching===task) retryAt=Date.now()+30*60000;
    return null;
  }).finally(()=>{if (fetching===task) fetching=null;});
  return task.promise;
}
function busy(on) {
  refresh.disabled=on;
  refresh.setAttribute('aria-busy',String(on));
}
function cancel() {
  generation++;
  busy(false);
}
function setSource(value,category=categoryFor(value,prefs.category)) {
  if (value===prefs.source && category===prefs.category) return;
  fetching?.controller.abort();
  fetching=null;
  if (upcoming) save(null,upcoming);
  upcoming=null;
  retryAt=0;
  prefs.source=value;
  prefs.category=category;
  showFilters();
  prefs.day=day();
  remember();
}
async function mediaUrl(photo) {
  return photo.video ? URL.createObjectURL(photo.blob) : (await decodePhoto(photo.blob)).src;
}
async function select(photo,token) {
  if (!photo) return false;
  let url;
  if (photo.blob) {
    try { url=await mediaUrl(photo); }
    catch (_) {
      if (photo===upcoming) upcoming=null;
      history=history.filter(p=>p!==photo);
      if (!photo.local) save(null,photo);
      if (token===generation) notify('图片损坏，请换一张');
      return false;
    }
    if (token!==generation || !active()) {
      URL.revokeObjectURL(url);
      return false;
    }
    if (photo===upcoming) upcoming=null;
    photo.used=Date.now();
    if (photo.local) {
      setSource('hao');
      save(photo);
    } else {
      history=[photo,...history.filter(p=>p!==photo)];
      save(photo,history.length>limit?history.pop():null);
    }
  }
  paint(photo,url);
  prefs.id=current;
  prefs.day=day();
  if (current==='black') prefs.daily=false;
  remember();
  return true;
}
function localNext() {
  // 最近使用会重新排序，离线轮换需独立的稳定顺序。
  const cached=history.filter(fromSource).sort((a,b)=>a.id.localeCompare(b.id));
  if (prefs.category!=='all') {
    if (!cached.length) return null;
    return cached[(cached.findIndex(p=>p.id===current)+1)%cached.length];
  }
  const pool=cached.length>1?cached:[...cached,...originals.filter(p=>p.id!=='black')];
  return pool[(pool.findIndex(p=>p.id===current)+1)%pool.length];
}
async function change(manual) {
  if (!active() || !sheet.hidden || refresh.disabled) return;
  const token=++generation;
  busy(true);
  if (localOnly) {
    const pool=[...originals.filter(p=>p.id!=='black'),...personal];
    await select(pool[(pool.findIndex(p=>p.id===current)+1)%pool.length],token);
    if (token===generation) busy(false);
    return;
  }
  if (prefs.source==='hao') {
    const others=personal.filter(p=>p.id!==current);
    if (others.length) await select(others[Math.floor(Math.random()*others.length)],token);
    else {
      prefs.day=day();
      remember();
      if (manual) notify('再导入一张即可轮换');
    }
    if (token===generation) busy(false);
    return;
  }
  const canFetch=navigator.onLine && (manual || Date.now()>=retryAt);
  const photo=upcoming || (canFetch ? await prepare() : null);
  if (token!==generation) return;
  if (active()) {
    const target=photo || localNext();
    if (!photo && manual) notify(target && target.id!==current?'已切换到缓存壁纸':'暂无该分类新图，已保留当前壁纸');
    if (!target || target.id===current) {
      if (!retryAt) retryAt=Date.now()+30*60000;
      busy(false);
      return;
    }
    if (!await select(target,token) && token===generation && active())
      await select(originals[current==='eva'?1:0],token);
  }
  if (token===generation) {
    busy(false);
    if (photo) checkDay();
  }
}
function checkDay() {
  syncMotion();
  if (!active()) {
    if (!sheet.hidden && (panel?.nightOn || body.matches('.desk-locked,.night'))) close();
    if (panel && refresh.disabled) cancel();
    return;
  }
  if (!sheet.hidden || !prefs.daily || refresh.disabled) return;
  if (prefs.day!==day()) {
    if (upcoming || Date.now()>=retryAt) change(false);
  }
  else if (!localOnly && prefs.source!=='hao' && navigator.onLine && !upcoming && Date.now()>=retryAt) prepare();
}

function renderList(name) {
  tabName=name;
  const recent=[...history,...personal.filter(p=>p.used)].sort((a,b)=>b.used-a.used).slice(0,limit);
  const list=name==='history'?recent:name==='personal'?personal:originals;
  for (const tab of sheet.querySelectorAll('[data-list]'))
    tab.setAttribute('aria-pressed',String(tab.dataset.list===name));
  sheet.querySelector('[data-list=history] span').textContent=recent.length+'/'+limit;
  importer.hidden=name!=='personal';
  importer.querySelector('[data-manage]').hidden=!personal.length;
  importer.querySelector('[data-manage]').textContent=managing?'完成':'管理';
  importer.querySelector('small').textContent=managing?'点两次移除副本，本机原文件会保留':
    '可多选 · 图片 ≤16 MB，MP4 / WebM ≤64 MB · '+personal.length+'/30';
  grid.classList.toggle('managing',managing && name==='personal');
  grid.replaceChildren();
  grid.scrollTop=0;
  if (!list.length) {
    grid.innerHTML=localOnly?'<p>可从本机导入图片或视频，视频会静音循环。</p>':
      name==='personal'?'<p>在哲风官网下载壁纸后，回到这里导入。<br>选中一张即可轮换，视频会静音循环。</p>':
      '<p>联网换图后，新壁纸会自动保存在这里</p>';
    return;
  }
  for (const photo of list) {
    const b=document.createElement('button');
    b.type='button';
    b.dataset.wall=photo.id;
    b.setAttribute('aria-pressed',String(photo.id===current));
    if (photo.id==='black') b.innerHTML='<span class="ds-black-swatch"></span>';
    else {
      const img=new Image();
      img.alt='';
      img.src=photo.thumb;
      b.append(img);
    }
    if (photo.blob) {
      b.title=photo.title+' · '+photo.credit;
      const credit=document.createElement('span');
      credit.className='ds-photo-id';
      credit.textContent=photo.video?'▶ 动态':photo.id.startsWith('PIA')?'NASA / '+photo.id:
        photo.id.startsWith('wh-')?'Wallhaven / '+photo.id.slice(3):photo.credit;
      b.append(credit);
    }
    const caption=document.createElement('span'), detail=document.createElement('small');
    caption.className='ds-caption';
    const title=document.createElement('span');
    title.textContent=photo.label;
    caption.append(title);
    detail.textContent=photo.local && managing?'移除':!photo.blob?photo.note:
      photo.used?day(new Date(photo.used)).slice(5).replace('-','/'):'未使用';
    caption.append(detail);
    b.append(caption);
    grid.append(b);
  }
}
function close() {
  if (sheet.hidden) return;
  cancel();
  managing=false;
  showFilters();
  sheet.hidden=true;
  grid.replaceChildren();
  button.setAttribute('aria-expanded','false');
  if (active()) button.focus({preventScroll:true});
  checkDay();
}
function open() {
  if (!sheet.hidden || !active()) return;
  cancel();
  note.hidden=true;
  daily.setAttribute('aria-checked',String(prefs.daily));
  renderList(localOnly ? (find(current)?.local?'personal':'originals') :
    prefs.source==='hao'?'personal':find(current)?.blob?'history':'originals');
  sheet.hidden=false;
  syncMotion();
  button.setAttribute('aria-expanded','true');
  (grid.querySelector('[aria-pressed=true]')||daily).focus({preventScroll:true});
}
button.addEventListener('click',e=>{e.stopPropagation();open();});
refresh.addEventListener('click',e=>{e.stopPropagation();change(true);});
source.addEventListener('change',()=>{
  managing=false;
  if (source.value==='hao') {
    showFilters('hao');
    renderList('personal');
    return;
  }
  if (source.value===prefs.source) { showFilters();return; }
  setSource(source.value);
  close();
  change(true);
});
kind.addEventListener('change',()=>{
  if (!categories[kind.value]?.[prefs.source] || kind.value===prefs.category) return;
  setSource(prefs.source,kind.value);
  close();
  change(true);
});
files.addEventListener('change',async()=>{
  const batch=Array.from(files.files);
  files.value='';
  if (!batch.length || importing) return;
  importing=true;
  const token=++generation;
  const pick=importer.querySelector('[data-pick]');
  const label=pick.textContent;
  let first,failed=0,reason;
  try {
    for (let i=0;i<batch.length && token===generation;i++) {
      pick.textContent='导入中 '+(i+1)+'/'+batch.length;
      try {
        const photo=await importPhoto(batch[i],personal);
        if (token!==generation) break;
        if (!personal.includes(photo)) {
          if (!library) throw new Error('存储不可用');
          await library.save(photo);
          personal.unshift(photo);
        }
        if (!first) first=photo;
      } catch (err) {
        failed++;
        reason=err.name==='Error'?err.message:'文件不可读或存储不足';
      }
    }
  } finally {
    pick.textContent=label;
    importing=false;
  }
  if (token!==generation) return;
  if (first && await select(first,token)) close();
  else if (!sheet.hidden) renderList('personal');
  if (failed) notify(failed+' 个未导入 · '+reason);
});
async function removeLocal(selected,photo) {
  if (deleting!==selected) {
    if (deleting) deleting.querySelector('small').textContent='移除';
    deleting=selected;
    selected.querySelector('small').textContent='确认移除';
    return;
  }
  deleting=null;
  personal=personal.filter(p=>p!==photo);
  save(null,photo);
  if (!personal.length) {
    managing=false;
    if (prefs.source==='hao') setSource('cn');
  }
  if (current===photo.id) await select(personal[0]||history[0]||originals[0],++generation);
  renderList('personal');
}
sheet.addEventListener('click',async e=>{
  e.stopPropagation();
  if (e.target===sheet || e.target.closest('[data-close]')) return close();
  if (e.target.closest('[data-site]')) {
    if (window.Android?.openHaoWallpaper) window.Android.openHaoWallpaper();
    else window.open('https://haowallpaper.com/','_blank','noopener,noreferrer');
    return;
  }
  if (e.target.closest('[data-pick]')) {
    if (!importing) { managing=false;renderList('personal');files.click(); }
    return;
  }
  if (e.target.closest('[data-manage]')) {
    if (!importing) { managing=!managing;renderList('personal'); }
    return;
  }
  if (e.target.closest('[data-daily]')) {
    prefs.daily=!prefs.daily;
    prefs.day=day();
    daily.setAttribute('aria-checked',String(prefs.daily));
    remember();
    return;
  }
  const tab=e.target.closest('[data-list]');
  if (tab) {
    generation++;
    managing=false;
    showFilters();
    renderList(tab.dataset.list);
    return;
  }
  const selected=e.target.closest('[data-wall]');
  if (!selected) return;
  if (managing && tabName==='personal') return removeLocal(selected,find(selected.dataset.wall));
  const token=++generation;
  if (await select(find(selected.dataset.wall),token)) close();
  else if (token===generation) renderList(tabName);
});
document.addEventListener('keydown',e=>{
  if (sheet.hidden) return;
  if (e.key==='Escape') {e.preventDefault();close();}
  if (e.key==='Tab') {
    const buttons=[...sheet.querySelectorAll('button,select')].filter(b=>b.offsetWidth),i=buttons.indexOf(document.activeElement);
    e.preventDefault();
    buttons[(i+(e.shiftKey?-1:1)+buttons.length)%buttons.length].focus();
  }
  e.stopPropagation();
},true);
window.deskCloseWallpaper=()=>{ if (sheet.hidden) return false;close();return true; };
window.deskCanReload=()=>!document.hidden && !importing && sheet.hidden &&
  !document.body.classList.contains('desk-locked') &&
  !document.querySelector('.ds-skins:not([hidden]),#overview:not([hidden]),#pSheet:not([hidden])');

async function start() {
  library=await openPhotos().catch(()=>null);
  const photos=library?.photos||[];
  personal=photos.filter(p=>p.local).sort((a,b)=>b.used-a.used);
  if (prefs.source==='hao' && !personal.length) setSource('cn');
  history=photos.filter(p=>p.used && !p.local).sort((a,b)=>b.used-a.used);
  // 旧来源已展示过的图仍可手选，未展示的预取图不得进入新轮换。
  for (const photo of photos.filter(p=>!p.used && !p.local)) {
    if (!upcoming && fromSource(photo) && (photo.category||'all')===prefs.category) upcoming=photo;
    else save(null,photo);
  }
  const saved=find(prefs.id);
  if (saved?.blob) {
    try { paint(saved,await mediaUrl(saved)); }
    catch (_) {
      history=history.filter(p=>p!==saved);
      if (!saved.local) save(null,saved);
    }
  }
  prefs.id=current;
  remember();
  panel=await import('./main.js');
  button.disabled=false;
  busy(false);
  new MutationObserver(checkDay).observe(body,{attributes:true,attributeFilter:['class']});
  // 转屏时桌宠选择器会随页面重建。
  const pickers=new MutationObserver(syncMotion);
  pickers.observe(panel.pager,{subtree:true,attributes:true,attributeFilter:['hidden']});
  pickers.observe(document.getElementById('dots'),{childList:true});
  document.addEventListener('visibilitychange',checkDay);
  window.addEventListener('desk-pause',checkDay);
  window.addEventListener('desk-resume',checkDay);
  window.addEventListener('pageshow',checkDay);
  window.addEventListener('online',()=>{retryAt=0;checkDay();});
  setInterval(checkDay,60000);
  checkDay();
}
start();
