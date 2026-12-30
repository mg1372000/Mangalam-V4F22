/* SECTION: e-BMR layout (phase tabs, steps as a table)  VERSION: 1.0 (stage F1, front end only)
   Page file. Replaces e2Draw from 75_ebmr_page.js; every save/sign function of that file is reused unchanged. */
const F1_PH={
 Esterification:[{n:'Charging',a:0,b:4,h:'Charging, steps 1–5'},{n:'Reaction',a:5,b:9,h:'Reaction and sampling, steps 6–10'},{n:'Settling and transfer',a:10,b:11,h:'Settling and transfer, steps 11–12'}],
 Isomerisation:[{n:'Charging',a:0,b:5,h:'Preparation and charging, steps 1–6'},{n:'Reaction',a:6,b:7,h:'Reaction and sampling, steps 7–8'},{n:'Cooling',a:8,b:9,h:'Cooling and settling, steps 9–10'},{n:'Transfer',a:10,b:10,h:'Transfer through the sparkler filter, step 11'}],
 Saponification:[{n:'Charging',a:0,b:4,h:'Charging, steps 1–5'},{n:'Reaction',a:5,b:7,h:'Reaction, steps 6–8'},{n:'Cooling and sampling',a:8,b:12,h:'Cooling and sampling, steps 9–13'},{n:'Ist wash',a:13,b:21,h:'Ist wash, steps 14–21'},{n:'IInd sodium wash',a:22,b:28,h:'IInd sodium wash, steps 22–27'},{n:'Transfer and dewatering',a:29,b:35,h:'Transfer and dewatering, steps 28–33'}],
 Dehydrogenation:[{n:'Charging',a:0,b:4,h:'Charging, steps 1–5'},{n:'Reaction and sampling',a:5,b:10,h:'Reaction and sampling, steps 6–10'},{n:'Cooling and xylene check',a:11,b:13,h:'Cooling and xylene check, steps 11–13'},{n:'Filtration',a:14,b:16,h:'Filtration, steps 14–16'}]};
/* phases of a master; a process without a definition (or whose step count changed) gets one tab with all its steps */
function f1No(i){return E2.md.steps.slice(0,i+1).filter(z=>!z.ins).length}
function f1Phases(md,proc){const n=md.steps.length,p=F1_PH[proc];
 if((md.sections||[]).length&&md.steps.every(z=>z.sec!=null)){const o=[];md.sections.forEach((sc,k)=>{const ix=md.steps.map((z,j)=>z.sec===k?j:-1).filter(j=>j>=0);if(!ix.length)return;const a=ix[0],b=ix[ix.length-1],f=md.steps.slice(0,a).filter(z=>!z.ins).length+1,l=md.steps.slice(0,b+1).filter(z=>!z.ins).length;o.push({n:sc.name,a,b,h:sc.name+', steps '+f+(l>f?'–'+l:'')})});if(o.length)return o}if(p&&p[p.length-1].b===n-1)return p;return[{n:'Manufacturing',a:0,b:n-1,h:'Manufacturing operations, steps 1–'+n}]}
function f1Tabs(nw,md,proc){const t=[['1','Checklist, reactor & basic instruction']];
 f1Phases(md,proc).forEach((p,i)=>t.push([String(i+2),p.n]));if(proc==='Dehydrogenation'&&!nw)t.push(['s','Samples']);t.push(['y','Yield and batch action']);return t}
/* one phase tab: the steps of that phase as a table (a Dehydrogenation-type process also shows its source-batch panel in the first one) */
function f1Phase(b,ed,can,pi){const md=E2.md,PH=f1Phases(md,b.process),P=PH[pi];if(!P)return'';
 const src=(pi===0&&(pdef(b.process)||{}).sources)?e2Sources(false,b,ed):'';
 const nav=`<div class="f1nav">${pi>0?`<button class="btn secondary" onclick="E2.tab='${pi+1}';e2Draw();window.scrollTo(0,0)">‹ Previous section: ${esc(PH[pi-1].n)}</button>`:`<button class="btn secondary" onclick="E2.tab='1';e2Draw();window.scrollTo(0,0)">‹ Previous section: Checklist, reactor and basic instruction</button>`}<button class="btn" onclick="E2.tab='${pi<PH.length-1?pi+3:(b.process==='Dehydrogenation'?'s':'y')}';e2Draw();window.scrollTo(0,0)">Next section: ${pi<PH.length-1?esc(PH[pi+1].n):(b.process==='Dehydrogenation'?'Samples':'Yield and batch action')} ›</button></div>`;
 return nav+src+f1Steps(e2Ops(b,ed,can),P,md)}
