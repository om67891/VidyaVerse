// Six-game reference only. Use stable type names, the 10-item data, and existing score and navigation APIs.

"use strict";
const get=x=>document.getElementById(x),view=get('view'),frame=get('frame'),sky=get('sky'),central=get('central'),head=get('head'),actions=get('actions'),foot=get('foot'),sparks=get('sparks');
const compact=()=>matchMedia('(max-aspect-ratio: 6/5)').matches;function fit(){const W=compact()?760:1563,H=compact()?1120:734;const scale=Math.min(innerWidth/W,innerHeight/H,1.4);view.style.cssText=`width:${scale*W}px;height:${scale*H}px`;frame.style.transform=`scale(${scale})`}
addEventListener('resize',()=>{fit();if(screen==='play'&&q===2&&!drag)renderPlay()});fit()
const glyph={
  sound:"M3 9H6L11 5V19L6 15H3Z M15 8Q20 12 15 16 M18 5Q25 12 18 19",
  bulb:"M9 18H15 M10 21H14 M9 15C9 13 5 12 5 8.6A7 7 0 0 1 19 8.6C19 12 15 13 15 15",
  book:"M12 6Q7 3 2 5V19Q8 17 12 20Q16 17 22 19V5Q17 3 12 6V20",
  arrow:"M3 12H21M14 5L21 12 14 19", ok:"M4 12L9 17 20 6",done:"M7.5 12L11 15 17 9 M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12",
  again:"M3 4V10H9 M3 10A9 9 0 1 1 4 17",lock:"M7 10V7A5 5 0 0 1 17 7 M6 10H18Q20 10 20 12V19Q20 21 18 21H6Q4 21 4 19V12Q4 10 6 10 M12 14V17",
  up:"M5 16L12 9L19 16",down:"M5 8L12 15L19 8",pen:"M4 15L16 3Q18 1 20 3L21 4Q23 6 21 8L9 20L3 21Z M13 6L18 11M4 15L9 20",
  rays:"M4 6L12 1M5 12H18M4 18L12 23",menu:"M4 5H10V11H4Z M14 5H20V11H14Z M4 15H10V21H4Z M14 15H20V21H14Z"
}
const icon=(k,s=24,w=2.2)=>`<svg width="${s}" height="${s}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"><path d="${glyph[k]}"/></svg>`;
const grip=`<svg class="grip" width="14" height="23" viewBox="0 0 14 23" fill="currentColor" aria-hidden="true">${[4,11.5,19].map(y=>`<circle cx="3" cy="${y}" r="2.2"/><circle cx="11" cy="${y}" r="2.2"/>`).join('')}</svg>`;
const tw=`<svg viewBox="-10 -10 20 20" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M0-11Q1-1 9 0Q1 1 0 11Q-1 1-9 0Q-1-1 0-11Z"/></svg>`;
const star=`<span aria-hidden="true" class="star"></span>`;
const strokeStar=on=>`<svg width="32" height="32" viewBox="-24 -24 48 48" aria-hidden="true"><path fill="${on?'#66472599':'#14265188'}" stroke="${on?'#ffda78':'#9cb0d0'}" stroke-width="${on?2.9:2}" stroke-linejoin="round" d="M0-20L6.5-7L20-5L10 5L12 19L0 12L-12 19L-10 5L-20-5L-6.5-7Z"/></svg>`
const num=n=>n.toLocaleString("en-IN"), colors=["blue","teal","purple","rose"], places=["Thousands","Hundreds","Tens","Ones"],position=["0 0","100% 0","0 100%","100% 100%"];
const names=["Number hunt","Digit builder","Place value pairs","Bicycle shop","Peak challenge","Treasure lock"];
const bikes=[3599,4399,5225,6750],bikeNames=['Blue','Yellow','Red','Green'];
let q=0,round=0,screen='play',qs=[],s,drag=null,readout='',audio,hoverSound=null;
function setup(r){
round=r;
let odd=r%2===1, n=odd?6341:3726, digits=[...String(n)].map(Number),vals=digits.map((v,i)=>v*10**(3-i)),L=odd?1:0,R=1-L,hh=[1416,1424],peaks=['Saptshrungi','Harishchandragad'];
qs=[
 {prompt:`Circle all the ${odd?'odd':'even'} numbers.`,help:'Tap a number to circle it. Tap again to erase.',values:odd?[623,1580,7054,3479,942,1791,4287,5060]:[1248,735,3906,4821,563,2470,917,6512],odd, win:odd?'Odd numbers end in 1, 3, 5, 7 or 9.':'Even numbers end in 0, 2, 4, 6 or 8.',hint:'Look closely at the last digit of each number.'},
 {prompt:`Make the ${odd?'greatest':'smallest'} four-digit number.`,help:'Drag the digits into the boxes. Use each digit once.',cards:[6,4,0,5],answer:odd?'6540':'4056',win:odd?'6,540 is the greatest. The digits go from high to low.':'4,056 is the smallest. The first digit cannot be zero.',hint:odd?'Start with the largest digit. Then work downwards.':'Start with the smallest digit that is not zero.'},
 {prompt:`Match each digit in ${num(n)} to its value.`,help:'Join each digit to its value by dragging a line or tapping both ends.',digits,vals,order:odd?[1,3,0,2]:[2,0,3,1],win:`${num(n)} = ${vals.map(num).join(' + ')}`,hint:'Read from the left. Think thousands, hundreds, tens and ones.'},
 {prompt:`Sort the bikes from ${odd?'highest to lowest':'lowest to highest'} price.`,help:'Drag a bike into place, or tap two bikes to swap them.',start:odd?[1,3,0,2]:[2,0,3,1],desc:odd,win:odd?'₹6,750 > ₹5,225 > ₹4,399 > ₹3,599':'₹3,599 < ₹4,399 < ₹5,225 < ₹6,750',hint:`Put the ${odd?'highest':'lowest'} price first. Compare the thousands digits.`},
 {prompt:'Draw <, > or = between the heights.',help:'Draw in the dotted box with your finger or mouse. You can also type the sign.',L,R,peaks,hh,answer:odd?'>':'<',hint:'Compare the tens digits. The wide side faces the larger number.',win:'1,424 m is greater than 1,416 m. Harishchandragad is higher.'},
 {prompt:'Unlock the chest with '+(odd?'6,000 + 80 + 4.':'8,000 + 600 + 2.'),help:'Tap the arrows or swipe a wheel to change its digit.',answer:odd?'6084':'8602',initial:odd?[5,1,7,1]:[7,5,1,3],hint:odd?'There are no hundreds. Set the hundreds wheel to zero.':'There are no tens. Set the tens wheel to zero.',win:odd?'6,000 + 80 + 4 = 6,084. Zero holds the hundreds place.':'8,000 + 600 + 2 = 8,602. Zero holds the tens place.'}
];qs.forEach((x,i)=>{x.id=i;reset(x)});openGame(0)
}
function reset(x){
Object.assign(x,{marked:[],slots:[null,null,null,null],pairs:[null,null,null,null],picked:null,orderB:x.start?.slice(),paths:[],symbol:'',code:x.initial?.slice(),warn:'',solved:false,tries:0})
}
const score=()=>qs.filter(x=>x.solved).length;
function live(t){get('sr').textContent=t}
function openGame(i){
stopAudio();q=i;s=qs[q];screen='play';sky.className='';sparks.replaceChildren();repaintHead();
central.innerHTML=`<div class="sub">${icon('rays',24,3)}${names[q]}${icon('rays',24,3)}</div><h1 id="question" tabindex="-1"></h1><div class="play" id="play"></div>`;
get("question").textContent=s.prompt;renderPlay();setActions();footer();central.classList.remove("arrive");void central.offsetWidth;central.classList.add("arrive");live(names[q]+". "+s.prompt);
}
function repaintHead(){let n=score();head.innerHTML=`<span class="pill">Q ${q+1} / ${qs.length}</span><nav class="stars" aria-label="Choose activity">${qs.map((x,i)=>`<button data-action="jump" data-i="${i}" aria-label="${i+1}. ${names[i]}${x.solved?', completed':''}" class="${x.solved?'earned':''} ${q===i?'now':''}" ${i===q?'aria-current="step"':''} title="${names[i]}">${x.solved?star:strokeStar(i===q)}</button>`).join('')}</nav><span class="pill score">${star} ${n} star${n===1?'':'s'}</span>`}
function setActions(){actions.innerHTML=s.solved?`<div class="notice pop">${icon('done',30)} Brilliant! You earned a star. ${star}</div><button class="go" data-action="next">${score()===6?'See results':'Next question'} ${icon("arrow",25)}</button>`:
`<button data-action="reset" class="reset" aria-label="Start this question again" title="Reset">${icon("again",26)}</button><button data-action="check" class="go">${icon(q===5?'lock':'ok',26,2.6)} ${q===5?'Unlock':'Check answer'}</button>`}
function footer(){let a=screen==='play',open=screen==='menu';foot.innerHTML=`<button data-action="${open?'resume':'menu'}" class="footbtn">${icon(open?'arrow':'book',23,1.8)}${open?'Resume':'All activities'}</button><span class="hint" id="hint"></span><button data-action="listen" class="footbtn">${icon('sound',22,1.8)} Listen</button>`;hint(a?(s.solved?s.win:s.warn||s.help):open?'Choose any game. You can return to another one at any time.':'Round complete! Try a new set of questions.',a&&s.warn?'try':s.solved&&!open?'ok':'')}
function hint(t,cls=''){let h=get('hint');if(!h)return;h.className='hint '+cls;h.innerHTML=icon(cls==='ok'?'done':'bulb',24,1.9);h.append(document.createTextNode(t));readout=t}
function warn(t){s.warn=t;hint(t,'try');live(t)}
function edit(){if(s.warn){s.warn='';hint(s.help)}}
const mark=`<svg class="circle" viewBox="0 0 186 96" aria-hidden="true"><path d="M147 15 C101 -1 20 13 16 51 C12 93 158 98 170 51 C177 23 122 5 78 11" stroke="#ffdd5e" stroke-width="5" fill="none" stroke-linecap="round"/></svg><i class="tw">${tw}</i><i class="tw small">${tw}</i>`;
function renderPlay(){
let p=get('play'),content='',disabled=s.solved?'disabled':'',was=document.activeElement?.dataset?.k;
if(q===0){
content=`<div class="numgrid">${s.values.map((v,i)=>{let yes=s.marked.includes(i);return `<button ${disabled} class="num ${yes?'circled':''}" data-i="${i}" data-action="circle" data-k="n${i}" aria-pressed="${yes}">${num(v)}${yes?mark:''}</button>`}).join('')}</div>`
}else if(q===1){
const card=(id,dest)=>`<button ${disabled} class="token raised ${colors[id]} ${dest===null?'':'slot'}" data-action="card" data-i="${id}" data-k="d${id}" ${dest===null?'':`data-slot="${dest}"`} aria-label="${s.cards[id]}${dest===null?'':', '+places[dest]}">${grip}${s.cards[id]}</button>`
content=`<div><div class="place-row">${s.slots.map((id,j)=>`<div class="tower"><span>${places[j]}</span>${id!==null?card(id,j):`<button ${disabled} class="slot open" data-slot="${j}" aria-label="Empty ${places[j]} box" tabindex="-1"></button>`}</div>`).join('')}</div>
<div class="rack">${s.cards.map((d,i)=>s.slots.includes(i)?`<span class="hole group">${icon('ok',32)}</span>`:card(i,null)).join('')}</div></div>`
}else if(q===2){
let x1=compact()?168:222,x2=x1+361;let wire='',str='';
for(let j=0;j<4;j++){
let dest=s.pairs[j],from=s.pairs.indexOf(j),y=compact()?38+117*j:28+67*j,h=compact()?38+117*dest:28+67*dest;
if(dest!=null)wire+=`<path d="M${x1} ${y} C${x1+150} ${y} ${x2-151} ${h} ${x2} ${h}" class="wire ${colors[j]}"/>`;
for(let side of [0,1]){
const on=side?from>=0:dest!=null,idx=side?from:j,id=side*4+j,src=side?s.vals[s.order[j]]:s.digits[j];
str+=`<button ${disabled} class="plug raised ${side?'right':''} ${side&&!on?'dim blue':colors[idx]} ${on?'on':''} ${s.picked===id?'picked':''}" data-action="link" data-i="${id}" data-k="p${id}" aria-label="${side?'Value':'Digit'} ${src}${on?', joined to '+(side?s.digits[from]:s.vals[s.order[dest]]):''}">${num(src)}<i></i></button>`
}}
content=`<div class="match"><svg class="wires" id="wires" width="${compact()?697:805}" height="${compact()?427:257}" aria-hidden="true">${wire}<path id="lead" class="wire" style="--trace:#ffde77"></path></svg>${str}</div>`
}else if(q===3){
content=`<div><div class="bikerow">${s.orderB.map((id,j)=>`<button ${disabled} class="bike raised ${['blue','purple','rose','teal'][id]} ${s.picked===j?'picked':''}" data-k="b${id}" data-action="bike" data-i="${j}" aria-label="${bikeNames[id]} bike, ${bikes[id]} rupees, position ${j+1}">${grip}<span class="bikeart"><span style="--pos:${position[id]}"></span></span><span class="cost"><em>₹</em>${num(bikes[id])}</span></button>`).join('')}</div>
<div class="track"><span>${s.desc?'Highest':'Lowest'} price</span><s></s><span>${s.desc?'Lowest':'Highest'} price</span></div></div>`
}else if(q===4){
const hill=i=>`<div class="hill"><div class="hillart" style="--pos:${position[i]}"></div><div class="hillname">${s.peaks[i]}</div><div class="height">${num(s.hh[i])} m</div></div>`;
content=`<div class="peaks">${hill(s.L)}<div class="chalk"><input ${disabled} aria-label="Type less than, greater than or equals" id="typing" autocomplete="off" maxlength="1"><svg id="pad" class="pad" width="192" height="170" viewBox="0 0 192 170"></svg><span class="placeholder" id="blank">${icon('pen',36)} Draw here</span></div>${hill(s.R)}</div>`
}else{
content=`<div class="combo"><div class="dials">${s.code.map((v,i)=>`<div class="dial raised ${colors[i]}" data-dial="${i}"><button ${disabled} data-action="wheel" data-i="${i}" data-step="1" data-k="up${i}" aria-label="Increase ${places[i]}">${icon('up',33,3.5)}</button><b data-i="${i}" data-action="swipe" aria-label="${places[i]} ${v}">${v}</b><button ${disabled} data-action="wheel" data-i="${i}" data-step="-1" data-k="down${i}" aria-label="Decrease ${places[i]}">${icon('down',33,3.5)}</button></div>`).join('')}</div><div class="chest ${s.solved?'won pop':''}" role="img" aria-label="${s.solved?'Opened':'Closed'} treasure chest"></div></div>`
}
p.innerHTML=content;if(q===4)ink();if(was&&document.activeElement===document.body)p.querySelector(`[data-k="${was}"]`)?.focus({preventScroll:true})
}


