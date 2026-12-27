import { legion, modes } from './legion.js';
import { animals } from './fluent.js';

export const skins=[
  ['balance','拯救姬·均衡'],['quiet','拯救姬·安静'],['beast','拯救姬·野兽'],
  ['pilot','飞行员'],['fox','赤狐'],['panda','熊猫'],['rabbit','月兔']
];
const fur={
  fox:['#bb4624','#ff832d','#ffdea7'],
  panda:['#37355a','#635994','#f4f4f4'],
  rabbit:['#8f809e','#cdc4d6','#fff1f6']
};

// 键盘、鼠标和手臂共用同一套动作坐标。
const caps=[];
function cap(label,x,y,width=25) {
  caps.push({label,x,y,width});
}
function row(labels,x,y) {
  [...labels].forEach((c,i)=>cap(c,x+28*i,y));
}
row('1234567890',54,289);
row('QWERTYUIOP',70,310);
row('ASDFGHJKL',78,331);
row('ZXCVBNM',96,352);
cap('空格',160,373,154);
cap('↵',337,331,40);
cap('⌫',339,289,37);
cap('⇥',41,310);
cap('←',262,373);
cap('↓',290,373);
cap('↑',290,352);
cap('→',318,373);
export { caps };

const outlines='#222036';
function keyboard() {
  // 前两层为底座和键槽，按下时只有独立的键帽下沉。
  const keys = caps.map(({label,x,y,width},i)=>`
    <g class="pt-key" data-key="${i}" transform="translate(${x} ${y})">
      <rect x="${-width/2}" y="-8" width="${width}" height="19" rx="4" fill="#52657a"/>
      <g class="pt-top">
        <rect x="${-width/2}" y="-9" width="${width}" height="16" rx="3" fill="${i<36?'#d2e4df':'#8cd3cf'}"/>
        <path d="M${3-width/2} -7h${width-6}" stroke="white" opacity=".75" stroke-width="1.6"/>
        <text y="4" fill="#22344d">${i===36?'⎵':label}</text>
      </g>
    </g>`).join('');
  return `
    <path d="M6 340L35 266H456L493 337V376L479 394H22L6 379Z" fill="#162436" stroke="${outlines}" stroke-width="5"/>
    <path d="M8 333L35 263H455L491 333V370L480 385H18L8 370Z" fill="#415569" stroke="#769497" stroke-width="2"/>
    <path d="M19 378V298L37 271H363L370 279V386H27Z" fill="#172335" stroke="#132032" stroke-width="5"/>
    <rect x="22" y="271" width="342" height="116" rx="8" stroke="#bacbcd" fill="#344359" stroke-width="3"/>
    <g text-anchor="middle" font-family="Oxanium,sans-serif" font-size="13.5" font-weight="750">
      ${keys}
    </g>
    <g fill="#849eaa" stroke="#23354c" stroke-width="2">
      <rect x="28" y="321" width="36" height="19" rx="4"/>
      <rect x="28" y="342" width="54" height="19" rx="4"/>
      <rect x="28" y="363" width="24" height="19" rx="4"/>
      <rect x="55" y="363" width="24" height="19" rx="4"/>
      <rect x="337" y="300" width="20" height="19" rx="4" fill="#ff9660"/>
      <rect x="305" y="342" width="52" height="19" rx="4"/>
      <rect x="333" y="363" width="24" height="19" rx="4"/>
    </g>
    <path d="M35 352H69M45 347l-6 5 6 5" fill="none" stroke="#d7edef" stroke-width="2.5"/>
    <path d="M369 284H455L484 338V368L473 380H369Z" fill="#22374b" stroke="#6c959d" stroke-width="2"/>
    <path d="M378 372H399M462 372H471L477 365M378 293H397" stroke="#88e4d6" stroke-width="2"/>
    <path d="M37 391H146M194 391H316" stroke="#688894" stroke-width="3"/>
    <path d="M329 391H351" stroke="#ff965c" stroke-width="3"/>
    <g class="pt-mouse">
      <ellipse rx="29" ry="26" cy="8" fill="#111a30" opacity=".85"/>
      <path d="M-25 7Q-25-30 0-31Q25-30 25 7Q25 31 0 31Q-25 31-25 7Z" fill="#89e8dc" stroke="${outlines}" stroke-width="4"/>
      <path d="M-24 3Q-23-31 0-30Q23-31 24 3Q21 25 0 25Q-21 25-24 3" fill="#dbe8e0" stroke="#394258" stroke-width="3"/>
      <path d="M-23-3Q0 2 23-3M0 0V-28" fill="none" stroke="#586779" stroke-width="2.5"/>
      <rect x="-4" y="-20" width="8" height="15" rx="4" fill="#ff9359" stroke="${outlines}" stroke-width="2"/>
      <path d="M-5 14H5" stroke="#47b1b3" stroke-width="4"/>
    </g>`;
}