/* last tab: bill of material (read only), the logs that do not belong to a step, yield, breakdowns, deviations and the final sign-off */
function f1Yield(b,ed,can,closed){const so=e2Sources;e2Sources=function(){return''};let bm;try{bm=e2Bom(false,b,ed)}finally{e2Sources=so}
 return'<h3 class="e2h">Bill of Material (read only after start)</h3>'+bm.replace(/^<h3[^>]*>[^<]*<\/h3>/,'')+e2Tables(b,ed,can)+e2Final(b,ed,can,closed)}
/* turn the original step blocks into table rows: No. | instruction | date & time | signatures; tables placed under a step follow it */
/* ---- F7 correction cards: one card per step, current value + the whole correction history */
function f1BomLocked(rowKey){const md=E2.md,op=(md.stepSigns[0]||{}).key,sx=E2.d.extra.steps||{};return md.steps.some((st,i)=>(st.fields||[]).some(f=>f.link===rowKey)&&(sx[i]||{})[op])}
function f1Items(i){const md=E2.md,b=e2b(),x=E2.d.extra,st=md.steps[i],sx=(x.steps||{})[i]||{},cs=x.corrections||[],it=[];
 (st.fields||[]).forEach(f=>{if(f.type==='select')return;
  if(f.link){const row=md.bom.find(r=>r.key===f.link);if(!row)return;const k=e2key(row,b.process),v=k?e2val(b,k,b.process):'';
   it.push({id:'b:'+row.key,label:f.label||row.name,cur:v,unit:f.unit||row.unit||'',cs:cs.filter(c=>c.bom===row.key&&c.key!=='ar'),k,row});return}
  if(f.auto)return;it.push({id:'f:'+f.key,label:f.label,cur:(sx.vals||{})[f.key],unit:f.unit||'',cs:cs.filter(c=>c.step===i&&c.key===f.key),key:f.key})});
 ['date','from','to'].forEach(k=>{const c=cs.filter(z=>z.step===i&&z.key===k);if(c.length)it.push({id:'t:'+k,label:c[0].field,cur:sx[k],unit:'',cs:c,time:k})});
 return it.filter(z=>(z.cur!==undefined&&z.cur!==''&&z.cur!==null&&!(z.cur===0))||z.cs.length)}
function f1Card(i){const its=f1Items(i);if(!its.length)return'';const can=E2.can&&E2.ed!==false,MK=['➀','➁','➂','➃','➄','➅','➆','➇','➈','➉'];
 const nc=its.reduce((n,z)=>n+z.cs.length,0);return`<div class="f1cw"><button type="button" class="f1pen" title="Corrections of this step" aria-label="Corrections of this step" onclick="f1Tg(this)">✎${nc?`<sup>${nc}</sup>`:''}</button><div class="f1cc f1shut">${its.map(z=>{const orig=z.cs.length?z.cs[0].old:z.cur,fmtv=v=>esc(v===undefined||v===''?'—':(z.time?fmt(v):v))+(z.unit&&!z.time?' '+esc(z.unit):''),mk=n=>MK[n]||('('+(n+1)+')');
  const chain=z.cs.length?`<span class="f1old">${fmtv(orig)}</span>${z.cs.slice(0,-1).map((c,n)=>`<sup>${mk(n)}</sup><span class="f1old">${fmtv(c.new)}</span>`).join('')}<sup>${mk(z.cs.length-1)}</sup>`:'';
  const notes=z.cs.length?`<div class="f1fn">${z.cs.map((c,n)=>`<div><b>${mk(n)}</b> ${fmtv(c.old)} → <b>${fmtv(c.new)}</b><span class="f1why">${esc(c.reason)}</span><span class="sub">${esc(c.name)} (${esc(c.by)}) e-signed · ${esc(fmt(c.at))}</span></div>`).join('')}</div>`:'';
  return`<div class="f1ci ${z.cs.length?'f1cd':''}"><div class="f1cl"><div class="f1lab">${esc(z.label)}</div><div class="f1val">${chain}<b class="f1now">${fmtv(z.cur)}</b></div>${can?`<button type="button" class="f1pen sm" title="Correct" aria-label="Correct" onclick="f1Correct(${i},'${z.id}')">✎</button>`:''}</div>${notes}</div>`}).join('')}</div></div>`}