function stopAudio(){window.speechSynthesis?.cancel()}
function say(t){
  if(!window.speechSynthesis||!window.SpeechSynthesisUtterance){live(t);hint('Read the question above. Voice playback is unavailable here.','try');return}
  stopAudio();const u=new SpeechSynthesisUtterance(t);u.lang="en-IN";u.rate=.86;
  const now=s;u.onerror=e=>{if(now===s&&e.error!=='interrupted'&&e.error!=='canceled')hint('Voice playback is unavailable on this device.','try')};speechSynthesis.speak(u)
}
function listen(){
if(screen!=='play'){say((screen==='menu'?names.join('. '):'You earned all six stars.')+' '+readout);return}
const intro=[s.values?.join(', '),s.cards?.join(', '),'',s.orderB?.map(i=>bikeNames[i]+' bike, '+bikes[i]+' rupees').join('. '),q===4?`${s.peaks[s.L]}, ${s.hh[s.L]} metres. ${s.peaks[s.R]}, ${s.hh[s.R]} metres.`:'',''][q]
say(s.prompt.replace('<, > or =','less than, greater than or equal to').replaceAll('+',' plus ')+' '+intro+'. '+readout)}

function home(){
screen='menu';sky.className='menu';stopAudio();head.innerHTML='';sparks.replaceChildren();central.innerHTML=`<div class="sub">${icon('rays')}Chapter 1${icon('rays')}</div><h1>Playing with Numbers</h1><div class="menulist">${names.map((n,i)=>`<button data-action="jump" data-i="${i}" class="raised ${colors[i%4]}"><span class="n">${i+1}</span>${n}${qs[i].solved?star:''}</button>`).join('')}</div>`;
actions.innerHTML=score()===6?`<button class="go" data-action="result">See results ${icon('arrow')}</button>`:`<button class="go" data-action="resume">Resume ${icon('arrow')}</button>`;footer()
}
function result(){
screen='ending';sky.className='ending';stopAudio();head.innerHTML='';central.innerHTML=`<div class="chest won pop"></div><h1>All six stars are yours!</h1><div class="finalstars">${star.repeat(6)}</div><div class="endtext">You solved all 6 number puzzles.</div>`;
actions.innerHTML=`<button class="go" data-action="retry">${icon('again')} Play a new round</button>`;footer();celebrate()
}
function celebrate(){
sparks.replaceChildren();if(matchMedia('(prefers-reduced-motion: reduce)').matches)return;
let seed=125+rndSeed();function rndSeed(){return q*39};const rand=()=>((seed=seed*16807%2147483647)/2147483647)
for(let j=0;j<56;j++){
let i=document.createElement("i");let c=['#ffe571','#72f6e4','#ffa574','#95a6ff','#ff9ec8','#f6f9ff'][j%6],y=-60-rand()*330,x=rand()*171-85;
let sx=compact()?(j%2===0?35:715):(j%2===0?168:1335)+rand()*48,sy=compact()?690+rand()*50:372+rand()*62;if(compact())x=x*.4;
i.style.cssText=`left:${sx}px;top:${sy}px;color:${c};--x:${x}px;--y:${y}px;animation-delay:${.28*rand()}s`;
if(j%4===0)i.innerHTML=tw;else i.style.cssText+=`;background:${c};border-radius:2px;width:${5+rand()*4}px;height:${8+rand()*5}px`;
i.onanimationend=()=>i.remove();sparks.append(i)
}}
function check(){
if(s.solved)return;stopAudio();let ok=false,why=s.hint;
switch(q){
case 0: ok=s.values.every((v,i)=>s.marked.includes(i)===(v%2===+s.odd));if(!s.marked.length)why='Circle the numbers first, then check your answer.';break;
case 1: ok=s.slots.map(i=>s.cards[i]).join('')===s.answer;if(s.slots.includes(null))why='Fill all four boxes before you check.';else if(!s.cards[s.slots[0]])why='A four-digit number cannot begin with zero.';break;
case 2: ok=s.pairs.every((d,j)=>s.order[d]===j);if(s.pairs.includes(null))why='Join all four pairs to finish.';break;
case 3: ok=s.orderB.every((v,i)=>i===0||(s.desc?v<s.orderB[i-1]:v>s.orderB[i-1]));break;
case 4: ok=s.symbol===s.answer;if(!s.symbol)why='Try one stroke for < or >, or two horizontal strokes for =.';break;
case 5: ok=s.code.join('')===s.answer;break;
}
if(!ok){s.tries++;warn(why);return}
s.solved=true;s.warn='';s.picked=null;repaintHead();renderPlay();setActions();footer();celebrate();live('Correct! You earned one star. '+s.win);actions.querySelector('button').focus({preventScroll:true})
}
function toggle(i){
edit();if(s.marked.includes(i))s.marked=s.marked.filter(j=>j!==i);else s.marked.push(i);
let b=document.querySelector('[data-k="n'+i+'"]');let on=s.marked.includes(i);b.classList.toggle('circled',on);b.innerHTML=num(s.values[i])+(on?mark:'');b.setAttribute('aria-pressed',String(on))
}
function moveCard(id,to){
edit();let from=s.slots.indexOf(id);if(to===undefined)to=from<0?s.slots.indexOf(null):-1;
if(from>=0)s.slots[from]=to>=0?s.slots[to]:null;if(to>=0)s.slots[to]=id;renderPlay()
}
function matchPair(a,b){
edit();let left=Math.min(a,b),right=Math.max(a,b)-4;if(left>=4||right<0)return;
const dup=s.pairs.indexOf(right);if(dup>=0)s.pairs[dup]=null;s.pairs[left]=right;s.picked=null;renderPlay()
}
function choose(t,i){
edit();let last=s.picked;
if(t==='bike'&&last!==null&&last!==i){[s.orderB[i],s.orderB[last]]=[s.orderB[last],s.orderB[i]];s.picked=null}
else if(t==='link'&&last!==null&&(i<4)!==(last<4)){matchPair(last,i);return}
else if(last===i){s.picked=null;if(t==='link'){let l=i<4?i:s.pairs.indexOf(i-4);if(l!==-1)s.pairs[l]=null}}
else s.picked=i;
renderPlay()
}
function wheel(i,step){edit();s.code[i]=(s.code[i]+step+1000)%10;let b=document.querySelector(`[data-dial="${i}"] b`);b.textContent=s.code[i];b.setAttribute('aria-label',places[i]+' '+s.code[i]);b.classList.remove('going');void b.offsetWidth;b.classList.add("going");live(places[i]+' '+s.code[i])}
function ink(){
const pad=get('pad');if(!pad)return;
pad.innerHTML=s.paths.map(pts=>`<polyline stroke="#ffdc66" stroke-width="10" fill="none" stroke-linejoin="round" stroke-linecap="round" style="filter:drop-shadow(0px 0px 6px #ffd05460)" points="${pts.map(p=>p.join(',')).join(' ')}"/>`).join('');
get('blank').style.display=s.paths.length?'none':'flex'
}
function sign(c){
if(!['<','>','='].includes(c))return;edit();s.symbol=c;
s.paths=c==='='?[[[43,63],[149,63]],[[43,107],[149,107]]]:[c==='<'?[[143,32],[49,85],[143,138]]:[[49,32],[143,85],[49,138]]];ink();live('Sign entered, '+c)
}
function range(pts,i){const vals=pts.map(v=>v[i]);return Math.max(...vals)-Math.min(...vals)}
function flat(pts){return range(pts,0)>24&&range(pts,1)<Math.max(16,range(pts,0)*.25)}
function recognise(){
s.symbol='';let ps=s.paths;
if(ps.length===2&&ps.every(flat)&&Math.abs(ps[0][0][1]-ps[1][0][1])>8){s.symbol='=';return}
const a=ps.flat().slice().sort((x,y)=>x[1]-y[1]),w=range(a,0),h=range(a,1);if(h<28||w<14)return;
const first=a[0],last=a.at(-1),mid=a.filter(t=>Math.abs(t[1]-(first[1]+h/2))<h*.28);if(!mid.length)return;
let x0=(first[0]+last[0])/2,mean=mid.reduce((z,p)=>z+p[0],0)/mid.length;
if(Math.abs(first[0]-last[0])<=.7*w&&Math.abs(mean-x0)>.25*w){s.symbol=mean<x0?'<':'>'}
}
function goTo(i){if(screen==='play'&&q===i)return;openGame(i)}
frame.addEventListener('click',e=>{
let b=e.target.closest('button[data-action]');if(!b||b.disabled||drag)return;let a=b.dataset.action,i=Number(b.dataset.i);
if(a==='jump')return goTo(i);
if(a==='menu')return home();if(a==='resume')return openGame(q);
if(a==='next'){if(score()===6)return result();let j=q;do{j=(j+1)%6}while(qs[j].solved);return openGame(j)}
if(a==='result')return result();if(a==='retry')return setup(round+1);if(a==='listen')return listen();
if(s.solved||screen!=='play')return;
if(a==='reset'){reset(s);openGame(q);return}
if(a==='check')return check();
if(a==='circle')toggle(i);
if(a==='card')moveCard(i);
if(a==='bike'||a==='link')choose(a,i);
if(a==='wheel')wheel(i,+b.dataset.step)
})
document.addEventListener("keydown",e=>{
if(e.key==='Escape'&&screen==='menu'){openGame(q);return}
if(s.solved||screen!=='play')return;
if(q===4&&['<','>','='].includes(e.key)){e.preventDefault();get('typing').blur();sign(e.key)}
if(q===5&&['ArrowDown','ArrowUp'].includes(e.key)){let d=e.target.closest('[data-dial]');if(d){e.preventDefault();wheel(+d.dataset.dial,e.key==='ArrowUp'?1:-1)}}
})
frame.addEventListener('input',e=>{if(e.target.id==='typing'){sign(e.target.value);e.target.value='';e.target.blur()}})