function ear() {
  return `<g class="pt-ear">
    <path d="M92 119C78 88 77 48 83 20Q85 7 97 10Q137 20 176 57L158 103Z" fill="url(#pt-ice)" stroke-width="5"/>
    <path d="M100 94Q90 59 95 27Q128 39 153 65Z" stroke="#594667" fill="#ea8991" stroke-width="3.5"/>
    <path d="M103 39L114 69 124 59 133 70 100 96Z" stroke="none" fill="#ffb6aa"/>
    <path d="M97 109L91 71 104 77 106 60 130 91Z" fill="#fff8e6" stroke-width="2.5"/>
    <path d="M88 20Q103 17 124 36" fill="none" stroke="#fff" stroke-width="4"/>
  </g>`;
}

function eye(right=false) {
  return `<g>
    <path fill="#fff8ed" stroke="none" d="M145 150Q155 126 195 139Q211 149 203 179Q192 190 173 189Q142 188 145 150Z"/>
    <g transform="${right?'translate(354 0) scale(-1 1)':''}"><g class="pt-iris">
      <ellipse rx="24" ry="27.5" cx="177" cy="161" fill="url(#pt-sea)" stroke="#302849" stroke-width="3"/>
      <ellipse rx="10" ry="17" cx="177" cy="156" fill="#25244b" stroke="none"/>
      <path d="M159 169Q175 187 196 165Q179 201 159 169" fill="#92ffe5" stroke="none"/>
      <path d="M175 174L177 180 179 174M164 170l-2 3M190 172l3 2" fill="none" stroke="#fff4a5" stroke-width="2"/>
      <g fill="#fff" stroke="none">
        <ellipse cx="166" cy="145" rx="7.8" ry="8.4"/><circle cx="189" cy="159" r="3.8"/>
        <path d="M161 156l2 4 4 1-4 2-2 4-2-4-4-2 4-1Z"/>
      </g>
    </g></g>
    <path d="M205 152Q193 132 163 141Q144 146 147 173Q140 167 140 154Q130 153 127 143L140 146Q131 140 132 132L147 139Q186 115 205 152Z" fill="#29243e" stroke-width="2"/>
    <path d="M154 135Q174 126 191 133" stroke="#433049" fill="none" stroke-width="2.5"/>
    <path d="M153 182Q164 191 178 189M195 184l4-3" fill="none" stroke="#904f63" stroke-width="2"/>
  </g>`;
}

function phones() {
  return `<g>
    <path d="M100 122Q95 69 154 52" fill="none" stroke="#2a2942" stroke-width="22"/>
    <path d="M99 115Q98 71 151 52" fill="none" stroke="#667790" stroke-width="10"/>
    <path d="M103 100Q118 68 143 59" fill="none" stroke="#c2dedb" stroke-width="3"/>
    <rect x="70" y="117" width="53" height="79" rx="22" fill="#313650" stroke-width="5"/>
    <rect x="77" y="121" width="32" height="71" rx="15" fill="#ff9352" stroke-width="3"/>
    <rect x="63" y="136" width="34" height="43" rx="11" fill="#5a667b" stroke-width="4"/>
    <path d="M70 146H88M70 154H88M70 162H81" stroke="#212238" stroke-width="4"/>
    <path d="M82 129V140M82 174V185" stroke="#ffcf83" stroke-width="4"/>
    <circle cx="90" cy="155" r="5.4" fill="#89f5e2" stroke-width="2.4"/>
  </g>`;
}

function mirror(make) {
  return make()+'<g transform="translate(462 0) scale(-1 1)">'+make()+'</g>';
}