function f1Tg(b){const c=b.nextElementSibling;c.classList.toggle('f1shut');b.classList.toggle('on',!c.classList.contains('f1shut'))}
async function f1Correct(i,id){const its=f1Items(i),z=its.find(q=>q.id===id)||its[0];if(!z)return;
 const o=await ask('Correct an entry – step '+f1No(i),[{id:'fld',label:'Process field to correct',type:'select',options:its.map(q=>q.label)},{id:'val',label:'Corrected value',required:true},{id:'reason',label:'Reason for the correction (mandatory)',type:'textarea',required:true},SIGN],'Submit correction','Recorded now: '+its.map(q=>esc(q.label)+' = <b>'+esc(q.time?fmt(q.cur):q.cur)+(q.unit?' '+esc(q.unit):'')+'</b>').join(' · ')+'. The previous value stays on the record; date and time are taken from the server.');
 if(!o)return;const t=its.find(q=>q.label===o.fld)||z,v=o.val;
 if(t.time){const kind=(E2.md.steps[i]||{}).timing,tm=/^\s*(\d{1,2}):(\d\d)\s*$/.exec(v);
  const iso=kind==='time'?(tm?tm[1].padStart(2,'0')+':'+tm[2]:null):kind==='date'?dtFromText(v,false):(/\d:\d\d\s*$/.test(v)?dtFromText(v,true):null);
  if(!iso&&!(kind==='date'?/^\d{4}-\d\d-\d\d$/:kind==='time'?/^$/:/^\d{4}-\d\d-\d\d[T ]\d\d:\d\d$/).test(v.trim()))return alert('Write it as '+(kind==='time'?'HH:MM':kind==='date'?'DD/MM/YYYY':'DD/MM/YYYY HH:MM')+' (24-hour).');
  return e2Post('entry',{op:'stepTime',index:i,key:t.time,value:iso||v.trim(),reason:o.reason,secret:o.password})}
 if(t.row){const n=e2n(v);if(n===''||isNaN(+n))return alert('Enter a number.');return e2Patch(Object.assign(e2b().process===EST?{fields:{[t.k]:n}}:{inp:{[t.k]:n}},{reason:o.reason,secret:o.password}))}
 return e2Post('entry',{op:'stepVal',index:i,key:t.key,value:v,reason:o.reason,secret:o.password})}
