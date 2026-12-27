// 七段显示管。四个字位始终固定，不随数字宽度跳动。
const segments = [
  'M7 0H43L48 5 43 10H7L2 5Z',
  'M50 7V42L45 47 40 42V12L45 7 48 5Z',
  'M50 54V89L48 91 40 84V54L45 49Z',
  'M7 86H43L48 91 43 96H7L2 91Z',
  'M0 54L5 49 10 54V84L2 91 0 89Z',
  'M0 7L2 5 10 12V42L5 47 0 42Z',
  'M7 43H43L48 48 43 53H7L2 48Z'
];
const codes = [63,6,91,79,102,109,125,7,127,111];
function digit(n,x) {
  const bits=codes[Number(n)];
  return `<g transform="translate(${x} 2)">`+segments.map((d,i)=>
    `<path class="${bits & (1<<i)?'lit':'dormant'}" d="${d}"/>`).join('')+'</g>';
}
export function clockFace(t) {
  return `<div class="ds-time" role="img" aria-label="${t}">
    <svg aria-hidden="true" viewBox="0 0 260 100" preserveAspectRatio="xMidYMid meet">
      <g transform="translate(8 0) skewX(-4)">${digit(t[0],0)}${digit(t[1],60)}
      <path class="lit" d="M122 26h9v10h-9zm0 38h9v10h-9z"/>
      ${digit(t[3],142)}${digit(t[4],202)}</g>
    </svg></div>`;
}