function head() {
  return `<g class="pt-breath"><g class="pt-head" stroke="${outlines}" stroke-linejoin="round" stroke-linecap="round" stroke-width="4">
    ${mirror(ear)}
    <path d="M92 165C77 73 140 27 228 28C330 25 386 86 368 178Q369 209 399 223L371 229 381 244Q332 277 275 243H184Q134 274 80 248L91 235 62 222Q96 201 92 165Z" fill="url(#pt-deep)" stroke-width="5"/>
    <path d="M119 182Q106 224 83 223L101 229 99 238Q115 230 125 217L122 234Q151 211 148 185ZM331 183Q341 229 370 231Q346 232 336 222L340 237Q319 221 313 193" fill="#9edbd8" stroke="none"/>
    ${mirror(phones)}
    <path d="M111 151C110 86 163 61 232 61C305 61 349 98 351 152C351 210 310 230 242 236Q231 239 220 236C145 230 110 204 111 151Z" fill="url(#pt-skin)" stroke-width="4.8"/>
    <path d="M123 129L143 89Q227 43 324 98L340 163 315 118 302 133 281 120 292 134Q259 133 238 114L245 143Q197 138 190 114L146 129 134 158Z" fill="#f5b7a6" stroke="none"/>
    <path d="M154 120Q173 111 190 117M271 118Q289 110 307 119" fill="none" stroke="#795668" stroke-width="3"/>
    ${mirror(()=>`
      <ellipse cx="153" cy="195" rx="27" ry="14" fill="url(#pt-rose)" stroke="none"/>
      <path d="M138 195l4-5M147 199l5-7M158 199l4-5" stroke="#e98f89" stroke-width="2.6"/>
    `)}
    <g class="pt-blink">${eye()}<g transform="translate(462 0) scale(-1 1)">${eye(true)}</g></g>
    <g fill="none" stroke-width="5" class="pt-doze">${mirror(()=>'<path d="M146 167Q174 182 200 167"/>')}</g>
    <path d="M228 185l4 1" stroke="#e69f8c" stroke-width="2.6"/>
    <path d="M214 201Q222 210 231 201Q241 210 249 201" stroke="#643449" stroke-width="3.4" fill="none"/>
    <path d="M226 210q5 4 10 0" stroke="#e9a099" stroke-width="2.4" fill="none"/>
    <path d="M104 170Q89 95 128 62C160 24 209 24 235 28Q239 8 266 6Q244 14 250 30C345 33 377 98 352 175L329 124Q308 113 287 81L295 119Q271 108 253 88L269 125Q234 119 214 91L224 132Q188 127 174 95Q162 115 136 120L126 162Z" fill="url(#pt-ice)" stroke-width="4.5"/>
    <path d="M115 127Q127 113 148 108L136 112Q162 95 176 74Q180 114 214 125Q194 121 174 99Q164 117 139 121L128 157ZM234 69Q240 105 260 121Q237 112 216 87L219 105Q202 86 205 66L217 84Q229 98 239 99ZM282 65Q286 101 332 120L324 115Q337 131 352 166L345 117Q305 101 282 65Z" fill="#9cc7d8" stroke="none"/>
    <path d="M176 74Q171 98 155 109M202 79Q203 110 224 132M236 52Q231 94 269 125M274 67Q277 95 295 119M300 68Q315 92 339 96" stroke="#687590" stroke-width="2.3" fill="none"/>
    <path d="M124 85Q141 51 195 40L178 49 206 43 196 51Q155 56 124 85ZM249 39Q279 38 304 56L290 51 301 63 272 52 275 58Z" stroke="none" fill="#fff"/>
    <path d="M140 62L126 76M215 45L208 50M287 48L306 58" stroke="#fff" stroke-width="5" fill="none"/>
    ${mirror(()=>`
      <path d="M137 95Q118 137 139 203L125 186Q129 217 148 228Q121 228 107 204L107 218Q81 187 106 106" fill="url(#pt-ice)"/>
      <path d="M124 124Q107 167 123 199L114 187 120 215Q101 199 105 167L110 172Q106 144 124 124Z" fill="#7fa9c6" stroke="none"/>
      <path d="M112 116L108 141" stroke="white" stroke-width="4"/>
    `)}
    <g transform="translate(322 99) rotate(15)">
      <path d="M-15-12L-26-18M-14 1L-28-4" stroke="#283449" stroke-width="9"/>
      <path d="M-15-12L-26-18M-14 1L-28-4" stroke="#ff9b57" stroke-width="4"/>
      <path d="M0-24L7-9 22-8 11 4 14 20 0 12-15 20-11 4-22-8-7-9Z" fill="#ffba5a" stroke-width="3.8"/>
      <path d="M0-14L3-5 12-4 1 0-8-4-4-5Z" fill="#fff4ad" stroke="none"/>
    </g>
    <path d="M79 174Q68 208 148 218" fill="none" stroke-width="6"/>
    <rect x="139" y="209" width="29" height="17" rx="8" fill="#4c5470" stroke-width="3.8"/>
    <path d="M147 217H154" stroke="#9af5da" stroke-width="3"/>
  </g></g>`;
}

