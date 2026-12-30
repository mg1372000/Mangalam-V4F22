/* SECTION: single eBMR page (the only batch entry form)  VERSION: 2.0
   Page file - replace only this file to update this part. Loaded in numeric order by index.html.
   Layout follows the approved e-BMR prototype: header strip, 5 tabs + full sheet, sign badges, auto-save (no Save button). */
const E2={no:null,tab:1,d:null,md:null,nf:null,saved:'',masters:null,view:false};
let E2_BATCH_NO_EDIT=false;
const E2_EST={'Fresh Acetic Acid':'freshAA','Recovered Acetic Acid':'recAA','Pure Camphene':'camphene','Top-up Camphene':'topup','Catalyst':'catQty'};
const e2b=()=>DB.batches.find(x=>x.no===E2.no);
const e2n=v=>v===''||v==null||isNaN(+v)?'':+v;
const e2key=(row,proc)=>{if(!row.link)return null;if(proc===EST)return E2_EST[row.link]||null;const f=((pdef(proc)||{}).inputs||[]).find(i=>i.label===row.link);return f?f.k:null};
const e2val=(b,k,proc)=>proc===EST?b[k]:(b.inputs||{})[k];
const e2out=(v,lo,hi)=>v!==''&&v!=null&&((lo!=null&&+v<lo)||(hi!=null&&+v>hi));
const e2closed=b=>!!b&&(!!b.releaseDecision||b.status==='Cancelled'||!!b.release);
async function e2Masters(){if(!E2.masters){E2.masters=(await api('GET','/api/bmr/masters')).masters}return E2.masters}
function e2Show(on){E2.view=on;$('ebList').classList.toggle('hidden',on);$('ebView').classList.toggle('hidden',!on);window.scrollTo({top:0})}
function e2Back(){E2.no=null;E2.nf=null;E2.drawn=null;e2Show(false);e2List()}
/* ------------------------------------------------ list of batches */
function e2List(){if(!$('ebList')||!ME)return;const rows=PB().slice().sort((a,b)=>(isActive(b)?1:0)-(isActive(a)?1:0)||(a.no<b.no?1:-1));
 const canNew=isR(['operator','supervisor','admin']);
 $('ebList').innerHTML=`<div class="panel"><div class="ph"><h3>Batches – ${esc(PROC)}</h3>${canNew?'<button class="btn" onclick="e2New()">＋ New Batch</button>':''}</div>
 <div class="sub">Open a batch to fill its e-BMR. Every entry is saved automatically; nothing is saved until you press <b>Start Batch</b> on a new batch.</div>
 ${rows.length?`<div class="tw"><table><thead><tr><th class="l">Batch</th><th>Reactor</th><th>Status</th><th>Stage</th><th></th></tr></thead><tbody>${rows.map(b=>`<tr><td class="l">${esc(b.no)}</td><td>${esc(b.reactor)}</td><td><span class="pill ${statPill(b.status)}">${esc(b.status)}</span></td><td>${esc(stage(b))}</td><td><button class="btn small" onclick="e2Open('${esc(b.no)}')">Open e-BMR</button></td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">No batches yet for this process.</div>'}</div>`}
renderOpen=function(){e2List()};
/* ------------------------------------------------ open / new */
async function e2Open(no,tab){try{closeModal(true);const b0=DB.batches.find(x=>x.no===no);if(b0&&b0.process!==PROC){PROC=b0.process;renderProcTabs();fillSelects();renderDash()}showPage('batch');try{E2_BATCH_NO_EDIT=(await api('GET','/api/batch-number-edit-setting')).enabled===true}catch(x){E2_BATCH_NO_EDIT=false}await e2Masters();await loadDetail(no);E2.d=await api('GET','/api/bmr/batch/'+encodeURIComponent(no));E2.no=no;E2.nf=null;E2.md=E2.d.master.data;E2.drawn=null;E2.tab=tab||E2.tab||1;if(E2.tab==='new')E2.tab=1;e2Show(true);e2Draw()}catch(e){alert(e.message)}}
editBatch=function(no){e2Open(no)};openEbmr=function(no,step){e2Open(no,step)};
async function e2ChangeBatchNumber(){
 if(!E2.no||!E2_BATCH_NO_EDIT||!['operator','supervisor','manager'].includes(ME.role))return;
 const old=E2.no,o=await ask('Correct batch number',[
  {id:'newBatchNo',label:'New batch number',value:old,required:true},
  {id:'reason',label:'Reason for the correction (required)',required:true},SIGN
 ],'Correct');
 if(!o)return;
 try{
  const r=await api('POST','/api/batches/'+encodeURIComponent(old)+'/number',{newBatchNo:o.newBatchNo,reason:o.reason,secret:o.password});
  await loadState();await e2Open(r.newBatchNo,E2.tab);alert('Batch number corrected. Linked records and BMR signatures were retained.');
 }catch(e){alert(e.message)}
}
async function e2New(){try{E2.masters=null;await e2Masters();const m=E2.masters[PROC];if(!m)return alert('No BMR master for '+PROC+'.');showPage('batch');E2.md=m.data;E2.no=null;E2.d=null;E2.tab=1;
  E2.nf={reactor:'',operatorId:(ME.role==='operator'?ME.id:''),startAt:nowLocal(),chk:{},eq:{},inp:{},ar:{},sources:[],catalyst:'',pur:{}};e2Show(true);e2Draw()}catch(e){alert(e.message)}}
newDraft=function(){};
/* ------------------------------------------------ saving */
function e2Flash(t,bad){E2.saved=t;const el=$('e2Saved');if(el){el.textContent=t;el.style.color=bad?'#b42323':''}}
function e2Toast(msg,bad){let t=$('e2Toast');if(!t){t=document.createElement('div');t.id='e2Toast';t.setAttribute('role','status');document.body.appendChild(t)}
 t.style.cssText='position:fixed;right:18px;bottom:18px;z-index:98;max-width:min(420px,calc(100vw - 36px));padding:10px 16px;border-radius:10px;color:#fff;font-weight:600;font-size:14px;box-shadow:0 4px 14px rgba(0,0,0,.18);pointer-events:none;background:'+(bad?'#a3271c':'#1f6f43');
 t.textContent=msg;clearTimeout(t._h);t._h=setTimeout(()=>t.remove(),bad?7000:2500)}
/* Which box started the save. A box whose save failed keeps what was typed (marked red) until a save from it succeeds. */
const e2ElKey=el=>el.id||(el.getAttribute&&el.getAttribute('onchange'))||'';
let E2LAST=null;
document.addEventListener('change',e=>{const t=e.target,h=$('ebView');E2LAST=(t&&h&&h.contains(t)&&e2ElKey(t))||null;E2BASE=E2LAST?(t.dataset.base??(t.tagName==='SELECT'?null:e2Dflt(t))):null;
 /* the box being replaced by the redraw after your own save raises its change on the way out */
 const rb=E2.rebase;if(rb&&rb.key===E2LAST&&rb.from.includes(E2BASE))E2BASE=rb.to},true);
function e2Src_(){const k=E2LAST;E2LAST=null;return k}
/* The value a box showed when it was drawn (kept through redraws while someone is typing in it). The server refuses to
   overwrite anything else, so a value written meanwhile by another person is never replaced without being seen. */
let E2BASE=null;const E2MINE={};
const e2Dflt=el=>el.tagName==='SELECT'?([...el.options].find(o=>o.defaultSelected)||el.options[0]||{}).value||'':el.defaultValue;
function e2Base(no,path,body,dom,sent){const who=(typeof ME!=='undefined'&&ME&&ME.id)||'-';
 const one=(key,cur,val)=>{const k=who+'|'+no+'|'+key,mine=E2MINE[k]||(E2MINE[k]=[]),list=[dom??cur??''].concat(mine.map(m=>m.v)),me={v:val??'',lost:false};mine.push(me);sent.push({k,me,list});return list};
 const seen=E2.seen&&E2.seen.no===no?E2.seen:null,b=(seen?seen.b:DB.batches.find(x=>x.no===no))||{},x=(seen?seen.x:E2.d&&E2.d.extra)||{};
 if(path==='patch'){const base={};Object.entries(body.fields||{}).forEach(([k,v])=>base[k]=one('f.'+k,b[k]??(b.inputs||b.inp||{})[k],v));
  Object.entries(body.inp||{}).forEach(([k,v])=>base[k]=one('i.'+k,(b.inputs||b.inp||{})[k]??b[k],v));
  if(body.sources){dom=null;base.sources=one('sources',((seen?seen.src:b.sources)||[]).filter(s=>s.src&&s.kg>0),body.sources)}return base}
 const step=((x.steps||{})[body.index])||{};
 if(body.op==='stepVal')return one('v.'+body.index+'.'+body.key,(step.vals||{})[body.key],body.value);
 if(body.op==='stepTime')return one('t.'+body.index+'.'+body.key,step[body.key],body.value);
 if(body.op==='bomAr')return one('a.'+body.key,((x.bom||{})[body.key]||{}).ar,body.ar);
 if(body.op==='dehSet'){dom=null;return one('d.'+body.key,(((x.deh||{})[body.key])||{}).value,body.value)}
 if(body.op==='breakdowns'){dom=null;return one('bd',x.breakdowns||[],body.rows)}
 return null}
/* after a save: drop its value (and older lost ones); after a refusal: drop it; with no reply: keep it, it may be stored */
function e2Sent(sent,how){sent.forEach(({k,me})=>{const l=E2MINE[k]||[];if(how==='lost')me.lost=true;else E2MINE[k]=l.filter(m=>m!==me&&!(how==='ok'&&m.lost))})}
/* what the page is showing now: polling refreshes the data behind it without redrawing */
function e2Snap(){const b=e2b();if(!E2.no||!b){E2.seen=null;return}const c=v=>JSON.parse(JSON.stringify(v??null)),old=E2.seen&&E2.seen.no===E2.no?E2.seen:null;
 E2.seen={no:E2.no,b:c(b),x:c(E2.d&&E2.d.extra),src:b.sources&&b.sources.local&&old?old.src:c(b.sources||[])}}
/* ---- Entries that could not be saved. Kept per signed-in user and batch, in this browser, until a save is confirmed or the operator discards them.
   They are never sent again by themselves: only the Retry button sends them. MPIN / passwords are never stored. */
const E2MEM={};
const e2dK=no=>'mpm_e2d|'+((typeof ME!=='undefined'&&ME&&ME.id)||'-')+'|'+no;
function e2dGet(no){if(!no||typeof ME==='undefined'||!ME)return[];const k=e2dK(no);let l=null;try{l=JSON.parse(localStorage.getItem(k)||'null')}catch(e){}if(!l)l=E2MEM[k]||[];
 const cut=Date.now()-7*864e5;return l.filter(x=>x&&x.at>cut)}
function e2dPut(no,l){const k=e2dK(no);E2MEM[k]=l;try{if(l.length)localStorage.setItem(k,JSON.stringify(l));else localStorage.removeItem(k)}catch(e){}}
function e2dSave(no,d){d.at=Date.now();e2dPut(no,e2dGet(no).filter(x=>x.id!==d.id).concat([d]))}
function e2dDel(no,id){if(!id)return;const l=e2dGet(no);if(l.some(x=>x.id===id))e2dPut(no,l.filter(x=>x.id!==id))}
const e2Rid=()=>(Date.now().toString(36)+Math.random().toString(36).slice(2,10)+Math.random().toString(36).slice(2,6));
/* an "add" entry that failed keeps its request ID, so sending it again can never create a second record */
function e2RidFor(no,pre,body){const strip=o=>JSON.stringify(Object.assign({},o,{rid:0,retry:0})),a=strip(body),d=e2dGet(no).find(x=>String(x.id).indexOf(pre+'#')===0&&x.body&&strip(x.body)===a);return d?d.body.rid:e2Rid()}
const e2Did=(pre,body)=>pre+'#'+body.rid;
function e2Find(k){const h=$('ebView');if(!h)return null;return[...h.querySelectorAll('input,select,textarea')].find(el=>!el.classList.contains('dttxt')&&e2ElKey(el)===k)||null}
function e2Lab(el){if(!el)return'';const f=el.closest('.field');const l=f&&f.querySelector('label');if(l)return l.textContent.trim().replace(/\s+/g,' ').slice(0,50);
 const tr=el.closest('tr'),tb=tr&&tr.closest('table');if(tr&&tb){const i=[...tr.children].findIndex(c=>c.contains(el)),th=tb.querySelectorAll('thead th')[i];if(th&&th.textContent.trim())return th.textContent.trim().slice(0,50)}
 const st=el.closest('.e2step');if(st)return'Step '+((st.querySelector('.e2sn')||{}).textContent||'').trim();const pn=el.closest('.panel'),h=pn&&pn.querySelector('b,h3');return h?h.textContent.trim().slice(0,50):''}
function e2DraftBar(){const l=e2dGet(E2.no);if(!l.length)return'';
 return`<div class="notice bad" id="e2Drafts" role="alert"><b>Not saved</b> – ${l.length===1?'this entry is':l.length+' entries are'} waiting. Nothing is sent again by itself.${l.map(d=>{const e=encodeURIComponent(d.id).replace(/'/g,'%27');return`<div style="margin-top:6px;display:flex;gap:8px;align-items:center;flex-wrap:wrap"><span>${esc(d.label||'Entry')} <span class="sub">${esc(new Date(d.at).toLocaleString('en-GB',{timeZone:'Asia/Kolkata'}))}</span></span>${d.conflict?'':`<button type="button" class="btn small" onclick="e2dRetry(decodeURIComponent('${e}'))">Retry</button>`}<button type="button" class="btn small secondary" onclick="e2dDiscard(decodeURIComponent('${e}'))">Discard</button></div>`}).join('')}</div>`}
function e2dApply(host,find,keep){const typed=new Set(((keep&&keep.vals)||[]).map(x=>x[0]));e2dGet(E2.no).forEach(d=>Object.entries(d.fields||{}).forEach(([k,v])=>{const el=find(k);if(!el)return;if(typed.has(k))return;if(el.value!==v){el.value=v;if(el._dtSync)el._dtSync()}
  const m=el._dtx?el.parentNode.querySelector('.dttxt'):el;if(m){m.style.outline='2px solid #c0392b';m.title='Not saved yet'}}))}
async function e2dRetry(id){const no=E2.no,d=e2dGet(no).find(x=>x.id===id);if(!d)return;
 if(d.kind==='reading')return e2ReadingSend(no,d.body,d.fields);
 /* an entry stored without its starting value (saved by an earlier build) may fill an empty box, never replace a value */
 return e2Save(d.path,d.body.base||d.body.op==='logAdd'||d.body.op==='deviationAdd'?d.body:Object.assign({},d.body,{retry:1}),d.path==='patch'?e2PatchApply:()=>{},{id:d.id,fields:d.fields,label:d.label})}
function e2dDiscard(id){if(!confirm('Discard this unsaved entry? What was typed will be lost.'))return;const d=e2dGet(E2.no).find(x=>x.id===id);
 if(d){delete E2.failed[d.id];Object.keys(d.fields||{}).forEach(k=>delete E2.failed[k]);
  if(d.kind==='reading')E2.drop=/^rd(T2|P22|At2)$/;else if(d.body&&d.body.op==='logAdd')E2.drop=new RegExp('^lg\\d*_'+d.body.table+'_')}
 e2dDel(E2.no,id);e2Draw();e2Flash('Discarded')}
/* Saves run one after another, in the order they were made. An identical save that is still waiting or running is not sent twice. */
let E2Q=Promise.resolve();const E2PEND=new Map();
function e2Save(path,body,apply,meta){meta=meta||{};const no=E2.no,url='/api/bmr/batch/'+encodeURIComponent(no)+'/'+path,key=url+JSON.stringify(body),src=e2Src_(),did=meta.id||src||null;
 if(E2PEND.has(key))return E2PEND.get(key);
 const dom=src?E2BASE:null;E2BASE=null;
 const sent=[];
 if(!meta.id){const base=e2Base(no,path,body,dom,sent);if(base&&(path!=='patch'||Object.keys(base).length))body=Object.assign({},body,{base})}
 if(body&&('secret' in body)&&_signerPending){body=Object.assign({},body,{signerId:_signerPending});_signerPending=''}
 e2Flash('Saving…');
 const p=E2Q.then(async()=>{try{const r=await api('POST',url,body);apply(r,no);e2dDel(no,did);e2Sent(sent,'ok');
   if(E2.no===no){E2.d=r;if(src)delete E2.failed[src];if(body.op==='logAdd')E2.drop=new RegExp('^lg\\d*_'+body.table+'_');e2Flash('Saved '+nowLocal().slice(11));
     /* a box being typed in again was based on the value just saved over: it now rests on the saved one */
     const m=sent.length===1&&src?sent[0]:null;E2.rebase=m?{key:src,from:m.list.map(String),to:String(m.me.v)}:null;e2Draw();E2.rebase=null}
   e2Toast('Saved');return true}
  catch(e){e2Sent(sent,e.data?'refused':'lost');if(e.data&&e.data.conflict){const el=src?e2Find(src):null;
    if(did&&!('secret' in body)&&!('password' in body)){const typed=String((el?el.value:Object.values(body.fields||body.inp||{}).join(', ')||body.value||body.ar)||'');e2dSave(no,{id:did,kind:'save',conflict:true,path,body,fields:{},label:(meta.label||e2Lab(el)||'Entry')+(typed?' – you typed “'+typed.slice(0,200)+'”':'')+' – changed by another entry, not saved',tab:E2.tab})}
    try{await loadState();const d=await api('GET','/api/bmr/batch/'+encodeURIComponent(no));if(E2.no===no)E2.d=d}catch(x){}
    if(E2.no===no){const drop=[src,...Object.keys(meta.fields||{})].filter(Boolean);drop.forEach(k=>delete E2.failed[k]);E2.dropKeys=drop;e2Flash('Not saved',true);e2Draw()}e2Toast('Not saved: '+e.message,true);alert(e.message);return false}
   if(did&&!('secret' in body)&&!('password' in body)){const el=src?e2Find(src):null;e2dSave(no,{id:did,kind:'save',path,body,fields:meta.fields||(el?{[src]:el.value}:{}),label:meta.label||e2Lab(el)||'Entry',tab:E2.tab})}
   if(E2.no===no){e2Flash('Not saved',true);
    if(src&&!('secret' in body)){E2.failed[src]=1;e2Draw()}else e2Draw()}
   e2Toast('Not saved: '+e.message,true);alert(e.message);return false}
  finally{E2PEND.delete(key)}});
 E2PEND.set(key,p);E2Q=p.then(()=>{},()=>{});return p}
function e2Post(path,body,meta){return e2Save(path,body,()=>{},meta)}
const e2PatchApply=(r,no)=>{const i=DB.batches.findIndex(x=>x.no===no);if(i>=0&&r.batchRec)DB.batches[i]=Object.assign(DB.batches[i],r.batchRec)};
function e2Patch(body){return e2Save('patch',body,e2PatchApply)}
/* A redraw of the same tab keeps the cursor, anything typed in the add-reading / add-row boxes, and any box whose save failed. */
function e2Keep(host){const id=(E2.no||'')+'|'+E2.tab;if(E2.drawn!==id){E2.drawn=id;E2.failed={};E2.drop=null;return null}
 const drop=E2.drop,dropKeys=E2.dropKeys||[];E2.drop=E2.dropKeys=null;const vals=[];let focus=null;
 host.querySelectorAll('input,select,textarea').forEach(el=>{if(el.classList.contains('dttxt')||/checkbox|radio/.test(el.type))return;const k=e2ElKey(el);if(!k)return;
  if(dropKeys.includes(k)||(drop&&drop.test(el.id)))return;
  const draft=/^(lg\d*_|rdT2$|rdP22$|rdAt2$)/.test(el.id),dirty=el.tagName==='SELECT'?[...el.options].some(o=>o.selected!==o.defaultSelected):el.value!==el.defaultValue;
  if((draft&&dirty)||E2.failed[k]||(el===document.activeElement&&dirty)){let base=el.dataset.base??e2Dflt(el);const rb=E2.rebase;if(rb&&rb.key===k&&rb.from.includes(base))base=rb.to;vals.push([k,el.value,base])}});
 const a=document.activeElement;
 if(a&&host.contains(a)&&/INPUT|SELECT|TEXTAREA/.test(a.tagName)&&(a.classList.contains('dttxt')?a.parentNode.querySelector('input.dt, input[data-dtw]'):a)&&e2ElKey(a.classList.contains('dttxt')?a.parentNode.querySelector('input.dt, input[data-dtw]'):a)!==''&&!dropKeys.includes(e2ElKey(a.classList.contains('dttxt')?a.parentNode.querySelector('input.dt, input[data-dtw]'):a))){const r=a.classList.contains('dttxt')?a.parentNode.querySelector('input.dt, input[data-dtw]'):null;
  focus={k:e2ElKey(r||a),dt:!!r,v:a.value,typed:r?a.value!==dtToText(r.defaultValue,r.type==='datetime-local'):false,s:null,e:null};try{focus.s=a.selectionStart;focus.e=a.selectionEnd}catch(x){}}
 return{vals,focus,y:window.scrollY}}
function e2Restore(host,keep){if(typeof dtScan==='function')dtScan();
 const all=[...host.querySelectorAll('input,select,textarea')].filter(el=>!el.classList.contains('dttxt')),find=k=>all.find(el=>e2ElKey(el)===k);
 e2dApply(host,find,keep);if(!keep)return;
 keep.vals.forEach(([k,v,base])=>{const el=find(k);if(!el)return;if(base!==undefined&&base!==e2Dflt(el))el.dataset.base=base;el.value=v;if(el._dtSync)el._dtSync()});
 Object.keys(E2.failed).forEach(k=>{const el=find(k);if(!el)return;const m=el._dtx?el.parentNode.querySelector('.dttxt'):el;m.style.outline='2px solid #c0392b';m.title='Not saved yet'});
 const f=keep.focus;if(f&&f.k){let el=find(f.k);if(el&&f.dt){el=el.parentNode.querySelector('.dttxt');if(el&&f.typed)el.value=f.v}
  if(el){el.focus({preventScroll:true});try{if(f.s!=null)el.setSelectionRange(f.s,f.e)}catch(x){}
   /* the browser fires no change event for text put back by script, so it is raised on leaving the box */
   if(!f.dt&&el.value!==(el.tagName==='SELECT'?([...el.options].find(o=>o.defaultSelected)||el.options[0]||{}).value:el.defaultValue)){let done=false;
    el.addEventListener('change',()=>{done=true},{once:true});
    el.addEventListener('blur',()=>{setTimeout(()=>{if(!done&&el.isConnected)el.dispatchEvent(new Event('change',{bubbles:true}))})},{once:true})}}}
 window.scrollTo(0,keep.y)}
async function e2AskSign(title,roles,extra){const f=[...(extra||[]),Object.assign({},SIGN,{roles})];return await ask(title,f,'Sign')}
/* ------------------------------------------------ progress */
function e2Progress(){if(!E2.d||!e2b())return 0;const b=e2b(),md=E2.md,x=E2.d.extra;let t=0,n=0;const add=ok=>{t++;if(ok)n++};
 add(true);(E2.d.workflow?md.equipment.filter(g=>/reactor/i.test(g.name)).slice(0,1):md.equipment).forEach(g=>add(((x.equipment||{})[g.name]||[]).length>0));
 md.bom.forEach(r=>{const k=e2key(r,b.process);if(k)add(+e2val(b,k,b.process)>0);md.bomSigns.forEach(s=>add(!!((x.bom||{})[r.key]||{})[s.key]))});
 md.steps.forEach((s,i)=>s.ins||md.stepSigns.slice(0,s.signMode==='op'?1:9).forEach(sl=>add(!!(((x.steps||{})[i]||{})[sl.key]))));md.signatures.forEach(s=>add(!!(x.final||{})[s.key]));return Math.round(100*n/Math.max(1,t))}
/* ------------------------------------------------ small renderers */
function e2Who(s){return ebWho(s)}
function e2SignBtn(target,label,role,done,locked){if(done)return e2Who(done);if(locked)return '<span class="sub">pending</span>';
 return `<button class="btn sgn sm" onclick="e2Sign('${target}','${role}')">${esc(label)}</button>`}
async function e2Sign(target,role){const o=await e2AskSign('Electronic signature',[role]);if(!o)return;e2Post('sign',{target,secret:o.password})}
function e2Acts(b){const no=b.no,st=b.status,h=[];const q=(a,t,c)=>h.push(`<button class="btn ${c||''}" onclick="bAct('${esc(no)}','${a}')">${t}</button>`);
 if(isR(PROD)){if(st==='Running')q('complete','Complete batch');if(st==='Hold')q('resume','Resume batch','green')}
 if(isR(SUP)){if(st==='Running')q('hold','Hold batch','warn');if(st==='Completed'){q('verify','Verify batch','green');q('return','Return to operator','warn')}if(['Completed','Verified'].includes(st))q('release','Final Batch Release','green');if(ACTIVE.includes(st))q('cancel','Cancel batch','red')}
 return h.join('')||'<span class="sub">No action available for your role at this stage.</span>'}
function e2RoleName(r){return ({qa:'QA',manager:'Production Manager',qc:'QC',qc_supervisor:'QC Supervisor',supervisor:'Supervisor',operator:'Operator'})[r]||r}
const e2dt=(id,iso,dis,ty)=>`<input id="${id}" class="dt" type="${ty||'datetime-local'}" value="${iso||''}" ${dis?'disabled':''}>${dis?'':` <button type="button" class="btn small secondary" onclick="setNow('${id}')">Now</button>`}`;
/* ------------------------------------------------ main draw */
function e2Draw(){const host=$('ebView');if(!host)return;const nw=!E2.no,b=nw?null:e2b();if(!nw&&!b)return;e2Snap();const md=E2.md,hd=md.header;
 const closed=!nw&&e2closed(b),can=!nw&&isR(['operator','supervisor','qc','qc_supervisor','manager','admin','qa'])&&!closed,ed=nw?true:(can&&ME.role!=='qa');E2.ed=ed;E2.can=can;
 const prog=nw?0:e2Progress(),proc=nw?PROC:b.process,tabs=f1Tabs(nw,md,proc);if(!tabs.some(t=>t[0]===String(E2.tab)))E2.tab='1';
 const hdr=`<div class="ebhead"><div class="ebt"><span class="pill ebno">${esc(hd.bmrNo)}-${esc(hd.revision)}</span><div><div class="ebh1">${esc(hd.title||proc)}</div><div class="sub">${esc(proc)} · ${E2.d?'master v'+E2.d.master.version:'latest master'} · 21 CFR Part 11 e-signatures (MPIN)</div></div>
  <div class="ebtools">${nw?'':`<span class="sub">Started ${esc(fmt(b.startAt))}</span> `}<span id="e2Saved" class="sub">${esc(E2.saved)}</span> <select id="e2Sw" onchange="e2Switch(this.value)" title="Quick switch user (MPIN required)"><option value="">Switch user…</option>${signersHere().filter(u=>!ME||u.id!==ME.id).map(u=>`<option value="${esc(u.id)}">${esc(u.name)} (${esc(e2RoleName(u.role))})</option>`).join('')}</select>
  ${nw?'':`${E2_BATCH_NO_EDIT&&!['Released','Cancelled'].includes(b.status)&&['operator','supervisor','manager'].includes(ME.role)?`<button class="btn secondary sm" onclick="e2ChangeBatchNumber()">Change Batch No.</button>`:''}<button class="btn secondary sm" onclick="printBMR('${esc(b.no)}')">Print</button><button class="btn secondary sm" onclick="batchDetail('${esc(b.no)}')">Batch actions</button>`}<button class="btn secondary sm" onclick="e2Back()">← Batches</button></div></div>
  <div class="ebmeta"><div><label>Batch Number</label><b>${nw?'<span class="sub">given at Start Batch</span>':esc(b.no)}</b></div><div><label>Reactor</label><b>${esc(nw?(E2.nf.reactor||'—'):b.reactor)}</b></div><div><label>Date of Commencement</label><b>${nw?'—':esc(fmt(b.startAt))}</b></div><div><label>Date of Completion</label><b>${nw||!b.endAt?'—':esc(fmt(b.endAt))}</b></div><div><label>Status</label><b>${nw?'Not started':esc(b.status)}${closed?' · closed':''}</b></div><div><label>Batch Execution <b>${prog}%</b></label><div class="ebbar"><i style="width:${prog}%"></i></div></div></div>
  <div class="tabs ebtabs">${tabs.map((t,i)=>`<button class="${String(E2.tab)===t[0]?'active':''}" ${nw&&t[0]!=='1'?'disabled':''} onclick="E2.tab='${t[0]}';e2Draw();window.scrollTo(0,0)">${t[0]==='y'?'':(i+1)+'. '}${esc(t[1])}${e2TabCount(t[0],md,proc,nw)}</button>`).join('')}</div></div>`;
 const ccp=nw?'':e2Ccp(b);
 let body='';const T=String(E2.tab);
 if(T==='1')body+=e2Equip(nw,b,ed);
 else if(!nw&&T==='s')body+=f1Samples(b,ed,can);
 else if(!nw&&T==='y')body+=f1Yield(b,ed,can,closed);
 else if(!nw)body+=ccp+f1Phase(b,ed,can,+T-2);
 const keep=e2Keep(host);host.innerHTML=hdr+e2DraftBar()+body+(nw?e2StartBar():'');e2Wire();e2Restore(host,keep)}
function e2Wire(){}
/* ---------- tab 1 */
function e2Equip(nw,b,ed){const md=E2.md,x=nw?{equipment:E2.nf.eq}:E2.d.extra,rg=md.equipment.find(g=>/reactor/i.test(g.name));
 const cur=nw?E2.nf.reactor:b.reactor;
 const chk=md.checklist.map((c,i)=>`<label class="f1ck"><input type="checkbox" ${nw?(E2.nf.chk[i]===1?'checked':''):'checked disabled'} ${nw?'':'disabled'} onchange="E2.nf.chk[${i}]=this.checked?1:0;e2Draw()"> <span>${esc(c)}</span></label>`).join('');
 const rx=rg?rg.items.map(i=>`<button type="button" class="f1rx ${cur===i?'on':''}" ${nw?'':'disabled'} onclick="e2Eq('${esc(rg.name)}','${esc(i)}',${cur===i?'false':'true'},true)">${esc(i)}</button>`).join(''):'<span class="sub">This BMR has no reactor group; add one in BMR Master → Equipment.</span>';
 /* Tanks and other equipment are no longer selected here. What older batches recorded stays visible, read-only. */
 const old=nw?[]:Object.entries(x.equipment||{}).filter(([g,v])=>(!rg||g!==rg.name)&&(v||[]).length);
 const others=old.length?`<div class="panel" id="e2EqHist"><b>Equipment recorded earlier</b> <span class="sub">read-only, kept from the previous BMR workflow</span>${old.map(([g,v])=>`<div>${esc(g)}: ${v.map(esc).join(', ')}</div>`).join('')}</div>`:'';
 const todo=(nw||!ed||E2.d.workflow)?[]:md.equipment.filter(g=>g!==rg&&g.items.length&&!((x.equipment||{})[g.name]||[]).length),pick=E2.eqPick||(E2.eqPick={});
 const record=todo.map(g=>{const k=E2.no+'|'+g.name,sel=pick[k]||[];return`<div class="panel"><b>${esc(g.name)}</b> <span class="sub">older batch: tick what was used, then Record. It cannot be changed afterwards.</span><div class="e2items">${g.items.map(i=>`<label class="e2chk"><input type="checkbox" class="e2eqp" data-g="${esc(g.name)}" value="${esc(i)}" ${sel.includes(i)?'checked':''} onchange="e2EqPick(this)"> ${esc(i)}</label>`).join('')}</div><button type="button" class="btn small" data-rec="${esc(g.name)}" onclick="e2EqRecord(this.dataset.rec)">Record</button></div>`}).join('');
 const basic=(md.header.notes||'').trim();
 return`<div class="grid2"><div class="panel"><b>Pre-start checklist</b><div class="f1cks">${chk}</div></div><div class="panel"><b>Reactor selection</b><div class="sub">Choose once. Every step then uses this reactor.</div><div class="f1rxs">${rx}</div></div></div>
 ${basic?`<div class="panel"><b>Basic instruction</b><div class="f1basic">${esc(basic)}</div></div>`:''}${others}${record}${nw?'':`<div class="panel"><b>Started:</b> ${esc(fmt(b.startAt))}</div>`}`}
function e2EqPick(el){const k=E2.no+'|'+el.dataset.g,s=new Set(E2.eqPick[k]||[]);el.checked?s.add(el.value):s.delete(el.value);E2.eqPick[k]=[...s]}
function e2EqRecord(g){const sel=(E2.eqPick||{})[E2.no+'|'+g]||[];if(!sel.length)return alert('Tick at least one item for '+g+'.');
 if(!confirm('Record '+g+': '+sel.join(', ')+'? It cannot be changed afterwards.'))return;e2Post('entry',{op:'equipment',selected:{[g]:sel}})}
function e2Eq(g,item,on){if(E2.no)return;E2.nf.reactor=on?item:'';E2.nf.eq={[g]:on?[item]:[]};e2Draw()}
/* ---------- tab 2 */
function e2Bom(nw,b,ed){const md=E2.md,proc=nw?PROC:b.process,x=nw?{bom:{}}:E2.d.extra,pd=pdef(proc)||{};
 let size=0;const rows=md.bom.map((r,i)=>{const k=e2key(r,proc),cell=(x.bom||{})[r.key]||{};const v=nw?(k?E2.nf.inp[k]:''):(k?e2val(b,k,proc):'');const out=e2out(v,r.min,r.max);
  const isSz=nw&&k&&(proc===EST?['freshAA','recAA','camphene'].includes(k):((pd.inputs||[]).find(f=>f.k===k)||{}).size);if(isSz&&+v)size+=+v;
  const sigs=nw?'<span class="sub">after Start</span>':md.bomSigns.map(s=>`<div>${esc(s.label)}: ${e2SignBtn('bom:'+r.key+':'+s.key,'Sign ('+e2RoleName(s.role)+')',s.role,cell[s.key],!can_(b))}</div>`).join('');
  const ar=nw?E2.nf.ar[r.key]||'':cell.ar||'';
  return`<tr><td>${i+1}</td><td class="l">${esc(r.name)}</td><td>${esc(r.uom)}</td><td>${esc(r.tank||'—')}</td><td>${r.min==null?'—':r.min+' – '+r.max}</td>
   <td>${(()=>{const ls=md.steps.findIndex(z=>(z.fields||[]).some(f=>f.link===r.key));return ls>=0&&!nw?`<b class="${out?'red':''}">${v===''||v==null?'—':v}</b> <div class="sub">entered in step ${ls+1}</div>`:k?`<input class="e2n ${out?'redin':''}" type="number" step=".01" value="${v??''}" ${ed?'':'disabled'} onchange="e2Used('${k}',this.value,'${r.key}')">`:'<span class="sub">manual</span>'})()}${out?'<div class="red" style="font-size:11px">outside BMR range</div>':''}${(cell.usedHist||[]).map(h=>`<s>${esc(h.value)}</s>${CIRC_(h.corr)}`).join(' ')}</td>
   <td><input class="e2t" value="${esc(ar)}" ${ed?'':'disabled'} onchange="e2Ar('${r.key}',this.value)">${(cell.arHist||[]).map(h=>`<s>${esc(h.value)}</s>${CIRC_(h.corr)}`).join(' ')}</td><td class="l">${sigs}</td></tr>`}).join('');
 const est=proc===EST?e2EstExtra(nw,b,ed):'';
 const src=pd.sources?e2Sources(nw,b,ed):'';
 const sz=nw?`<div class="sub">Batch size (kg): <b>${size||0}</b> ${cfg().minBatch?'· BMR '+cfg().minBatch+'–'+(cfg().maxBatch||'no upper limit'):''}</div>`:`<div class="sub">Batch size (kg): <b>${b.batchSize}</b></div>`;
 return`<h3 class="e2h">2. Bill of Material (BOM)</h3><div class="panel"><div class="sub">Enter actual quantities. Weighed By / Checked By are signed after the batch is started.</div>${sz}
  <div class="tw"><table><thead><tr><th>Sr.</th><th class="l">Name of Material</th><th>UOM</th><th>Tank ID</th><th>Standard Qty.</th><th>Used Qty.</th><th>A.R. / Batch No.</th><th class="l">Signatures</th></tr></thead><tbody>${rows}</tbody></table></div></div>${src}${est}`}
const can_=b=>!!b&&!e2closed(b)&&isR(['operator','supervisor','qc','qc_supervisor','manager','admin','qa']);
function e2EstExtra(nw,b,ed){const f=[['freshPurity','Fresh AA purity (%)'],['recPurity','Recovered AA purity (%)'],['recTC','Recovered AA T+C (%)'],['camPurity','Pure camphene T+C purity (%)']];
 return`<div class="panel"><b>Purities used for the feed calculation</b><div class="formgrid">${f.map(([k,l])=>`<div class="field"><label>${l}</label><input type="number" step=".01" value="${nw?(E2.nf.pur[k]??''):(b[k]??'')}" ${ed?'':'disabled'} onchange="e2Pur('${k}',this.value)"></div>`).join('')}</div></div>`}
function e2Pur(k,v){if(!E2.no){E2.nf.pur[k]=v;return}e2Patch({fields:{[k]:e2n(v)}})}
function e2Sources(nw,b,ed){const S=nw?E2.nf.sources:(b.sources||[]);
 return`<div class="panel"><b>Material received from Saponification (R-501) – batch and kg taken</b>${S.map((s,i)=>`<div class="e2row"><select ${ed?'':'disabled'} onchange="e2Src(${i},'src',this.value)">${(()=>{SRC=S.map(x=>({src:x.src,kg:x.kg}));return poolOptions(s.src)})()}</select><input type="number" step=".01" value="${s.kg||''}" ${ed?'':'disabled'} onchange="e2Src(${i},'kg',this.value)" placeholder="kg"> ${ed?`<button class="btn small secondary" onclick="e2SrcDel(${i})">✕</button>`:''}</div>`).join('')}${ed?'<button class="btn small secondary" onclick="e2SrcAdd()">＋ Add R-501 batch</button>':''}</div>`}
/* edits start from the lines on screen, not from what polling may have fetched since */
const e2SrcLines=()=>{const b=e2b();return((b.sources&&b.sources.local)||!E2.seen?b.sources:E2.seen.src)||[]};
function e2SrcAdd(){if(!E2.no){E2.nf.sources.push({src:'',kg:0});e2Draw()}else{const S=(e2b().sources||[]).map(x=>({...x}));if(E2.seen&&!(e2b().sources||{}).local)E2.seen.src=S.map(x=>({...x}));S.push({src:'',kg:0});S.local=true;e2b().sources=S;e2Draw()}}
function e2Src(i,k,v){const S=E2.no?(e2b().sources=e2SrcLines().map(x=>({...x}))):E2.nf.sources;if(E2.no)S.local=true;S[i][k]=k==='kg'?(+v||0):v;if(E2.no&&S.every(s=>s.src&&s.kg>0))e2Patch({sources:S.map(s=>({src:s.src,kg:s.kg}))});else e2Draw()}
function e2SrcDel(i){const S=E2.no?e2SrcLines().map(x=>({...x})):E2.nf.sources;S.splice(i,1);if(E2.no){S.local=true;e2b().sources=S;if(S.length&&S.every(s=>s.src&&s.kg>0))e2Patch({sources:S.map(s=>({src:s.src,kg:s.kg}))});else e2Draw()}else e2Draw()}
async function e2Used(k,v,rowKey,sg){const val=e2n(v);if(!E2.no){E2.nf.inp[k]=val;e2Draw();return}const b=e2b(),est=b.process===EST,old=+(e2val(b,k,b.process)||0),cell=(E2.d.extra.bom||{})[rowKey]||{};
 const signed=E2.md.bomSigns.some(s=>cell[s.key])||(typeof f1BomLocked==='function'&&f1BomLocked(rowKey));let extra={};
 if(signed&&old>0&&val!==old){const o=sg&&sg.secret?{reason:sg.reason,password:sg.secret}:await ask('Correct a signed quantity',[{id:'reason',label:'Reason for the correction (the old value stays visible, struck through)',required:true},SIGN],'Correct');if(!o){e2Draw();return}extra={reason:o.reason,secret:o.password}}
 await e2Patch(Object.assign(est?{fields:{[k]:val===''?0:val}}:{inp:{[k]:val===''?0:val}},extra))}
async function e2Ar(rowKey,v){if(!E2.no){E2.nf.ar[rowKey]=v;return}const cell=(E2.d.extra.bom||{})[rowKey]||{};
 if(cell.ar&&cell.ar!==v){const o=await ask('Correct A.R. / batch number',[{id:'reason',label:'Reason for the correction (the old value stays visible, struck through)',required:true},SIGN],'Correct');if(!o){e2Draw();return}await e2Post('entry',{op:'bomAr',key:rowKey,ar:v,reason:o.reason,secret:o.password});return}
 await e2Post('entry',{op:'bomAr',key:rowKey,ar:v})}
/* ---------- start batch */
function e2StartBar(){const nf=E2.nf,md=E2.md,allYes=md.checklist.every((c,i)=>nf.chk[i]===1),ok=allYes&&nf.reactor;
 return`<div class="panel e2start"><div class="f1sb"><span class="sub">${ok?'Ready to start.':'Tick every checklist item and select a reactor to start.'}</span><button class="btn" id="e2StartBtn" ${ok?'':'disabled'} onclick="e2Start()">Start batch</button></div></div>`}
let E2STARTING=false;
async function e2Start(){if(E2STARTING)return;E2STARTING=true;const btn=$('e2StartBtn');if(btn)btn.disabled=true;
 try{await e2StartRun()}finally{E2STARTING=false;const b2=$('e2StartBtn');if(b2&&b2===btn)b2.disabled=false}}
async function e2StartRun(){const nf=E2.nf,md=E2.md;if(!md.checklist.every((c,i)=>nf.chk[i]===1))return alert('Complete all pre-start checklist items.');if(!nf.reactor)return alert('Select a reactor.');
 /* the batch is bound to the latest approved version: if a newer one was saved while this page was open, show it first */
 try{const m=(await api('GET','/api/bmr/masters')).masters,cur=E2.masters&&E2.masters[PROC];E2.masters=m;
  if(cur&&m[PROC]&&m[PROC].id!==cur.id){E2.md=m[PROC].data;nf.chk={};nf.reactor='';nf.eq={};e2Draw();return alert('A newer approved version of this BMR (version '+m[PROC].version+') was saved while this page was open. It is now shown. Check the checklist and select the reactor again.')}}
 catch(e){return alert(e.message)}
 nf.startAt=nowLocal();
 const p={reactor:nf.reactor,operatorId:nf.operatorId,startAt:nf.startAt,checklistDone:true,remarks:''};
 if(PROC===EST){Object.entries(nf.inp).forEach(([k,v])=>p[k]=+v||0);Object.entries(nf.pur).forEach(([k,v])=>p[k]=+v||0);p.catalyst=nf.catalyst||''}else p.inp=Object.fromEntries(Object.entries(nf.inp).map(([k,v])=>[k,+v||0]));
 if((pdef()||{}).sources)p.sources=nf.sources.filter(s=>s.src&&s.kg>0);
 if(!confirm('Start the batch on '+nf.reactor+'? The batch number will be generated now.'))return;
 let did=null;try{const r0=await api('POST','/api/drafts',{payload:p,process:PROC});did=r0.id;
  const r=await overlapRetry(rm=>api('POST','/api/drafts/'+did+'/start',rm?{overlapRemark:rm}:{}));did=null;await loadState();const no=r.batch.no;
  try{await api('POST','/api/bmr/batch/'+encodeURIComponent(no)+'/entry',{op:'equipment',selected:nf.eq});for(const [rk,ar] of Object.entries(nf.ar)){if(ar)await api('POST','/api/bmr/batch/'+encodeURIComponent(no)+'/entry',{op:'bomAr',key:rk,ar})}}catch(e){alert('Batch '+no+' has started, but the reactor entry of its e-BMR was not saved: '+e.message)}
  E2.saved='Batch started';await e2Open(no,2)}
 catch(e){if(did){try{await api('DELETE','/api/drafts/'+did)}catch(x){}}alert(e.message)}}
/* ---------- tab 3 */
function e2Ccp(b){const md=E2.md,t2=md.tables.find(t=>t.kind==='reference'&&/catalyst|matrix|top/i.test(t.name));const c=cfgOf(b.process);if(!c.specComp||c.specMode!=='max')return'';
 const ls=lastSample(b.no);if(!ls||!ls.comps||ls.meets!==false)return'';const sk=c.specComp,v=ls.comps[sk];
 let adv='';if(t2&&b.process==='Isomerisation'){const ab=(+ls.comps['Alpha Pinene']||0)+(+ls.comps['Beta Pinene']||0);const row=t2.rows.find(r=>{const n=(String(r[0]).match(/\d+(\.\d+)?/g)||[]).map(Number);if(!n.length)return false;const gt=/^\s*>/.test(String(r[0]));const lo=n[0],hi=gt?100:(n[1]??100);return ab>lo&&ab<=hi||(ab===lo&&!gt)});
  adv=row?` Per ${esc(t2.name)} (α+β = ${ab.toFixed(2)} %): add <b>${esc(row[1])} kg fresh</b> and <b>${esc(row[2])} kg spent</b> catalyst, then record it in the consumption log (tab 4).`:` Check ${esc(t2.name)} (α+β = ${ab.toFixed(2)} %).`}
 return`<div class="notice bad"><b>Critical control point:</b> ${esc(sk)} ${v}% is outside the limit (${esc(c.specMode==='max'?'NMT':'NLT')} ${c.specLimit} %).${adv}</div>`}
function e2Ops(b,ed,can){const md=E2.md,x=E2.d.extra,sx_=i=>(x.steps||{})[i]||{};const c=cfgOf(b.process);
 return`<h3 class="e2h">3. Manufacturing Operations</h3><div class="sub">Use <b>Now</b> for instant times and the sign buttons for e-signatures (MPIN).</div>`+md.steps.map((s,i)=>{const sx=sx_(i),vals=sx.vals||{},lk=!can||false;
  const flds=(s.fields||[]).filter(f=>!f.auto).map(f=>{const L=f.link?md.bom.find(z=>z.key===f.link):null,LK=L?e2key(L,b.process):null;const fmin=L&&f.min==null?L.min:f.min,fmax=L&&f.max==null?L.max:f.max;const v=LK?(e2val(b,LK,b.process)??''):(vals[f.key]??'');const onc=LK?`e2Used('${LK}',this.value,'${L.key}')`:`e2Sv(${i},'${f.key}',this.value)`;const out=f.type==='number'&&e2out(v,fmin,fmax);return`<div class="field"><label>${esc(f.label)} ${f.unit?'('+esc(f.unit)+')':''} ${fmin!=null?'<span class="sub">'+fmin+'–'+fmax+'</span>':''} ${LK?'<span class="sub">· also fills the BOM</span>':''}</label>${f.type==='select'?`<select ${ed?'':'disabled'} onchange="e2Sv(${i},'${f.key}',this.value)"><option value=""></option>${(f.options||[]).map(o=>`<option ${v===o?'selected':''}>${esc(o)}</option>`).join('')}</select>`:`<input class="${out?'redin':''}" type="${f.type==='number'?'number':'text'}" step=".01" value="${esc(v)}" ${ed?'':'disabled'} onchange="${onc}">`}${out?'<div class="red" style="font-size:11px">outside BMR range</div>':''}${(sx.hist||[]).filter(h=>h.key===f.key).map(h=>`<s>${esc(h.value)}</s>${CIRC_(h.corr)}`).join(' ')}</div>`}).join('');
  const smp=s.kind==='sample'?(()=>{const stepLabel='Step '+(i+1)+' — '+String(s.text||'').replace(/^\d+\.\s*/,'').slice(0,110);const ss=samplesFor(b.no).filter(z=>z.sampleType===stepLabel);return`<div class="e2smp">${ed?`<button class="btn small" onclick="e2Sample(${i})">Send Sample to QC</button>`:''}${ss.length?`<table><thead><tr><th>#</th><th>A.R.</th><th>Sent</th><th>Status</th><th>${esc(specKey())} %</th></tr></thead><tbody>${ss.map(z=>`<tr class="${z.meets===false?'oos':''}"><td>${z.id}</td><td>${esc(z.ar||'—')}</td><td>${esc(fmt(z.sentAt))}</td><td>${esc(z.status)}</td><td class="${z.meets===false?'red':''}">${z.comps&&z.comps[specKey()]!=null?z.comps[specKey()]:'—'}</td></tr>`).join('')}</tbody></table>`:'<div class="sub">No sample sent from this step yet. Results appear here when QC enters them.</div>'}</div>`})():'';
  const tx=String(s.text||'');const tankOpts=smParts(s).filter(p=>p.t==='choice').map(p=>p.a.split('|').map(z=>z.trim()).filter(Boolean)).find(os=>os.length&&os.every(z=>list('tanks').includes(z)));const isTransfer=/transfer|pass the reaction mass|filter.*tank/i.test(tx)&&/tank/i.test(tx);const transferPanel=isTransfer?(()=>{const tanks=tankOpts||list('tanks'),calc=b.initialLevel!=null&&b.finalLevel!=null?(Number(b.finalLevel)-Number(b.initialLevel))*Number(c.tankCal)*Number(c.density):null;return`<div class="panel e2transfer"><b>Receiver tank transfer &amp; quantity manufactured</b><div class="sub">Calibration ${c.tankCal} · density ${c.density}</div><div class="formgrid">${tanks.length?`<div class="field"><label>Receiving tank</label><select ${ed?'':'disabled'} onchange="e2Fld('tank',this.value)"><option value=""></option>${tanks.map(z=>`<option ${b.tank===z?'selected':''}>${esc(z)}</option>`).join('')}</select></div>`:''}<div class="field"><label>Initial level (%)</label><input type="number" step=".01" value="${b.initialLevel??''}" ${ed?'':'disabled'} onchange="e2Fld('initialLevel',this.value)"></div><div class="field"><label>Final level (%)</label><input type="number" step=".01" value="${b.finalLevel??''}" ${ed?'':'disabled'} onchange="e2Fld('finalLevel',this.value)"></div><div class="field"><label>Quantity manufactured (D) kg${calc!=null?' · calculated '+calc.toFixed(2):''}</label><input type="number" step=".01" value="${b.finalQty??(calc==null?'':calc.toFixed(2))}" ${ed?'':'disabled'} onchange="e2Fld('finalQty',this.value)"></div></div></div>`})():'';return`<div class="e2step"><div class="e2sn">${i+1}</div><div class="e2sb"><div class="smtext">${smText(s,i,b,vals,ed&&can)}</div>${s.note?`<div class="sub">${esc(s.note)}</div>`:''}${smp}${flds?`<div class="formgrid">${flds}</div>`:''}${transferPanel}
  ${(s.timing||'range')==='none'?'':`<div class="e2tm">${['at','date','time'].includes(s.timing)?`<span>${s.timing==='date'?'Date':s.timing==='time'?'Time':'Date &amp; time'} ${e2dt('e2f'+i,sx.from,!ed,s.timing==='date'?'date':s.timing==='time'?'time':'')}</span>`:`<span>From ${e2dt('e2f'+i,sx.from,!ed)}</span><span>To ${e2dt('e2t'+i,sx.to,!ed)}</span>`}</div>`}<div class="e2sg" style="text-align:right">${md.stepSigns.map(sl=>`${esc(sl.label)}: ${e2SignBtn('step:'+i+':'+sl.key,'Sign ('+e2RoleName(sl.role)+')',sl.role,sx[sl.key],!can)}`).join(' &nbsp; ')}</div></div></div>`+md.tables.filter(t=>t.afterStep===i).map(t=>e2TblOne(t,b,ed,can)).join('')+(typeof dehAfter==='function'?dehAfter(i,b,ed,can):'')}).join('')||'<div class="sub">No steps in this BMR.</div>'}
document.addEventListener('change',e=>{const t=e.target;if(!t||!t.id)return;const m=/^e2([ft])(\d+)$/.exec(t.id);if(m&&E2.no)e2St(+m[2],m[1]==='f'?'from':'to',t.value)});
async function e2St(i,key,v){const sx=((E2.d.extra.steps||{})[i])||{};let extra={};
 if(sx[key]&&sx[key]!==v){const o=await ask('Correct a recorded time',[{id:'reason',label:'Reason for the correction',required:true},SIGN],'Correct','Recorded now: <b>'+esc(fmt(sx[key]))+'</b>. The old time stays on the record; the new one is <b>'+esc(v?fmt(v):'(cleared)')+'</b>.');if(!o){e2Draw();return}extra={reason:o.reason,secret:o.password}}
 await e2Post('entry',Object.assign({op:'stepTime',index:i,key,value:v},extra))}
async function e2Sv(i,key,v){const sx=((E2.d.extra.steps||{})[i])||{},old=(sx.vals||{})[key];let extra={};const signed=E2.md.stepSigns.some(s=>sx[s.key]);
 if(signed&&old!==undefined&&old!==''&&String(old)!==String(v)){const o=await ask('Correct a signed entry',[{id:'reason',label:'Reason for the correction (the old value stays visible, struck through)',required:true},SIGN],'Correct',e2BomNote(i,key));if(!o){e2Draw();return}extra={reason:o.reason,secret:o.password}}
 await e2Post('entry',Object.assign({op:'stepVal',index:i,key,value:v},extra));return extra}
/* tell the signer when the same signature also corrects the linked BOM quantity */
function e2BomNote(i,key){const f=((E2.md.steps[i]||{}).fields||[]).find(z=>z.key===key);return f&&f.link&&f.type==='number'?'This also updates the Used Qty. of the linked BOM line.':''}
async function e2Sample(i){if(!confirm('Send a sample to QC from step '+(i+1)+'?'))return;try{await api('POST','/api/batches/'+encodeURIComponent(E2.no)+'/samples',{sentAt:nowLocal(),step:i,remark:E2.md.steps[i].text.slice(0,500)});await loadState();e2Flash('Sample sent to QC');e2Draw()}catch(e){alert(e.message)}}
/* ---------- tab 4 */
function e2Tables(b,ed,can){const md=E2.md;
 return`<h3 class="e2h">4. Catalyst &amp; Process Logs</h3>`+md.tables.filter(t=>!(t.afterStep>=0)).map(t=>e2TblOne(t,b,ed,can)).join('')}
function e2TblOne(t,b,ed,can){const md=E2.md,x=E2.d.extra,c=cfgOf(b.process),hp=!!c.pLabel;
  if(t.kind==='reference')return`<div class="panel"><b>${esc(t.name)}</b><div class="tw"><table><thead><tr>${t.columns.map(cl=>`<th>${esc(cl.label)} ${esc(cl.unit)}</th>`).join('')}</tr></thead><tbody>${t.rows.map(r=>`<tr>${r.map(v=>`<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></div>`;
  if(t.kind==='readings')return`<div class="panel"><b>${esc(t.name)}</b> <span class="sub">limits: temperature ${c.tempMin}–${c.tempMax} °C${hp?' · '+esc(c.pLabel)+' '+c.pMin+'–'+c.pMax+' '+esc(c.pUnit):''}</span>
   <div class="tw"><table><thead><tr><th>Sr.</th><th>Date &amp; time</th><th>Temp (°C)</th>${hp?'<th>'+esc(c.pLabel)+' ('+esc(c.pUnit)+')</th>':''}<th>Status</th><th>Entered by</th></tr></thead><tbody>${(b.readings||[]).map((r,i)=>`<tr><td>${i+1}</td><td>${esc(fmt(r.at))}</td><td class="${tempBad(r.temp,c)?'red':''}">${r.temp}</td>${hp?`<td class="${p2Bad(r.p2,c)?'red':''}">${r.p2==null?'—':r.p2}</td>`:''}<td>${(tempBad(r.temp,c)||p2Bad(r.p2,c))?'<span class="pill r">Out of range</span>':'<span class="pill g">OK</span>'}</td><td>${esc(r.by)}</td></tr>`).join('')}
   ${ed?`<tr class="e2add"><td>＋</td><td>${e2dt('rdAt2',nowLocal())}</td><td><input id="rdT2" type="number" step=".1" class="e2n"></td>${hp?'<td><input id="rdP22" type="number" step=".01" class="e2n"></td>':''}<td colspan="2"><button class="btn small" onclick="e2Reading()">Add reading</button></td></tr>`:''}</tbody></table></div></div>`;
  if(t.kind==='samples')return`<div class="panel"><b>${esc(t.name)}</b> <span class="pill">QC locked</span><div class="sub">Filled automatically when QC enters results (QC Samples page).</div>${sampleRows(b.no)}</div>`;
  const rows=(x.logs||{})[t.id]||[];
  return`<div class="panel"><b>${esc(t.name)}</b><div class="tw"><table><thead><tr><th>Sr.</th>${t.columns.map(cl=>`<th>${esc(cl.label)} ${esc(cl.unit)}</th>`).join('')}<th>${esc(t.signCol||'Sign')}</th><th></th></tr></thead><tbody>${rows.map((r,i)=>`<tr style="${r.struck?'text-decoration:line-through;opacity:.6':''}"><td>${i+1}</td>${r.values.map(v=>`<td>${esc(v)}</td>`).join('')}<td style="text-decoration:none">${r.sign?e2Who(r.sign):(can&&!r.struck?`<button class="btn sgn sm" onclick="e2Sign('log:${t.id}:${i}','operator')">Sign</button>`:'')}</td><td style="text-decoration:none">${r.struck?`<span class="sub">struck ${CIRC_(r.corr)}: ${esc(r.strikeReason)}</span>`:(ed?`<button class="btn secondary sm" onclick="e2Strike('${t.id}',${i})">Strike</button>`:'')}</td></tr>`).join('')}
   ${ed?`<tr class="e2add"><td>＋</td>${t.columns.map((cl,j)=>`<td><input id="lg_${t.id}_${j}" class="e2t"></td>`).join('')}<td colspan="2"><button class="btn small" onclick="e2LogAdd('${t.id}',${t.columns.length})">Add row</button></td></tr>`:''}</tbody></table></div></div>`}
let E2RD=false;
async function e2Reading(){if(E2RD)return;const no=E2.no,t=$('rdT2').value,c=cfgOf(e2b().process);if(t==='')return alert('Enter the temperature.');if(c.pLabel&&$('rdP22').value==='')return alert('Enter '+c.pLabel+'.');
 const body={temp:t,p2:c.pLabel?$('rdP22').value:undefined,at:getDT('rdAt2')||nowLocal(),note:''},fields={rdAt2:$('rdAt2').value,rdT2:t};if(c.pLabel)fields.rdP22=$('rdP22').value;
 body.rid=e2RidFor(no,'add:reading',body);return e2ReadingSend(no,body,fields)}
async function e2ReadingSend(no,body,fields){if(E2RD)return;E2RD=true;e2Flash('Saving…');
 try{const r=await api('POST','/api/batches/'+encodeURIComponent(no)+'/readings',body);e2dDel(no,e2Did('add:reading',body));
  if(E2.no===no)E2.drop=/^rd(T2|P22|At2)$/;e2Toast('Reading saved');
  try{await loadState()}catch(x){}
  if(E2.no===no){e2Flash('Reading saved');e2Draw()}if(r.outOfRange)alert('Reading is OUTSIDE the BMR range. The Production Supervisor has been alerted.')}
 catch(e){e2dSave(no,{id:e2Did('add:reading',body),kind:'reading',path:'readings',body,fields,label:'Reading '+body.temp+' °C',tab:E2.tab});
  if(E2.no===no){e2Flash('Not saved',true);e2Draw()}e2Toast('Not saved: '+e.message,true);alert(e.message)}finally{E2RD=false}}
function e2LogAdd(id,n){const v=[];for(let j=0;j<n;j++)v.push($('lg_'+id+'_'+j).value);if(!v.some(z=>String(z).trim()))return alert('Enter at least one value.');const body={op:'logAdd',table:id,values:v},pre='add:log:'+id,fields={};v.forEach((x,j)=>fields['lg_'+id+'_'+j]=x);body.rid=e2RidFor(E2.no,pre,body);const did=e2Did(pre,body);e2Post('entry',body,{id:did,fields,label:'New row in '+(((E2.md.tables||[]).find(t=>t.id===id)||{}).name||'table')})}
async function e2Strike(id,i){const o=await ask('Strike through this row',[{id:'reason',label:'Reason (kept in the record)',required:true},SIGN],'Strike through');if(o)e2Post('entry',{op:'logStrike',table:id,index:i,reason:o.reason,secret:o.password})}
/* ---------- tab 5 */
function e2Final(b,ed,can,closed){const md=E2.md,x=E2.d.extra,c=cfgOf(b.process),pd=pdef(b.process)||{},bd=x.breakdowns||[],tanks=list('tanks');
 const lv=(id,k,l,v)=>`<div class="field"><label>${l}</label><input id="${id}" type="number" step=".01" value="${v??''}" ${ed?'':'disabled'} onchange="e2Fld('${k}',this.value)"></div>`;
 const dTime=(k,l)=>`<div class="field"><label>${l}</label>${e2dt('e2d_'+k,b[k],!ed)}</div>`;
 const pct=(pd.inputs||[]).filter(f=>f.kind==='pct');
 const hrsT=b.startAt&&b.endAt?hrs(b.startAt,b.endAt):null;
 return`<h3 class="e2h">5. Yield, Breakdown &amp; Sign-Off</h3>
 <div class="grid2"><div class="panel"><b>Yield reconciliation</b> <span class="pill ${b.yield==null?'':yieldOk(c,b.yield)?'g':'r'}">${b.yield==null?'Awaiting data':b.yield+' %'}</span><div class="sub">Acceptance: ${esc(yieldText(c))}</div><div class="sub">${esc(pd.yieldFormula||'')}</div>
  ${pct.length?`<div class="formgrid">${pct.map(f=>`<div class="field"><label>${esc(f.label)}</label><input type="number" step=".01" value="${(b.inputs||{})[f.k]??''}" ${ed?'':'disabled'} onchange="e2Inp('${f.k}',this.value)"></div>`).join('')}</div>`:''}${tanks.length?`<div class="field"><label>Receiving tank</label><select ${ed?'':'disabled'} onchange="e2Fld('tank',this.value)"><option value=""></option>${tanks.map(z=>`<option ${b.tank===z?'selected':''}>${esc(z)}</option>`).join('')}</select></div>`:''}<div class="sub">Yield is calculated by the system from the quantities above and the approved QC results; it is provisional until the final sample is approved.</div></div></div>
 <div class="panel"><b>Reaction &amp; settling times</b><div class="sub">A time that is already recorded can only be changed with a reason and your MPIN; the old time stays on the record (see the correction footnotes below).</div><div class="formgrid" id="e2Times">
  ${dTime('reactionStart','Reaction start')}${dTime('reactionEnd','Reaction end')}${dTime('settleStart','Settling start')}${dTime('settleEnd','Settling end')}</div></div>
 <div class="panel"><b>Remarks / deviations</b><div class="formgrid">
  <div class="field" style="grid-column:1/-1"><textarea rows="2" ${ed?'':'disabled'} onchange="e2Fld('remarks',this.value)">${esc(b.remarks||'')}</textarea></div></div></div>
 <div class="panel"><b>Breakdown report</b> · total ${bd.reduce((a,r)=>a+r.hrs,0).toFixed(2)} h<div class="tw"><table><thead><tr><th>Sr.</th><th class="l">Type</th><th>Start</th><th>End</th><th>Hours</th><th class="l">Remarks</th></tr></thead><tbody>${bd.map((r,i)=>`<tr><td>${i+1}</td><td class="l">${esc(r.type)}</td><td>${esc(r.start?fmt(r.start):'')}</td><td>${esc(r.end?fmt(r.end):'')}</td><td>${r.hrs}</td><td class="l">${esc(r.remark)}</td></tr>`).join('')}</tbody></table></div>${ed?`<button class="btn secondary sm" onclick="ebBd2()">＋ Add breakdown</button> ${bd.length?'<button class="btn secondary sm" onclick="ebBdDel2()">Remove last</button>':''}`:''}</div>
 ${md.deviationLog?`<div class="panel"><b>Deviation log</b><div class="tw"><table><thead><tr><th>Sr.</th><th>Deviation No.</th><th class="l">Description</th><th></th></tr></thead><tbody>${(x.deviations||[]).map((r,i)=>`<tr style="${r.struck?'text-decoration:line-through;opacity:.6':''}"><td>${i+1}</td><td>${esc(r.no)}</td><td class="l">${esc(r.desc)}</td><td style="text-decoration:none">${r.struck?CIRC_(r.corr)+' '+esc(r.strikeReason):(ed?`<button class="btn secondary sm" onclick="ebDevStrike2(${i})">Strike</button>`:'')}</td></tr>`).join('')}</tbody></table></div>${ed?'<button class="btn secondary sm" onclick="ebDev2()">＋ Log deviation</button>':''}</div>`:''}
 <div class="panel"><b>Batch action</b><div class="act">${e2Acts(b)}</div><div class="tw" style="margin-top:10px"><table><tbody>${md.signatures.map((s,k)=>`<tr><td class="l">${esc(s.label)}</td><td>${e2SignBtn('final:'+s.key,'e-Sign ('+e2RoleName(s.role)+')',s.role,(x.final||{})[s.key],!can||md.signatures.slice(0,k).some(z=>!(x.final||{})[z.key]))}</td></tr>`).join('')}</tbody></table></div><div class="sub">Final sign-off order: ${md.signatures.map(s=>esc(e2RoleName(s.role))).join(' first, then ')}.</div></div>
 <details class="panel"><summary><b>✎ GMP strike-through correction footnotes (①, ②, ③)</b> <span class="sub">(${(x.corrections||[]).length})</span></summary>${(x.corrections||[]).length?`<table><tbody>${x.corrections.map(cr=>`<tr><td>${esc(cr.mark)}</td><td class="l">${esc(cr.what)} — ${esc(cr.reason)}</td><td>${esc(cr.name||cr.by)} · ${esc(fmt(cr.at))}</td></tr>`).join('')}</tbody></table>`:'<div class="sub">No corrections. A signed or entered value can only be changed with a reason and MPIN; the old value stays visible, struck through.</div>'}</details>`}
async function e2Fld(k,v){const b=e2b();const val=['remarks','tank'].includes(k)?v:e2n(v);await e2Patch({fields:{[k]:val===''?(k==='remarks'||k==='tank'?'':null):val}})}
async function e2Inp(k,v){await e2Patch({inp:{[k]:e2n(v)===''?0:e2n(v)}})}
document.addEventListener('change',async e=>{const t=e.target;if(!t||!t.id||!E2.no)return;const m=/^e2d_(reactionStart|reactionEnd|settleStart|settleEnd)$/.exec(t.id);if(!m)return;
 const nt=x=>String(x||'').slice(0,16).replace(' ','T'),old=(e2b()||{})[m[1]]||'',v=t.value||'';if(nt(old)===nt(v))return;
 if(old){const o=await ask('Correct a recorded time',[{id:'reason',label:'Reason for the correction',required:true},SIGN],'Correct','Recorded now: <b>'+esc(fmt(old))+'</b>. The old time stays on the record; the new one is <b>'+esc(v?fmt(v):'(cleared)')+'</b>.');if(!o){e2Draw();return}
  return e2Patch({fields:{[m[1]]:v},reason:o.reason,secret:o.password})}
 e2Patch({fields:{[m[1]]:v}})});
/* wrappers so the final-tab dialogs redraw this page */
async function ebBd2(){const o=await ask('Add breakdown',[{id:'type',label:'Type',type:'select',options:E2.md.breakdown},{id:'start',label:'Start',type:'datetime-local',value:nowLocal()},{id:'end',label:'End',type:'datetime-local',value:nowLocal()},{id:'remark',label:'Remark'}],'Add');if(!o)return;e2Post('entry',{op:'breakdowns',rows:[...(E2.d.extra.breakdowns||[]),o]})}
function ebBdDel2(){const r=[...(E2.d.extra.breakdowns||[])];r.pop();e2Post('entry',{op:'breakdowns',rows:r})}
async function ebDev2(){const o=await ask('Log deviation',[{id:'no',label:'Deviation no.'},{id:'desc',label:'Description',type:'textarea',required:true}],'Add');if(o){const body={op:'deviationAdd',no:o.no,desc:o.desc};body.rid=e2RidFor(E2.no,'add:dev',body);e2Post('entry',body,{id:e2Did('add:dev',body),label:'Deviation '+(o.no||'')})}}
async function ebDevStrike2(i){const o=await ask('Strike through deviation',[{id:'reason',label:'Reason',required:true},SIGN],'Strike through');if(o)e2Post('entry',{op:'deviationStrike',index:i,reason:o.reason,secret:o.password})}
/* ---------- quick switch from the top bar */
async function e2Switch(uid){if(!uid)return;const o=await ask('Switch user to '+uid,[{id:'m',label:'Their 6-digit MPIN',type:'password',required:true}],'Switch','This tab continues as the other person. It is recorded in the audit trail.');if(!o){e2Draw();return}
 try{const r=await api('POST','/api/quick-switch',{userId:uid,mpin:o.m});try{sessionStorage.setItem('mpm_tok',r.token)}catch(e){}location.reload()}catch(e){alert(e.message);e2Draw()}}
const _startSession75=startSession;startSession=function(){_startSession75.apply(this,arguments);loadSigners();e2List()};
const _showPage75=showPage;showPage=function(p){_showPage75.apply(this,arguments);if(p==='batch'&&!E2.view)e2List()};

/* stage ribbon: signed / total operator signs of one phase tab */
function e2TabCount(k,md,proc,nw){if(nw||!/^[0-9]+$/.test(k)||+k<2||!E2.d)return'';try{const P=f1Phases(md,proc)[+k-2];if(!P)return'';const x=(E2.d.extra||{}).steps||{},k0=(md.stepSigns[0]||{}).key;let t=0,n=0;for(let i=P.a;i<=P.b;i++){const st=md.steps[i];if(st.ins)continue;t++;if((x[i]||{})[k0])n++}return t?`<span class="tc ${n===t?'':'o'}">${n}/${t}</span>`:''}catch(e){return''}}