// 两种取向分别排机壳零件。留出屏幕中心，只绘制四周的折边与接缝。
function casing(w,h,orientation) {
  const id='bolt-'+orientation;
  const m=w/2;
  const screw=(x,y,angle=0)=>`<use href="#${id}" transform="translate(${x} ${y}) rotate(${angle})"/>`;
  const vents=(x,y,count,step=5)=>Array.from({length:count},(_,i)=>
    `<path d="M${x+i*step} ${y}l-2 5h2l2-5z" fill="#131c22" stroke="#0b1216" stroke-width=".5"/>`).join('');
  const seam=(x,y)=>`<path d="M${x} ${y}v6l5 5v8" fill="none" stroke="#0d1920" stroke-width="1.2"/>
    <path d="M${x+1.5} ${y}v5.7l5 5v7" fill="none" stroke="#a4a994" stroke-width=".7"/>`;
  const side=(right)=>`<g transform="${right?'translate('+w+' 0) scale(-1 1)':''}">
    <path fill="#273840" d="M0 0h38L13 29v44l-4 7v${h-165}l5 8v50l24 27H0Z"/>
    <path fill="#627778" d="M0 0h27L10 28v44l-4 8v${h-165}l5 9v36L0 ${h-18}Z"/>
    <path d="M10 25v44l-5 11v${h-165}l6 10v43M2 85v${h-180}" fill="none" stroke="#17272e" stroke-width="1"/>
    <path d="M8 26l-.7 43-4.2 10v${h-164}l5.4 10v37" fill="none" stroke="#a6afa1" stroke-width=".9"/>
    <path d="M0 29l10-3M0 35l10-4M0 ${h-61}l10 5M0 ${h-58}l10 5" stroke="#182427" stroke-width="1.3"/>
    <path fill="#ae5439" d="M0 44l8-3v14l-8 4z"/>
    <path fill="#171d21" stroke="#939b90" stroke-width=".7" d="M0 ${h/2-22}h4v37H0"/>
  </g>`;
  return `<svg class="ds-housing ${orientation}" aria-hidden="true" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">
    <defs><g id="${id}"><circle r="3.7" fill="#101d21"/><circle r="2.65" cy="-.26" fill="#b7b69d" stroke="#42545a" stroke-width=".75"/>
    <path d="M-2 0h4" stroke="#172226" stroke-width="1.2"/></g></defs>
    ${side(false)}${side(true)}
    <g stroke-linejoin="round" stroke="#131b20" stroke-width="1.2">
      <path fill="#17252d" d="M0 0h${w}v33l-12-5-9-10h-74l-8-6H${m+53}l-6 5h-94l-7-5H101l-8 6H22l-10 11-12 5z"/>
      <path fill="#738687" d="M-2 -2H${w+2}v30l-13-5-9-10h-74l-9-6H${m+51}l-5 5h-90l-6-5H102l-9 6H21L10 24l-12 4z"/>
      <path fill="#44595f" d="M0 19l20-8h70l12-8h${m-144}l5 5h84l5-5H${w-105}l12 8h73l20 8v9l-12-5-9-10h-74l-9-6H${m+51}l-5 5h-90l-6-5H102l-9 6H21L10 24 0 28Z" stroke="none"/>
      <path d="M0 23l19-13h72l11-7h${m-147}l5 5h81l5-5H${w-104}l12 7h72l20 13" stroke="#c6c6ae" stroke-width="1.1" fill="none"/>
      <path fill="#ad462b" d="M20 0h44l-6 11H19l-7 5V8z"/>
      <path d="M19 2h42l-3 5H17Z" fill="#ed783b" stroke="none"/>
      <path d="M24 1l-5 9m14-9-5 9m14-9-5 9" stroke="#212728" stroke-width="4.3"/>
      <path fill="#142327" d="M${m-32} 0h64l-5 7h-55z"/>
      <path fill="#bdcfb6" d="M${m-21} 2h11v2h-11zM${m-6} 2H${m+5}v2h-11z" stroke="none"/>
      <path fill="#fe844a" d="M${m+9} 2h12v2h-12z" stroke="none"/>
      <path d="M${w-49} 0l7 6v9m-2-10v7M91 0v9l-5 7" fill="none"/>
    </g>
    ${vents(w-89,3,8)}${screw(8,11,-35)}${screw(78,6,20)}${screw(w-10,10,56)}${screw(w-30,6,-28)}
    <g transform="translate(0 ${h-32})">
      <path d="M0 32V-7l14 4L25 9h80l9 7H${m-68}l10-11h116l10 11H${w-110}l10-11h79l10-9 11-4v40Z" fill="#0e1a21"/>
      <path d="M0 34V-3l12 3 11 12h81l9 7H${m-66}l10-10h112l10 10H${w-108}l10-11h79l10-9 9-2v37Z" fill="#55696c" stroke="#111d23" stroke-width="1.2"/>
      <path d="M1 0l10 2 11 12h81l10 7H${m-66}l10-10h112l10 10H${w-108}l10-11h79l10-9 9-2" stroke="#c2c4ac" stroke-width="1.7" fill="none"/>
      <path d="M0 28h${w}v4H0Z" fill="#293d48"/>
      <path d="M${m-61} 33v-9l9-11h104l9 11v9" fill="#101f24" stroke="#17282b" stroke-width="2"/>
      <path fill="#24333a" d="M22 18h41l-4 10H19z" stroke="#a9ae96"/>
      ${vents(26,20,7)}
      <path d="M75 17h23l8 7H73z" fill="#d97347" stroke="#232625"/>
      <path d="M77 19h15l3 2H76" stroke="#ffae66" fill="none"/>
      <g transform="translate(${w-102} 10)">
        <path d="M0 20V6L5 1H81L84 5V19L81 21H2Z" fill="#101c22" stroke="#99a59a"/>
        <path d="M1 19V7L6 2H80L83 5V19Z" fill="#293d43" stroke="#111b21"/>
        <path d="M1 18V7L6 2H80M42 4V16" fill="none" stroke="#0b171e" stroke-width="1.5"/>
        <path d="M43 4V16M3 18H81" stroke="#637779" stroke-width=".9"/>
      </g>
      ${seam(w-110,17)}${screw(10,20,44)}${screw(w-10,20,-16)}
      <path d="M0 6l14 6 4 6m0 9 2 6m48-20v12l-4 7M${w-25} 10v13l5 8" fill="none" stroke="#0b1820" stroke-width="1.3"/>
    </g>
  </svg>`;
}
document.body.insertAdjacentHTML('beforeend',casing(780,360,'wide')+casing(360,780,'tall'));
