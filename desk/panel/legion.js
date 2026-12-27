// 按用户提供的 R7 三态原画，为小屏重新绘制半身、长发、发饰和表情。
export const modes={
  balance:{
    hair:['#fffefa','#f3efff','#c0bddd','#7975a4'],shine:'#ffffff',
    iris:['#362c52','#af734e','#ffe4a0'],light:'#ccdeff',edge:'#8587b9'
  },
  quiet:{
    hair:['#97c8ff','#5b8bda','#4152a7','#28285c'],shine:'#cceaff',
    iris:['#1b2657','#3466b5','#96faff'],light:'#73d4ff',edge:'#485bd3'
  },
  beast:{
    hair:['#ff9892','#f33548','#b4173c','#5b1232'],shine:'#ffd1b0',
    iris:['#48132a','#dc3721','#ffcb4c'],light:'#ff7747',edge:'#ce2741'
  }
};
const mirror=part=>part+'<g transform="translate(462 0) scale(-1 1)">'+part+'</g>';

function legionEye(mode,right) {
  const fierce=mode==='beast', calm=mode==='quiet';
  const brow=fierce?'M149 115Q163 113 198 128':calm?'M155 125Q177 117 194 116':'M151 124Q168 112 193 118';
  const lid=fierce?'M140 133Q174 128 207 150Q169 136 147 150L139 164Q139 151 130 145L140 145L129 130Z':
    'M142 139Q173 116 206 147Q170 130 149 150L142 168Q141 154 130 150L139 149Q132 144 129 134L143 141 137 130Z';
  return `<path d="${brow}" fill="none" stroke="#71495e" stroke-width="3.4"/>
    <g class="pt-blink">
      <path d="M141 148Q171 125 204 147L201 176Q180 193 149 179Z" stroke="none" fill="#fffcfa"/>
      <g transform="${right?'translate(354 0) scale(-1 1)':'translate(0 0)'}">
        <g class="pt-iris">
          <ellipse cx="177" cy="159" rx="21.6" ry="25.3" stroke="#27233f" stroke-width="3" fill="url(#lg-iris)"/>
          <ellipse cx="177" cy="156" rx="8" ry="15" fill="#1e162f" stroke="none"/>
          <path d="M158 164Q178 189 196 163Q177 199 158 164Z" stroke="none" fill="#fffdcc" opacity=".76"/>
          <path d="M173 168l4 5 4-5-4 12Z" fill="#fff7cd" stroke="none"/>
          <g fill="#fff" stroke="none">
            <ellipse cx="165" cy="146" rx="7" ry="6.5"/><circle cx="189" cy="162" r="3.6"/>
            <path d="M164 157l1.8 4.1 4 1.6-4 1.7-1.8 4.2-1.5-4.2-4.5-1.7 4.5-1.6Z"/>
          </g>
        </g>
      </g>
      <path d="${lid}" stroke="#231e35" stroke-width="2.5" fill="#292039"/>
      <path d="M149 178Q165 187 178 184M194 181l6-4" fill="none" stroke="#975462" stroke-width="2"/>
    </g>
    <path class="pt-doze" d="M143 161Q167 178 202 163M145 164l-8 2" stroke-width="4.5" fill="none"/>`;
}

function locks(m,mode) {
  const red=mode==='beast', blue=mode==='quiet';
  return `<g class="lg-locks">
    <path d="M113 98Q102 160 65 189Q34 217 9 209Q35 233 63 217Q40 246 12 248Q45 268 91 243L69 263Q112 277 178 246L201 152Z" fill="url(#lg-strand)"/>
    <path d="M82 165Q67 210 32 217Q71 217 101 168Q85 208 100 215Q61 253 31 251Q78 267 118 215L135 159Z" stroke="none" fill="${m.hair[1]}"/>
    <path d="M105 118Q87 186 52 201M93 199Q80 227 56 236M143 195Q115 245 94 251" fill="none" stroke="${m.shine}" stroke-width="3"/>
    <path d="M86 197Q63 209 56 195Q47 183 62 176Q47 191 68 192Z" fill="${m.hair[2]}" stroke-width="2"/>
    ${red?`<path d="M113 118Q79 167 43 148Q12 132 37 99Q-3 127 23 155Q66 203 103 155" fill="url(#lg-strand)" stroke-width="3"/>
    <path d="M102 135Q59 191 29 144" fill="none" stroke="#ffc292" stroke-width="2"/>`:''}
    ${blue?`<path d="M119 151L69 236 105 219 132 183Z" fill="#252848"/>
    <path d="M109 180L83 221 102 211" stroke="${m.light}" stroke-width="2.5" fill="none"/>`:''}
  </g>`;
}