setup(0)

const scaleNow=()=>frame.getBoundingClientRect().width/frame.offsetWidth;
function coords(e,ref=frame){const r=ref.getBoundingClientRect(),f=scaleNow();return [(e.clientX-r.left)/f,(e.clientY-r.top)/f]}
function cleanDrag(){
if(!drag)return;drag.clone?.remove();drag.el.classList.remove('dragsrc');frame.querySelectorAll('.dragto').forEach(t=>t.classList.remove("dragto"));get('lead')?.setAttribute('d','');drag=null
}
let blockClick=false;
frame.addEventListener('click',e=>{if(blockClick&&e.detail!==0){blockClick=false;e.preventDefault();e.stopImmediatePropagation()}},true)
frame.addEventListener('pointerdown',e=>{
if(!e.isPrimary||e.button!==0)return;
blockClick=false;
if(screen!=='play'||s.solved)return;
const el=e.target.closest('[data-action="card"],[data-action="bike"],[data-action="link"],[data-action="swipe"],#pad,.num');
if(!el)return;
cleanDrag();
const type=el.id==='pad'?'ink':el.dataset.action;
let [x,y]=coords(e);drag={id:e.pointerId,el,x,y,i:+el.dataset.i,type,pt:[],moved:false};
el.setPointerCapture(e.pointerId);
if(type==='ink'){
edit();if(s.symbol||s.paths.length>=2)s.paths=[];
s.symbol='';drag.pt.push(coords(e,el));s.paths.push(drag.pt);ink();
}
})
function target(e,t){const dest=document.elementFromPoint(e.clientX,e.clientY);return dest?.closest(t==='link'?'.plug':t==='card'?'[data-slot]':'.bike')}
frame.addEventListener('pointermove',e=>{
const d=drag;if(!d||e.pointerId!==d.id)return;
let [x,y]=coords(e);const dx=x-d.x,dy=y-d.y;
if(d.type==='ink'){d.pt.push(coords(e,d.el));ink();return}
if(Math.hypot(dx,dy)<7&&!d.moved)return;
d.moved=true;
if(d.type==='swipe'||d.type==='circle')return;
frame.querySelector('.dragto')?.classList.remove('dragto');
if(d.type==='link'){
 const [X,Y]=coords(e,get("wires"));get('lead').setAttribute('d',`M${(d.i>=4?583:222)-(compact()?54:0)} ${compact()?38+(d.i%4)*117:28+(d.i%4)*67} L${X} ${Y}`)
}else{
 if(!d.clone){
 const ghost=d.clone=d.el.cloneNode(true);ghost.classList.remove("picked");ghost.classList.add("flying");ghost.setAttribute("aria-hidden","true");ghost.tabIndex=-1;
 d.el.classList.add("dragsrc");ghost.style.width=d.el.offsetWidth+'px';ghost.style.height=d.el.offsetHeight+'px';
 frame.append(ghost);
 }
 d.clone.style.left=(x-d.clone.offsetWidth/2)+'px';d.clone.style.top=(y-d.clone.offsetHeight/2)+'px'
}
let dest=target(e,d.type);if(dest&&dest!==d.el&&(d.type!=='link'||(d.i>=4)!==(+dest.dataset.i>=4)))dest.classList.add('dragto')
})
frame.addEventListener('pointerup',e=>{
let d=drag;if(!d||e.pointerId!==d.id)return;
cleanDrag();
if(d.type==='ink'){if(d.pt.length<=1)s.paths.pop();recognise();ink();if(s.symbol)live('Sign drawn. '+s.symbol);return}
if(!d.moved)return;
blockClick=true;let dest=target(e,d.type),i=d.i;edit();
if(d.type==='circle'){toggle(i);return}
if(d.type==='swipe'){let dy=d.y-coords(e)[1];if(Math.abs(dy)>7)wheel(i,Math.sign(dy)*Math.min(9,Math.max(1,Math.round(Math.abs(dy)/40))));return}
if(d.type==='card'){
 if(dest)moveCard(i,+dest.dataset.slot);
 else if(document.elementFromPoint(e.clientX,e.clientY)?.closest('.rack'))moveCard(i,-1);
 return
}
if(!dest)return;
let j=+dest.dataset.i;
if(d.type==='link')matchPair(i,j);
if(d.type==='bike'&&i!==j){
 let old=[...frame.querySelectorAll('.bike')].map(b=>[b.dataset.k,b.getBoundingClientRect().x]);
 let id=s.orderB.splice(i,1)[0];s.orderB.splice(j,0,id);s.picked=null;renderPlay();
 if(!matchMedia('(prefers-reduced-motion: reduce)').matches)for(let [k,x] of old){let b=frame.querySelector('[data-k="'+k+'"]'),dx=(x-b.getBoundingClientRect().x)/scaleNow();if(dx)b.animate([{translate:dx+'px 0'},{translate:'0 0'}],{duration:230,easing:'ease-out'})}
}})
frame.addEventListener('pointercancel',cleanDrag);addEventListener('blur',cleanDrag)

