import { wallpaperResource } from './feed.js';

// 分类只使用各站实际支持的编号。共用名称便于切换图源后保留选择。
export const categories={
  anime:{label:'二次元',cn:26,bh:'dongman',wh:'010'},
  all:{label:'全部',cn:'all',bh:'all',wh:'111'},
  nature:{label:'风景',cn:9,bh:'fengjing'},
  games:{label:'游戏',cn:5,bh:'youxi'},
  space:{label:'星空',bh:'yuzhou'},
  pets:{label:'萌宠',cn:14,bh:'mengchong'},
  art:{label:'艺术',bh:'yishu'},
  simple:{label:'简约',bh:'jianyue'},
  fresh:{label:'清新',cn:15,bh:'weimei'},
  motors:{label:'机车',cn:12,bh:'jiche'},
  film:{label:'影视',cn:7,bh:'yingshi'},
  tech:{label:'科技',cn:22,bh:'keji'},
  people:{label:'人物',cn:6,bh:'renwu',wh:'001'},
  food:{label:'美食',bh:'meishi'},
  general:{label:'综合',wh:'100'},
  uhd:{label:'4K',cn:36},
  style:{label:'时尚',cn:10},
  sports:{label:'体育',cn:16},
  words:{label:'文字',cn:35},
  holidays:{label:'节日',cn:13},
  calendar:{label:'月历',cn:29},
  stars:{label:'明星',cn:11},
  love:{label:'爱情',cn:30},
  children:{label:'宝宝',cn:18}
};
const maxDownload=8*1024*1024;
const validId=id=>/^cn-[a-f0-9]{32}$/.test(id) || /^wh-[a-z0-9]{6}$/.test(id) || /^PIA\d{5,6}$/.test(id)
  || /^bh-[1-9]\d{0,7}$/.test(id) || /^hao-[a-f0-9]{64}$/.test(id);
const groups=Object.values(categories).map(c=>c.cn).filter(Number.isInteger);
const sources={cn:{list:domestic},bh:{list:bizhihui},wh:{list:wallhaven}};

function shuffle(rows) {
  for (let i=rows.length-1;i>0;i--) {
    const j=Math.floor(Math.random()*(i+1));
    [rows[i],rows[j]]=[rows[j],rows[i]];
  }
  return rows;
}

// 首批混合最新图片，此后随机取不同分类，每轮覆盖所有分类。
async function domestic(signal,category,cache) {
  if (!cache.remaining?.length) cache.remaining=[...shuffle(groups.slice()),'new'];
  const group=category==='all'?cache.remaining.pop():categories[category].cn;
  const response=await wallpaperResource('list-'+group,signal);
  const {data}=await response.json();
  const items=[];
  for (const item of data) {
    if (category!=='all' && Number(item.class_id)!==group) continue;
    const match=/^https?:\/\/cdn-hsyq-static\.shanhutech\.cn\/bizhi\/staticwp\/(\d{6}\/([a-f0-9]{32})--\d{1,12}\.jpg)$/.exec(item.url);
    if (!match) continue;
    const label=String(item.category||'综合').slice(0,6);
    items.push({id:'cn-'+match[2],name:match[1],label,credit:'360 壁纸',title:String(item.tag||label).slice(0,80)});
  }
  return shuffle(items).slice(0,category!=='all'?items.length:group==='new'?6:2);
}