function arm(side,id) {
  const mode=modes[id], animal=fur[id];
  const [shadow,sleeve,trim]=mode?['#29263f','#454362',mode.light]:animal||['#cb523c','#ff8950','#ffbf74'];
  return `<g class="pt-arm" stroke-linejoin="round" stroke-linecap="round" stroke="${outlines}">
    <g class="pt-sleeve" fill="none">
      <path stroke-width="49"/><path stroke="${shadow}" stroke-width="41"/>
      <path stroke="${sleeve}" stroke-width="32" transform="translate(0 -4)"/>
      <path stroke="${trim}" stroke-width="6" transform="translate(0 -15)"/>
    </g>
    <g class="pt-hand" stroke-width="4">
      <g transform="scale(${side} 1)">
        ${animal?`<path d="M-22-13C-15-33 25-26 26-2Q31 17 17 18Q8 25 0 19Q-11 23-17 18Q-33 12-22-13Z" fill="${trim}"/>
          <path d="M-9 18l-2-9M9 19l2-9" stroke="${shadow}" stroke-width="3"/>
          <path d="M-14-9Q-4-18 9-13" fill="none" stroke="#fff" opacity=".85"/>`:`
        <path d="M-25-12L-21-25Q-1-36 22-23L23-7Z" fill="#3c4562"/>
        <path d="M-17-22Q-9-25 13-21" stroke="${mode?.light||'#8df2db'}" fill="none" stroke-width="3"/>
        <path d="M-22-10Q-15-22 8-17Q26-16 32 0Q34 11 22 11Q20 21 9 17Q2 25-8 19Q-19 22-24 11Q-28 2-22-10Z" fill="#ffede1"/>
        <path d="M-22 7Q-16 18-7 13Q3 19 8 12Q17 16 20 6L22 10Q19 20 9 16Q1 23-8 17Q-17 21-22 7Z" fill="#f1b4a8" stroke="none"/>
        <path d="M-8 18l-1-7M9 16v-6M22 10l-3-6" stroke="#bc7774" stroke-width="2.6"/>
        <path d="M-15-6l4-3M-6-7l5-3" stroke="white" stroke-width="3"/>`}
        ${mode?`<path d="M-23-10L-12-19 10-17 24-10 21 1 4 5-5 2-21 5Z" fill="#34334d" stroke-width="3"/>
          <path d="M-12-9L-2-3 11-9" stroke="${trim}" stroke-width="3" fill="none"/>`:''}
      </g>
    </g>
  </g>`;
}

function callout(x) {
  return `<g transform="translate(${x} 151)">
    <g class="pt-callout" stroke-linejoin="round">
      <rect x="-30" y="-25" width="60" height="57" rx="12" stroke="#231e34" stroke-width="5" fill="#b25840"/>
      <rect x="-30" y="-30" width="60" height="55" rx="12" stroke="#30273b" stroke-width="4" fill="#ffce7c"/>
      <path d="M-24-15Q-24-24-15-24H14" stroke="#fff6c6" stroke-width="4" fill="none"/>
      <text text-anchor="middle" font-family="Oxanium,sans-serif" font-weight="750" y="10" fill="#252438"></text>
    </g>
  </g>`;
}

function gradients() {
  return `<defs>
      <linearGradient id="pt-ice" x2="0" y2="1">
        <stop stop-color="#fff8e6"/><stop offset=".48" stop-color="#d2f1ef"/>
        <stop offset=".8" stop-color="#9bdadf"/><stop offset="1" stop-color="#6d91b9"/>
      </linearGradient>
      <linearGradient id="pt-deep" x2="0" y2="1">
        <stop stop-color="#edffef"/><stop offset=".6" stop-color="#79c0d2"/><stop offset="1" stop-color="#4c577d"/>
      </linearGradient>
      <linearGradient id="pt-sea" x2="0" y2="1">
        <stop stop-color="#252146"/><stop offset=".48" stop-color="#195882"/>
        <stop offset=".84" stop-color="#2dd0cc"/><stop offset="1" stop-color="#e6eb93"/>
      </linearGradient>
      <linearGradient id="pt-skin" x2="0" y2="1">
        <stop stop-color="#fac3ab"/><stop offset=".6" stop-color="#fff0dc"/><stop offset="1" stop-color="#ffddc7"/>
      </linearGradient>
      <radialGradient id="pt-rose"><stop stop-color="#ff9993"/><stop offset="1" stop-color="#ffae9a" stop-opacity="0"/></radialGradient>
      <radialGradient id="pt-glow"><stop stop-color="#3e8a99" stop-opacity=".55"/><stop offset="1" stop-color="#3e8a99" stop-opacity="0"/></radialGradient>
    </defs>`;
}

