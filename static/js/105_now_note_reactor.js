/* SECTION: Now-button note and reactor-specific wording  VERSION: 1.0 (16 Dec 2026)
   Page file - loaded after 104_deh.js (before 99_boot.js). It wraps existing functions (setNow, e2Draw, e2Equip, smText, smPlain) in the same way the
   other late files do; no earlier file is replaced.
   A. Every Now button on the e-BMR page leaves "Noted dd/mm/yyyy hh:mm" under its own input. For the step From / To / Date boxes and the final-tab times the press also
      saves the time to the batch record and the server stores the note in the batch BMR data (nowNotes) = permanent. The old Now press did not save at all (its change
      event does not bubble to the page-level save handler). Other Now boxes (a reading still being typed) keep the note in this browser tab only (sessionStorage).
   B. After a reactor is chosen, a reactor list of the chosen reactor's own group (R-301 H/I/J/K/L/M, R-501 H / I / J / K / L / M, "reactor 501 H/I/J/K/L",
      R-501 H-L ...) in the checklist, the basic instruction and the step text shows only that reactor (R-301I). Lists of other groups are not touched.
      Sentences written for one reactor only ("For R-501M ...") are shown only when that reactor is chosen; a general sentence that lists the group without
      the chosen reactor is hidden when such a sentence exists. Text with a {marker} is never removed, so the entry boxes keep their numbering.
      Before a reactor is chosen nothing changes. */

/* ---------- A. Now note ---------- */
/* Step From / To / Date boxes and the final-tab times (reaction / settling start and end) are record fields: pressing Now saves the time to the batch
   record and the server stores "Noted dd/mm/yyyy hh:mm" (server time) in the batch BMR data (nowNotes), so the note is permanent and visible on any PC.
   Other Now boxes (for example the time of a reading that is still being typed) are not part of the saved record yet; their note is kept in this browser tab only. */
const NOWNOTE_KEY='mpm_nownote';
function nnLoad(){try{return JSON.parse(sessionStorage.getItem(NOWNOTE_KEY)||'{}')||{}}catch(e){return{}}}
let NOWNOTE=nnLoad();
function nnSave(){try{sessionStorage.setItem(NOWNOTE_KEY,JSON.stringify(NOWNOTE))}catch(e){}}
const nnScope=()=>(typeof E2!=='undefined'&&E2.no)||'new';
const nnDbId=id=>/^(e2[ft]\d+|e2d_(reactionStart|reactionEnd|settleStart|settleEnd))$/.test(id);
function nnAnchor(inp){let a=inp;const w=inp.closest&&inp.closest('.dtw');if(w)a=w;const n=a.nextElementSibling;if(n&&n.tagName==='BUTTON'&&/^now$/i.test((n.textContent||'').trim()))a=n;return a}
function nnShow(id,txt){const host=document.getElementById('ebView'),inp=document.getElementById(id);if(!host||!inp||!host.contains(inp))return;const a=nnAnchor(inp);
 let e=a.nextElementSibling;if(!(e&&e.classList&&e.classList.contains('nownote')&&e.dataset.nn===id)){e=document.createElement('div');e.className='nownote sub';e.dataset.nn=id;e.style.cssText='display:block;font-size:11px;margin-top:2px;color:#1f6f43';a.after(e)}
 e.textContent=txt}
function nnApply(){const sc=nnScope()+'|';Object.keys(NOWNOTE).forEach(k=>{if(k.indexOf(sc)===0)nnShow(k.slice(sc.length),NOWNOTE[k])});
 try{if(E2.no&&E2.d&&E2.d.batch===E2.no){const n=(E2.d.extra||{}).nowNotes||{};Object.keys(n).forEach(id=>{if(n[id]&&n[id].text)nnShow(id,n[id].text)})}}catch(e){}}
/* e2Post / e2Patch return true when the server accepted the entry; the step-time handler does not pass that on, so it is remembered here */
let NNLAST=null;
const _e2Post105=e2Post,_e2Patch105=e2Patch;
e2Post=async function(){const r=await _e2Post105.apply(this,arguments);NNLAST=r;return r};
e2Patch=async function(){const r=await _e2Patch105.apply(this,arguments);NNLAST=r;return r};
async function nnSaveDb(id,v){
 NNLAST=null;const m=/^e2([ft])(\d+)$/.exec(id);
 try{if(m)await e2St(+m[2],m[1]==='f'?'from':'to',v);else await e2Patch({fields:{[id.slice(4)]:v||''}})}catch(e){NNLAST=false}
 if(NNLAST!==true)return;                       // the time was not saved (error, or the correction dialog was cancelled): no note
 await e2Post('entry',{op:'nowNote',id})}