export function legionCoat(m) {
  return `<g stroke="#201e37" stroke-width="4" stroke-linejoin="round">
    <path d="M110 274L123 236 178 207H283L342 237 352 272" fill="#383451"/>
    ${mirror(`<path d="M92 261L138 216 175 213 204 268H134L121 258Z" fill="#41415c"/>
      <path d="M116 243L144 223 160 228 134 245Z" fill="${m.edge}" stroke-width="2"/>
      <path d="M138 244L157 231 168 234" fill="none" stroke="${m.light}" stroke-width="3"/>`)}
    <path d="M162 227L207 256 231 249 254 256 301 227 289 268H170Z" fill="#1f213a"/>
    <path d="M181 222L231 251 282 222 270 220 231 234 190 220Z" fill="#777597"/>
    <path d="M217 245L231 235 245 245 231 261Z" fill="${m.light}" stroke-width="3"/>
    <path d="M223 242L231 248 239 242M231 248V256" stroke="#33314b" stroke-width="3" fill="none"/>
  </g>`;
}

function bangs(m,mode) {
  const quiet=mode==='quiet', red=mode==='beast';
  return `<path d="M104 156C83 85 129 32 212 27Q220 26 228 26C285 23 338 48 353 95Q362 116 355 158L326 130Q284 112 278 79Q275 104 303 127Q244 118 230 79Q225 105 249 135Q210 128 195 99Q179 123 139 132L126 148Z" fill="url(#lg-hair)"/>
    <path d="M107 111Q140 107 180 65Q163 100 150 108Q180 96 197 73Q192 113 237 129Q208 121 196 95L189 106Q163 127 136 128L110 154ZM208 66Q216 90 231 68Q240 104 291 122Q264 119 244 103Q233 89 233 86L231 103Q218 91 208 66ZM284 69Q316 108 346 100L355 151 324 126Q297 118 284 69Z" fill="${m.hair[2]}" opacity=".64" stroke="none"/>
    <path d="M133 117Q179 98 189 69M195 98Q207 83 208 64M216 98Q216 116 240 130M247 69Q255 95 284 114M278 79Q275 69 278 56M291 58Q313 95 344 99" fill="none" stroke="${m.hair[3]}" stroke-width="2.2"/>
    <path d="M129 74Q145 46 194 38L173 50 199 44 186 53 196 52 167 66 173 57ZM233 39Q286 33 320 71L301 61 307 70 282 55 284 61 261 50 267 48Z" fill="${m.shine}" stroke="none" opacity=".88"/>
    <path d="M156 72l15-7M248 46l10 4M298 71l14 9M215 47l-6 6" stroke="${m.shine}" stroke-width="4.8"/>
    ${quiet?`<path d="M258 48Q245 102 151 137L177 115Q139 132 119 126Q183 105 208 60" fill="url(#lg-hair)" stroke-width="3.5"/>
    <path d="M238 68Q199 110 173 115M219 74L200 90" stroke="${m.shine}" stroke-width="2.8" fill="none"/>`:''}
    ${mirror(`<path d="M139 103Q125 141 135 171L139 203 122 180Q116 212 161 241Q127 243 108 216L107 230Q87 209 93 169Q89 116 121 91" fill="url(#lg-strand)"/>
      <path d="M113 123Q100 151 110 186L114 164Q112 208 135 222Q99 208 102 156Z" fill="${m.hair[1]}" stroke="none"/>
      <path d="M114 117L109 139M119 140L119 149" stroke="${m.shine}" stroke-width="3.3"/>`)}
    <g class="lg-tuft">
      <path d="${red?'M227 39C178-12 259-10 277 21Q216-1 238 35':'M226 36C187 9 218-19 229 15Q213 9 239 37'}" fill="url(#lg-hair)" stroke-width="3.2"/>
    </g>
    <g transform="${quiet?'translate(150 63) rotate(-35)':'translate(328 101) rotate(27)'}">
      <path d="M-23-12L-5-23 18-17 24 5 10 24-12 22-26 5Z" fill="#252340" stroke-width="3"/>
      <path d="M-22-9L-7-19 13-14 18-4 5-10-12-6-14 13Z" fill="#535570" stroke="none"/>
      <path d="M-13-7L0 2 13-7M0 2V15" fill="none" stroke="${m.light}" stroke-width="5"/>
      <path d="M-33-4L-56 2-33 3M28 0L52-11 29 8" fill="${m.light}" stroke-width="2"/>
    </g>
    ${red?'<path d="M138 104L99 77 124 110 103 108 132 121Z" fill="#442133" stroke-width="3"/><path d="M112 92L132 109" stroke="#ffad5e" stroke-width="3"/>':''}`;
}