// 热门榜按页抽取。只识别本站公开详情和大图，不把网页插入面板。
async function bizhihui(signal,category,cache) {
  const all=category==='all';
  const page=all?(cache.pages?.pop()||2):(cache.next||1);
  const name=all?'hot-'+page:'rank-'+categories[category].bh+'-'+page;
  const listing=await (await wallpaperResource(name,signal)).text();
  if (!all) {
    cache.next=page<999 && listing.includes('rel="next"')?page+1:1;
  } else if (page===2) {
    const end=listing.match(/\/page\/(\d{1,3})\/\?order=views"\s+rel="last"/);
    const last=Math.min(200,Number(end?.[1])||10);
    cache.pages=shuffle(Array.from({length:Math.max(0,last-2)},(_,i)=>i+3));
  }
  const paths=listing.matchAll(/<a\s[^>]*?href="https:\/\/www\.bizhihui\.com\/p\/([1-9]\d{0,7})\.html"/g);
  const ids=new Set(Array.from(paths,m=>m[1]));
  return shuffle([...ids]).map(id=>({id:'bh-'+id,name:'detail-'+id,label:categories[category].label,
    credit:'壁纸汇',title:'https://www.bizhihui.com/p/'+id+'.html'}));
}

// 从近月热榜的随机页取一小批，避免每次换图都重新请求榜单。
async function wallhaven(signal,category,cache) {
  const {pageCount=1,lastPage=0}=cache;
  let page=1+Math.floor(Math.random()*pageCount);
  if (page===lastPage) page=page%pageCount+1;
  const response=await wallpaperResource('top-'+categories[category].wh+'-'+page,signal);
  const {data,meta}=await response.json();
  cache.pageCount=Math.min(999,Math.max(1,Number(meta?.last_page)||1));
  cache.lastPage=page;
  const pool=[];
  for (const item of data) {
    const {id,file_type:type,dimension_x:w,dimension_y:h}=item;
    if (category!=='all' && item.category!==category) continue;
    if (!/^[a-z0-9]{6}$/.test(id) || item.purity!=='sfw' ||
        !['image/jpeg','image/png'].includes(type) || !(item.file_size>0 && item.file_size<=maxDownload) ||
        !(w*h<=16000000 && Math.min(w,h)>=720)) continue;
    const name=id+(type==='image/png'?'.png':'.jpg');
    if (item.path!=='https://w.wallhaven.cc/full/'+id.slice(0,2)+'/wallhaven-'+name) continue;
    pool.push({id:'wh-'+id,name,label:categories[item.category]?.label||'综合',credit:'Wallhaven',
      title:'https://wallhaven.cc/w/'+id});
  }
  return shuffle(pool);
}

export async function decodePhoto(blob) {
  const url=URL.createObjectURL(blob);
  const img=new Image();
  try {
    img.src=url;
    await img.decode();
    return img;
  } catch (err) {
    URL.revokeObjectURL(url);
    throw err;
  }
}

async function download(item, signal) {
  let name=item.name;
  if (item.id.startsWith('bh-')) {
    const html=await (await wallpaperResource(name,signal)).text();
    const match=html.match(/<img\s[^>]*?src="https:\/\/www\.bizhihui\.com\/zb_users\/cache\/thumbs\/([a-f0-9]{32}-1920-1080-0\.(?:jpg|png|webp))"[^>]*>/);
    if (!match) throw new Error('未找到壁纸汇大图');
    name=match[1];
    const title=match[0].match(/\balt="([^"]{1,160})"/)?.[1];
    if (title) item.label=title.replace(/^\d+ +/,'').split(/\s+/).slice(0,2).join(' ').slice(0,10);
  }
  const data=await (await wallpaperResource(name,signal)).blob();
  if (data.size>maxDownload) throw new Error('图片过大');
  return preparePhoto(item,data);
}

async function preparePhoto(item,data) {
  if (!/^image\/(jpeg|png|webp)(;|$)/.test(data.type)) throw new Error('图片格式异常');
  const img=await decodePhoto(data);
  const canvas=document.createElement('canvas');
  try {
    const w=img.naturalWidth,h=img.naturalHeight;
    if (w*h>36000000 || Math.min(w,h)<(item.local?240:720)) throw new Error('图片尺寸异常');
    function scale(edge) {
      const factor=Math.min(1,edge/Math.max(w,h));
      canvas.width=Math.round(w*factor);
      canvas.height=Math.round(h*factor);
      canvas.getContext('2d').drawImage(img,0,0,canvas.width,canvas.height);
    }
    // 缓存时仅等比缩小，横竖屏都用整张图片。
    scale(2160);
    const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.88));
    if (!blob || blob.size>2*1024*1024) throw new Error('图片压缩失败');
    scale(320);
    return {...item,blob,thumb:canvas.toDataURL('image/jpeg',.82),used:0};
  } finally {
    canvas.width=canvas.height=0;
    URL.revokeObjectURL(img.src);
  }
}