let NNQ=Promise.resolve();
const _setNow105=setNow;
setNow=function(id){_setNow105.apply(this,arguments);const el=document.getElementById(id),host=document.getElementById('ebView');if(!el||!host||!host.contains(el))return;
 if(E2.no&&E2.d&&nnDbId(id)){const v=el.value;NNQ=NNQ.then(()=>nnSaveDb(id,v)).catch(()=>{});return}
 const k=nnScope()+'|'+id;NOWNOTE[k]='Noted '+fmt(nowLocal());nnSave();nnShow(id,NOWNOTE[k])};
const _e2Draw105=e2Draw;
e2Draw=function(){const r=_e2Draw105.apply(this,arguments);try{nnApply()}catch(e){}return r};

/* ---------- B. reactor-specific wording ---------- */
function rxnSel(r){const m=/^\s*R-?\s*(\d{3})\s*([A-Za-z])\s*$/i.exec(String(r==null?'':r));return m?{n:m[1],l:m[2].toUpperCase()}:null}
const RXN_LIST_SRC='\\b((?:reactors?\\s+)?)((?:R-?\\s*)?)(\\d{3})(\\s*)([A-Z](?:\\s*(?:\\/|,|\\u2013|-)\\s*(?:R-?\\s*\\3\\s*)?[A-Z])*)(?![A-Za-z0-9\\-])';
function rxnLetters(cap){const s=String(cap).replace(/R-?\s*\d{3}\s*/g,''),out=new Set(),re=/([A-Z])(?:\s*[–-]\s*([A-Z]))?/g;let m;
 while((m=re.exec(s))){const a=m[1].charCodeAt(0),b=m[2]?m[2].charCodeAt(0):a;for(let c=Math.min(a,b);c<=Math.max(a,b);c++)out.add(String.fromCharCode(c))}return out}
const RXN_FOR=/^\s*(?:For|If|In case of)\s+/i,RXN_LST=new RegExp('^'+RXN_LIST_SRC);
function rxnFor(s,sel){const m=RXN_FOR.exec(s);if(!m)return null;const x=RXN_LST.exec(s.slice(m[0].length));if(!x||x[3]!==sel.n||!(x[1]||x[2]))return null;return rxnLetters(x[5])}
function rxnNarrow(text,reactor){const sel=rxnSel(reactor);text=String(text==null?'':text);if(!sel||!text)return text;
 const tail=(/\s*$/.exec(text)||[''])[0],keep=[];
 text=text.replace(/\{[^{}]*\}/g,m=>'\u0001'+(keep.push(m)-1)+'\u0002');
 const ALT=new RegExp('^\\s*(?:For|If|In case of)\\s+R-?\\s*'+sel.n+'\\s*'+sel.l+'(?![A-Za-z0-9])','i');
 const parts=text.split(/(\.\s+)/),sent=[];for(let i=0;i<parts.length;i+=2)sent.push([parts[i],parts[i+1]||'']);
 const alt=sent.some(z=>ALT.test(z[0]));
 const kept=sent.filter(z=>{const s=z[0];if(s.indexOf('\u0001')>=0)return true;
  const fl=rxnFor(s,sel);if(fl&&!fl.has(sel.l))return false;      // "For R-501M ..." / "For R-501 H/I/J/K/L ..." written for other reactors only
  if(alt&&!ALT.test(s)){let gen=false;s.replace(new RegExp(RXN_LIST_SRC,'g'),(m,w,r,n,sp,cap)=>{if(n===sel.n&&(w||r)&&!rxnLetters(cap).has(sel.l))gen=true;return m});if(gen)return false}
  return true});
 text=kept.map(z=>z[0]+z[1]).join('').replace(/\s+$/,'');
 text=text.replace(new RegExp(RXN_LIST_SRC,'g'),(m,w,r,n,sp,cap)=>(!(w||r)||n!==sel.n)?m:(rxnLetters(cap).has(sel.l)?w+'R-'+n+sel.l:m));
 return text.replace(/\u0001(\d+)\u0002/g,(m,i)=>keep[+i])+tail}
function rxnStep(s,b){if(!s||!b||!b.reactor)return s;const t=rxnNarrow(s.text,b.reactor);return t===s.text?s:Object.assign({},s,{text:t})}
const _smText105=smText,_smPlain105=smPlain;
smText=function(s,i,b,vals,ed){return _smText105(rxnStep(s,b),i,b,vals,ed)};
smPlain=function(s,b,vals){return _smPlain105(rxnStep(s,b),b,vals)};
const _e2Equip105=e2Equip;
e2Equip=function(nw,b,ed){const md=E2.md,cur=nw?(E2.nf&&E2.nf.reactor):(b&&b.reactor);if(!cur||!md)return _e2Equip105.apply(this,arguments);
 E2.md=Object.assign({},md,{checklist:(md.checklist||[]).map(c=>rxnNarrow(c,cur)),header:Object.assign({},md.header,{notes:rxnNarrow(md.header&&md.header.notes,cur)})});
 try{return _e2Equip105.apply(this,arguments)}finally{E2.md=md}};
