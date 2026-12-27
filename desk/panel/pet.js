import { actor } from './actor.js';
import { portrait, skins } from './pilot.js';
import { connected, current, lockNow } from './feed.js';

let paused=false, skin=skins[0][0];
try { paused=localStorage.getItem('desk-pet-paused')==='1'; } catch (_) {}
try {
  const saved=localStorage.getItem('desk-pet-skin');
  if (skins.some(([id])=>id===saved)) skin=saved;
} catch (_) {}

export function createPet(scene,receiver,pageId) {
  const button=receiver.querySelector('.ds-signal'), message=button.querySelector('span');
  const dress=receiver.querySelector('.ds-dress'), picker=receiver.querySelector('.ds-skins');
  let pet=actor(scene,skin);
  let panel, destroyed=false, watching=false, state='';
  const overlays=['ds-chooser','overview','pSheet'].map(id=>document.getElementById(id)).filter(Boolean);
  function markSelection() {
    for (const option of picker.querySelectorAll('[data-skin]'))
      option.setAttribute('aria-pressed',String(option.dataset.skin===skin));
  }
  function closePicker() {
    if (picker.hidden) return false;
    picker.hidden=true;
    receiver.classList.remove('dressing');
    dress.setAttribute('aria-expanded','false');
    picker.replaceChildren();
    return true;
  }
  dress.addEventListener('click',event=>{
    event.stopPropagation();
    const tiles=skins.map(([id,name])=>
      `<button type="button" data-skin="${id}">${portrait(id)}<span>${name}</span></button>`);
    picker.innerHTML=`<div class="pt-heading">桌宠形象<button type="button" data-done>完成</button></div>
      <div class="pt-modes">${tiles.slice(0,3).join('')}</div>
      <div class="pt-others">${tiles.slice(3).join('')}</div>`;
    markSelection();
    dress.setAttribute('aria-expanded','true');
    receiver.classList.add('dressing');
    picker.hidden=false;
  });
  picker.addEventListener('click',event=>{
    event.stopPropagation();
    if (event.target.closest('[data-done]')) return closePicker();
    const choice=event.target.closest('[data-skin]')?.dataset.skin;
    if (!choice || choice===skin) return;
    pet.reset();
    skin=choice;
    pet=actor(scene,skin);
    markSelection();
    try { localStorage.setItem('desk-pet-skin',skin); } catch (_) {}
  });
  window.deskCloseSkins=closePicker;
  function status(label,live=false) {
    if (label===state) return;
    state=message.textContent=label;
    button.classList.toggle('live',live);
    button.setAttribute('aria-pressed',String(!paused));
    button.setAttribute('aria-label',paused?'恢复键鼠联动':'暂停键鼠联动');
  }
  function receive(mask,x,y) {
    if (!watching) return;
    if (mask===-1) return lockNow();
    if (mask<0) {
      const text=mask===-2?'安全输入 · 已暂停':'正在重连';
      if (state!==text) pet.reset();
      return status(text);
    }
    status('键鼠联动',true);
    pet.pose(mask,x,y);
  }
  function sync() {
    const here=!destroyed && panel && panel.pages[panel.curPage]?.id===pageId;
    if (!here || panel.nightOn || current.locked || scene.hidden) closePicker();
    const shown=here &&
      !panel.idle() && !panel.nightOn && !current.locked && !scene.hidden &&
      !overlays.some(el=>!el.hidden);
    scene.classList.toggle('awake',Boolean(shown));
    const want=Boolean(shown && picker.hidden && !paused && connected && window.Android?.watchPet);
    if (want!==watching) {
      watching=want;
      if (want) window.deskPose=receive;
      else {
        if (window.deskPose===receive) delete window.deskPose;
        pet.reset();
      }
      window.Android.watchPet(want);
      status(want?'连接中':'');
    }
    if (!want) status(paused?'已暂停联动':connected?'未连接键鼠':'等待电脑');
    if (shown) pet.tick();
  }
  button.addEventListener('click',event=>{
    event.stopPropagation();
    paused=!paused;
    try { localStorage.setItem('desk-pet-paused',paused?'1':'0'); } catch (_) {}
    sync();
  });
  const observer=new MutationObserver(sync);
  observer.observe(document.body,{attributes:true,attributeFilter:['class']});
  observer.observe(picker,{attributes:true,attributeFilter:['hidden']});
  overlays.forEach(el=>observer.observe(el,{attributes:true,attributeFilter:['hidden']}));
  const events=['desk-pause','desk-resume','desk-connection'];
  events.forEach(name=>window.addEventListener(name,sync));
  document.addEventListener('visibilitychange',sync);
  import('./main.js').then(main=>{
    if (destroyed) return;
    panel=main;
    panel.pager.addEventListener('scroll',sync,{passive:true});
    sync();
  });
  return {sync,destroy(){
    destroyed=true;
    sync();
    if (window.deskCloseSkins===closePicker) delete window.deskCloseSkins;
    observer.disconnect();
    panel?.pager.removeEventListener('scroll',sync);
    document.removeEventListener('visibilitychange',sync);
    events.forEach(name=>window.removeEventListener(name,sync));
  }};
}