function mascot(id) {
  const {face,eyes}=animals[id], [,coat,scarf]=fur[id];
  const panda=id==='panda', fox=id==='fox';
  const y=panda?16.5:18.5, right=fox?19:20;
  return `<g stroke="${outlines}" stroke-width="4" stroke-linejoin="round">
    <path d="M119 277Q132 206 231 204Q330 206 343 277Z" fill="${coat}"/>
    <path d="M154 216L197 262 228 246 271 264 304 216Z" fill="${scarf}"/>
    <circle cx="230" cy="253" r="9" fill="#ffba5b"/>
  </g>
  <g class="pt-breath"><g class="pt-head"><g transform="${panda?'translate(71 -33) scale(10 9.8)':fox?'translate(78 -7) scale(9.9 8.2)':'translate(78 -7) scale(9.6 8.2)'}">
    ${face}
    <g class="pt-blink" style="transform-origin:16px ${y}px">
      <g class="pt-iris">
        ${eyes}
        <g fill="white"><circle cx="11.7" cy="${y-.65}" r=".38"/><circle cx="${right-.3}" cy="${y-.65}" r=".38"/></g>
      </g>
    </g>
    <path class="pt-doze" d="M10.5 ${y}q1.5 1.2 3 0M${right-1.5} ${y}q1.5 1.2 3 0" fill="none" stroke="#241933" stroke-linecap="round" stroke-width=".65"/>
    <g fill="#ff8394" opacity=".56">
      <ellipse cx="9.5" cy="${y+2.25}" rx="1.48" ry=".66"/>
      <ellipse cx="${right+2.5}" cy="${y+2.25}" rx="1.48" ry=".66"/>
    </g>
  </g></g></g>`;
}

function character(id) {
  if (modes[id]) return legion(id);
  if (animals[id]) return mascot(id);
  return `<g stroke="${outlines}" stroke-width="5" stroke-linejoin="round">
    <path d="M115 285Q123 216 180 215H280Q342 217 352 286Z" fill="#f98645"/>
    <path d="M169 221L181 275H288L304 219Z" fill="#ecede1"/>
    <path d="M196 232L231 262 265 232Z" fill="#586a82"/>
    <path d="M224 244H238L243 255 231 267 219 255Z" fill="#92f1df" stroke-width="3"/>
  </g>${head()}`;
}

export function portrait(id) {
  // 同页的头像各自引用自己的渐变，切换主角时不串色。
  const art=(gradients()+character(id)).replace(/(id="|#)(pt-|lg-)/g,'$1icon-'+id+'-$2');
  return `<svg class="pt-icon" aria-hidden="true" viewBox="55 0 352 265">${art}</svg>`;
}

export function pilot(id='balance') {
  const name=skins.find(([key])=>key===id)[1];
  return `<svg class="pt-figure" viewBox="0 0 500 400" role="img" aria-label="${name}跟随键鼠动作">
    ${gradients()}
    <ellipse cx="244" cy="189" rx="242" ry="184" fill="url(#pt-glow)"/>
    <g fill="none" stroke="#96dcd5" stroke-width="2" opacity=".52">
      <ellipse transform="rotate(-20 243 175)" cx="243" cy="175" rx="230" ry="84"/>
      <ellipse transform="rotate(-20 243 175)" cx="243" cy="175" rx="244" ry="94" stroke-dasharray="4 15"/>
    </g>
    <circle cx="413" cy="76" r="10" fill="#79c9cb" stroke="#273955" stroke-width="3"/>
    <path d="M394 88Q416 82 435 63" stroke="#a0dcd5" fill="none" stroke-width="3"/>
    <path class="pt-flash" d="M43 68l4 12 11 4-11 4-4 13-4-13-11-4 11-4ZM426 186l4 14 13 5-13 4-4 13-4-13-13-4 13-5Z" fill="#ffe7a4"/>
    <path d="M43 171l2 7 7 2-7 2-2 7-2-7-7-2 7-2ZM458 97l3 7 7 3-7 2-3 7-2-7-7-2 7-3Z" fill="#adf5de"/>
    ${character(id)}
    ${keyboard()}
    ${arm(1,id)}${arm(-1,id)}
    ${callout(35)}${callout(434)}
  </svg>`;
}