export function legion(mode) {
  const m=modes[mode];
  return `<defs>
    <linearGradient id="lg-hair" x2="0" y2="1">
      <stop stop-color="${m.hair[0]}"/><stop offset=".62" stop-color="${m.hair[1]}"/><stop offset="1" stop-color="${m.hair[2]}"/>
    </linearGradient>
    <linearGradient id="lg-strand" x2=".15" y2="1">
      <stop stop-color="${m.hair[1]}"/><stop offset=".63" stop-color="${m.hair[2]}"/><stop offset="1" stop-color="${m.hair[3]}"/>
    </linearGradient>
    <linearGradient id="lg-iris" x2="0" y2="1">
      <stop stop-color="${m.iris[0]}"/><stop offset=".6" stop-color="${m.iris[1]}"/><stop offset="1" stop-color="${m.iris[2]}"/>
    </linearGradient>
  </defs>
  <g class="lg-ring" fill="none" stroke="${m.light}">
    <circle cx="231" cy="158" r="149" stroke-width="17" opacity=".18" stroke-dasharray="201 34"/>
    <circle cx="231" cy="158" r="150" stroke-width="5" stroke-dasharray="60 12 32 8 89 35"/>
    <circle cx="231" cy="158" r="161" stroke-width="2" stroke-dasharray="16 6 4 6 51 13"/>
    <path d="M49 104L67 89M399 129L426 102M416 128L447 97" stroke-width="4"/>
  </g>
  <g class="pt-breath"><g class="pt-head" stroke="#252138" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">
    ${mirror(locks(m,mode))}
    <path d="M98 131Q99 19 231 27Q365 24 364 143L360 232Q287 283 231 245Q167 276 98 226Z" fill="url(#lg-strand)"/>
    ${legionCoat(m)}
    <path d="M118 144C118 74 177 58 232 58C304 58 343 94 343 154C345 203 299 225 238 234Q231 235 224 234C164 226 118 201 118 144Z" fill="url(#pt-skin)"/>
    <path d="M125 134L173 95 221 76 311 68 342 142 301 123 312 137Q249 131 239 104L254 145Q209 139 192 115L139 140 129 176Z" fill="#da8492" opacity=".35" stroke="none"/>
    ${mirror(`<ellipse cx="154" cy="191" rx="28" ry="14" fill="url(#pt-rose)" stroke="none"/>
      <path d="M141 193l4-6M150 195l4-6M159 195l4-6" stroke="#e8968d" stroke-width="2.4"/>`)}
    ${legionEye(mode,false)}<g transform="translate(462 0) scale(-1 1)">${legionEye(mode,true)}</g>
    <path d="M229 183l3 .8" stroke="#e4978b" stroke-width="2.3"/>
    <path d="${mode==='beast'?'M216 201Q234 211 250 196L242 205Q229 218 216 201Z':mode==='quiet'?'M222 203Q231 198 240 203':'M215 199Q231 211 247 199'}" fill="${mode==='beast'?'#df6970':'none'}" stroke="#673049" stroke-width="3"/>
    ${bangs(m,mode)}
  </g></g>`;
}
