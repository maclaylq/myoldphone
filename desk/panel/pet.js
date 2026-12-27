import { caps, pilot, portrait, skins } from './pilot.js';
import { connected, current, lockNow } from './feed.js';

// 姿势只在本页存活。两个手臂共用一个绘制回调，静止时不跑逐帧循环。
function actor(scene,id) {
  scene.innerHTML=pilot(id);
  const gaze=['panda','fox','rabbit'].includes(id) ? .13 : 1;
  const find=s=>scene.querySelector(s);
  const head=find('.pt-head'), eyes=scene.querySelectorAll('.pt-iris');
  const keys=scene.querySelectorAll('.pt-key'), labels=scene.querySelectorAll('.pt-callout');
  const mouse={node:find('.pt-mouse'),x:424,y:341};
  const hands=[...scene.querySelectorAll('.pt-arm')].map((arm,i)=>({
    node:arm.querySelector('.pt-hand'), sleeve:arm.querySelectorAll('.pt-sleeve path'),
    x:i?424:130,y:i?319:259, shoulder:i?312:150, side:i?1:-1,
    cap:-1, label:labels[i], release:0, rest:0
  }));
  const parts=[mouse,...hands];
  let raf=0, mask=0, dx=0, dy=0, center=0, lastAction=performance.now();

  function draw(p) {
    const x=p.x.toFixed(1), y=p.y.toFixed(1);
    p.node.setAttribute('transform','translate('+x+' '+y+')');
    if (p.sleeve) {
      const elbow = (p.side<0?Math.min:Math.max)(p.x,p.shoulder) + 26*p.side;
      const line='M'+p.shoulder+' 251Q'+elbow.toFixed(1)+' 233 '+x+' '+(p.y-15).toFixed(1);
      p.sleeve.forEach(path=>path.setAttribute('d',line));
    }
  }
  function animate(t) {
    raf=0;
    for (const p of parts) {
      if (!p.move) continue;
      const {start,x,y,tx,ty,lift,ms}=p.move;
      const phase=Math.max(0,Math.min(1,(t-start)/ms));
      const ratio=1-(1-phase)**3;
      p.x=x+(tx-x)*ratio;
      p.y=y+(ty-y)*ratio-lift*Math.sin(Math.PI*phase);
      draw(p);
      if (phase===1) p.move=null;
      else if (!raf) raf=requestAnimationFrame(animate);
    }
  }
  function aim(p,tx,ty,lift=0) {
    p.move={start:performance.now(),x:p.x,y:p.y,tx,ty,lift,ms:lift?57:72};
    if (!raf) raf=requestAnimationFrame(animate);
  }
  function look() {
    const pressing=hands.find(h=>h.cap>=0);
    const x=dx || (pressing ? (caps[pressing.cap].x-196)/165 : 0);
    const y=dy || (pressing ? 1 : 0);
    head.style.transform='translate('+x*4+'px,'+y*4+'px) rotate('+x*2.7+'deg)';
    eyes.forEach(eye=>{eye.style.transform='translate('+x*3.2*gaze+'px,'+y*2*gaze+'px)';});
  }
  function steer(x,y) {
    dx=x;dy=y;
    aim(mouse,424+21*x,341+13*y);
    if (hands[1].cap<0) {
      clearTimeout(hands[1].rest);
      aim(hands[1],424+21*x,319+13*y);
    }
    look();
  }
  function strike(hand,index) {
    clearTimeout(hand.release);
    clearTimeout(hand.rest);
    hand.release=0;
    hand.cap=index;
    hand.label.classList.toggle('shown',index>=0);
    if (index>=0) {
      const target=caps[index], label=hand.label.querySelector('text');
      label.textContent=target.label;
      label.setAttribute('font-size',index===36?23:37);
    }
    // 落键与亮灯同帧，连敲同一键也从抬起的位置立即落下。
    hand.move=null;
    hand.x=caps[index]?.x ?? 132;
    hand.y=(caps[index]?.y ?? 307)-23;
    draw(hand);
    look();
  }
  function release(hand) {
    hand.release=0;
    hand.cap=-1;
    hand.label.classList.remove('shown');
    hand.label.querySelector('text').textContent='';
    // 连打时手留在键盘上方，避免每个字都往返于鼠标和键盘。
    const rest=()=>aim(hand,hand.side<0?130:424+21*dx,hand.side<0?259:319+13*dy,7);
    if (hand.side>0 && (dx || dy)) rest();
    else {
      aim(hand,hand.x,hand.y-17,4);
      hand.rest=setTimeout(rest,260);
    }
    look();
  }
  // 键帽位数超过 32，按安全整数取位，不用会截断的位运算。
  const pressed=(value,i)=>Math.floor(value/2**i)%2===1;
  function pose(next,x,y) {
    if (next || x || y) {
      lastAction=performance.now();
      scene.classList.remove('napping');
    }
    if (x || y) {
      clearTimeout(center);
      center=0;
      if (x!==dx || y!==dy) steer(x,y);
    } else if ((dx || dy) && !center) {
      center=setTimeout(()=>{center=0;steer(0,0);},190);
    }
    if (next===mask) return;
    const targets=[-1,-1];
    keys.forEach((node,i)=>{
      const down=pressed(next,i), was=pressed(mask,i);
      if (down!==was) node.classList.toggle('down',down);
      if (!down) return;
      const side=caps[i].x<197?0:1;
      const prior=targets[side];
      if (!was || prior<0 || (hands[side].cap===i && pressed(mask,prior))) targets[side]=i;
    });
    if (pressed(next,caps.length) && targets[0]<0) targets[0]=-2;
    mask=next;
    hands.forEach((hand,i)=>{
      if (targets[i]===-1) {
        if (hand.cap!==-1 && !hand.release)
          hand.release=setTimeout(()=>release(hand),28);
      } else if (hand.release || hand.cap!==targets[i]) {
        strike(hand,targets[i]);
      }
    });
  }
  function reset() {
    cancelAnimationFrame(raf);
    clearTimeout(center);
    mask=raf=dx=dy=center=0;
    keys.forEach(node=>node.classList.remove('down'));
    hands.forEach(hand=>{
      clearTimeout(hand.release);
      clearTimeout(hand.rest);
      hand.release=0;
      hand.cap=-1;
      hand.label.classList.remove('shown');
      hand.label.querySelector('text').textContent='';
    });
    parts.forEach((p,i)=>{
      p.move=null;
      p.x=[424,130,424][i];
      p.y=[341,259,319][i];
      draw(p);
    });
    lastAction=performance.now();
    scene.classList.remove('napping');
    look();
  }
  reset();
  return {pose,reset,tick(){
    scene.classList.toggle('napping',!mask && performance.now()-lastAction>22000);
  }};
}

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
    if (!want) status(paused?'已暂停联动':connected?'未连接键鼠':'等待 Mac');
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