// 系统文件选择器只临时授予读取权。复制用户选中的文件，重启后不依赖原 URI。
export async function importPhoto(file,personal) {
  const video=/^video\/(mp4|webm)$/.test(file.type);
  if (!file.size || file.size>(video?64:16)*1024*1024) throw new Error('文件大小超限');
  const bytes=await file.arrayBuffer();
  // 局域网 HTTP 页面可能没有 subtle，改用本地编号并比较实际保存的副本。
  const digest=crypto.subtle ? await crypto.subtle.digest('SHA-256',bytes) : crypto.getRandomValues(new Uint8Array(32));
  const id='hao-'+Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
  const exists=personal.find(p=>p.id===id);
  if (exists) return exists;
  const label=file.name.replace(/\.[^.]+$/,'').slice(0,48)||'我的壁纸';
  const item={id,local:true,video,label,credit:video?'动态壁纸':'导入图片',title:label,used:0};
  const blob=new Blob([bytes],{type:file.type});
  const photo=video ? {...item,blob,thumb:await videoFrame(blob)} : await preparePhoto(item,blob);
  if (!crypto.subtle) {
    let data;
    for (const prior of personal) {
      if (prior.blob.size!==photo.blob.size || prior.blob.type!==photo.blob.type) continue;
      if (!data) data=new Uint8Array(video ? bytes : await photo.blob.arrayBuffer());
      const saved=new Uint8Array(await prior.blob.arrayBuffer());
      if (data.every((byte,i)=>byte===saved[i])) return prior;
    }
  }
  if (personal.length>=30) throw new Error('导入库已满');
  if (personal.reduce((total,p)=>total+p.blob.size,photo.blob.size)>256*1024*1024)
    throw new Error('导入库空间不足');
  return photo;
}

async function videoFrame(blob) {
  const media=document.createElement('video');
  const url=URL.createObjectURL(blob);
  let timer;
  try {
    media.muted=true;
    media.playsInline=true;
    media.preload='auto';
    await new Promise((resolve,reject)=>{
      media.onloadeddata=resolve;
      media.onerror=()=>reject(new Error('本机不支持此视频'));
      timer=setTimeout(()=>reject(new Error('视频解码超时')),12000);
      media.src=url;
    });
    const w=media.videoWidth,h=media.videoHeight;
    if (!w || !h || w*h>4096*2160) throw new Error('视频尺寸异常');
    const canvas=document.createElement('canvas');
    const k=Math.min(1,480/Math.max(w,h));
    canvas.width=Math.round(w*k);
    canvas.height=Math.round(h*k);
    canvas.getContext('2d').drawImage(media,0,0,canvas.width,canvas.height);
    return canvas.toDataURL('image/jpeg',.86);
  } finally {
    clearTimeout(timer);
    media.onloadeddata=media.onerror=null;
    media.removeAttribute('src');
    media.load();
    URL.revokeObjectURL(url);
  }
}

export async function fetchPhoto(photos,source,category,controller) {
  const site=sources[source];
  if (Date.now()<site.limitedUntil) throw new Error('图库请求过于频繁');
  if (site.cache?.category!==category) site.cache={category};
  const cache=site.cache;
  const excluded=new Set(photos.map(p=>p.id));
  const timer=setTimeout(()=>controller.abort(),20000);
  try {
    for (let n=0;n<2;n++) {
      if (!cache.pool?.length || Date.now()>=cache.expires) {
        cache.pool=await site.list(controller.signal,category,cache);
        cache.expires=Date.now()+86400000;
      }
      cache.pool=cache.pool.filter(item=>!excluded.has(item.id));
      if (!cache.pool.length) {
        if (source==='cn' && category!=='all') break;
        continue;
      }
      try {
        return await download({...cache.pool.pop(),category},controller.signal);
      } catch (err) {
        if (controller.signal.aborted || err.status===429) throw err;
      }
    }
    throw new Error('没有可用的新图');
  } catch (err) {
    if (err.status===429) site.limitedUntil=Date.now()+60000;
    throw err;
  } finally { clearTimeout(timer); }
}

// 在线缓存和用户导入文件共用图库，导入文件不参加自动淘汰。
export async function openPhotos() {
  const db = await new Promise((resolve,reject)=>{
    const req=indexedDB.open('desk-space',1);
    req.onupgradeneeded=()=>req.result.createObjectStore('photos',{keyPath:'id'});
    req.onsuccess=()=>resolve(req.result);
    req.onerror=()=>reject(req.error);
  });
  const photos = await new Promise((resolve,reject)=>{
    const req=db.transaction('photos').objectStore('photos').getAll();
    req.onsuccess=()=>resolve(req.result);
    req.onerror=()=>reject(req.error);
  });
  function save(photo,remove) {
    return new Promise((resolve,reject)=>{
      const tx=db.transaction('photos','readwrite'), store=tx.objectStore('photos');
      if (photo) store.put(photo);
      if (remove) store.delete(remove.id);
      tx.oncomplete=resolve;
      tx.onabort=()=>reject(tx.error);
    });
  }
  return {photos:photos.filter(p=>validId(p.id) && p.blob instanceof Blob && p.thumb?.startsWith('data:image/jpeg;')),save};
}