function f1Steps(html,P,md){const d=document.createElement('div');d.innerHTML=html;const kids=[...d.children],sx=(E2.d&&E2.d.extra.steps)||{};
 const sl=md.stepSigns||[],op=(sl[0]||{}).key,NC=3+sl.length;let rows='',i=-1,firstOpen=-1;
 for(let k=0;k<md.steps.length;k++){if(!md.steps[k].ins&&!((sx[k]||{})[op])){firstOpen=k;break}}
 const nSigned=md.steps.filter((z,k)=>!z.ins&&(sx[k]||{})[op]).length,nAll=md.steps.filter(z=>!z.ins).length;
 kids.forEach(el=>{if(el.classList.contains('e2step')){i++;if(!P||i<P.a||i>P.b)return;
   if(i===P.a)rows+=`<tr class="f1ph"><td colspan="${NC}">${esc(P.h)}</td></tr>`;
   const tm=el.querySelector('.e2tm'),bd=el.querySelector('.e2sb'),st=md.steps[i],x=sx[i]||{};const tmH=(tm&&!st.ins)?tm.outerHTML:'<span class="sub">—</span>';
   let extra='';
   if(st.arReq){(st.fields||[]).filter(f=>f.link).forEach(f=>{const cell=((E2.d.extra.bom||{})[f.link])||{};extra+=`<div class="arrow"><label>A.R. / batch no. <input class="e2t" ${E2.ed?'':'disabled'} value="${esc(cell.ar||'')}" onchange="e2Ar('${f.link}',this.value)"></label><span class="sub">${cell.ar?'Recorded with the operator sign.':'Required before the operator can sign.'}</span></div>`})}
   const na=x[op]&&x[op].na;
   const cells=st.ins?sl.map(()=>'<td class="f1s"><span class="sub">—</span></td>').join(''):sl.map((g,ix)=>{if(ix&&st.signMode==='op')return'<td class="f1s"><span class="sub">—</span></td>';let h=na&&ix===0?'<span class="pill">N/A</span>':e2SignBtn('step:'+i+':'+g.key,'Sign',g.role,x[g.key],!E2.can);
     if(ix===0&&!na&&st.cond&&!x[op]&&E2.can)h+=` <button class="btn secondary sm" onclick="f1Na(${i})" title="This step is not needed in this batch">N/A</button>`;return`<td class="f1s">${h}</td>`}).join('');
   const cls=st.ins?'f1ins':md.strictOrder&&firstOpen>=0&&i>firstOpen?'f1lock':(i===firstOpen&&md.strictOrder?'f1cur':'');
   rows+=`<tr class="${cls}"><td class="f1n">${st.ins?'':f1No(i)}</td><td class="f1b">${f1Body(bd)}${extra}${f1Card(i)}</td><td class="f1t_">${tmH}</td>${cells}</tr>`}
  else if(el.classList.contains('panel')&&i>=0&&P&&i>=P.a&&i<=P.b){rows+=`<tr class="f1ex"><td></td><td colspan="${NC-1}">${el.outerHTML}</td></tr>`}});
 const foot=sl.length>1?`<div class="f1foot"><span class="sub">The next step opens after the previous one is signed by the operator. The supervisor can sign any signed step, or all at once.</span><button class="btn" onclick="f1SignAll()" ${E2.can?'':'disabled'}>${esc(sl[1].label)}: sign all waiting</button></div>`:'';
 return`<div class="f1w"><div class="sub f1cnt">${nSigned} of ${nAll} steps signed (${esc((sl[0]||{}).label||'operator')})</div><table class="f1t"><thead><tr><th>No.</th><th>BMR instruction</th><th>Date &amp; time</th>${sl.map(g=>`<th>${esc(g.label)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>${foot}`}
function f1Body(bd){const c=bd.cloneNode(true);c.querySelectorAll('.e2tm,.e2sg').forEach(n=>n.remove());return c.innerHTML}
async function f1SignAll(){const md=E2.md,sl=md.stepSigns,sx=E2.d.extra.steps||{};const w=md.steps.map((s,k)=>k).filter(k=>md.steps[k].signMode!=='op'&&(sx[k]||{})[sl[0].key]&&!(sx[k]||{})[sl[1].key]);
 if(!w.length)return alert('Nothing is waiting for the supervisor.');const o=await e2AskSign(sl[1].label+': sign '+w.length+' step(s)',[sl[1].role],[]);if(!o)return;
 for(const k of w){await e2Post('sign',{target:'step:'+k+':'+sl[1].key,secret:o.password})}}
async function f1Na(i){const o=await e2AskSign('Not applicable: step '+(i+1),['operator'],[]);if(!o)return;e2Post('sign',{target:'step:'+i+':'+E2.md.stepSigns[0].key,secret:o.password,na:true})}
/* A quantity typed in a step that is linked to a BOM line also sets that line's used quantity on the batch (typed once, batch size follows). */
const _e2Sv97=e2Sv;
e2Sv=async function(i,key,v){const sg=await _e2Sv97(i,key,v);const b=e2b(),f=b&&E2.md.steps[i]&&(E2.md.steps[i].fields||[]).find(z=>z.key===key);
 if(!f||!f.link||f.type!=='number')return;
 /* if the step value was not saved (correction cancelled or refused), do not change the BOM quantity either */
 const saved=((((E2.d.extra.steps||{})[i])||{}).vals||{})[key];if(String(e2n(saved??''))!==String(e2n(v)))return;
 const L=E2.md.bom.find(z=>z.key===f.link),LK=L?e2key(L,b.process):null;
 if(LK&&String(e2val(b,LK,b.process)??'')!==String(e2n(v)===''?0:e2n(v)))await e2Used(LK,v,L.key,sg)};

/* ---- Dehydrogenation Samples tab: the same samples as the QC Samples page (nothing is entered twice) */
const F1_SMP=[['IBO check','inprocess'],['GC after cooling','inprocess'],['Xylene check','inprocess'],['Filtrate / final','final']];
function f1Samples(b,ed,can){const PH=f1Phases(E2.md,b.process),ls=samplesFor(b.no).slice().sort((x,y)=>x.id-y.id);
 const nav=`<div class="f1nav"><button class="btn secondary" onclick="E2.tab='${PH.length+1}';e2Draw();window.scrollTo(0,0)">‹ Previous section: ${esc(PH[PH.length-1].n)}</button><button class="btn" onclick="E2.tab='y';e2Draw();window.scrollTo(0,0)">Next section: Yield and batch action ›</button></div>`;
 const res=x=>{const c=x.comps||{},k=Object.keys(c).filter(z=>c[z]!==''&&c[z]!=null);return k.length?k.map(z=>esc(z)+' '+esc(c[z])+' %').join(', ')+(x.meets===false?' <span class="pill r">not complying</span>':x.meets===true?' <span class="pill g">complies</span>':''):'–'};
 const stt=x=>x.status==='Sent'?'Waiting for QC':x.status==='Received'?'Received by QC':esc(x.status||'');
 const rows=ls.map((x,i)=>`<tr><td>${i+1}</td><td class="l">${esc(String(x.sentRemark||'').replace(/^\[[^\]]*\]\s*/,'')||x.purpose||'')}</td><td>${esc(fmt(x.sentAt))}</td><td>${esc(x.ar||'waiting')}</td><td>${stt(x)}</td><td class="l">${res(x)}</td><td>${esc(x.sentBy||'')}</td></tr>`).join('');
 const form=ed?`<div class="panel"><b>Send sample to QC</b><div class="formgrid"><div class="field"><label>Sample</label><select id="f1SmK">${F1_SMP.map((z,i)=>`<option value="${i}">${esc(z[0])}</option>`).join('')}</select></div></div><button class="btn" onclick="f1SendSample()">Send sample</button> <span class="sub">Reactor and batch number are filled in automatically. The A.R. number is given by QC.</span></div>`:'';
 return nav+`<div class="panel"><b>Samples</b><div class="sub">All samples of this batch with QC results. Results come from QC automatically.</div><div class="tw"><table><thead><tr><th>No.</th><th class="l">Purpose</th><th>Sent</th><th>A.R. no.</th><th>Status</th><th class="l">Result</th><th>Sent by</th></tr></thead><tbody>${rows||'<tr><td colspan="7" class="sub">No sample sent yet.</td></tr>'}</tbody></table></div></div>`+form}
async function f1SendSample(){const z=F1_SMP[+$('f1SmK').value];try{await api('POST','/api/batches/'+encodeURIComponent(E2.no)+'/samples',{sentAt:nowLocal(),purpose:z[1],remark:'[Sample] '+z[0]});await loadState();e2Flash('Sample sent to QC');e2Draw()}catch(e){alert(e.message)}}
