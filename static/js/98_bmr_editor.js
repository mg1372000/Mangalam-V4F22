/* SECTION: Admin "edit BMR" page in the approved layout (F11)  VERSION: 1.0
   Replaces bmDraw of 70_bmr_master.js. Saving, version history, process copy and the old BOM / table / limit / signature cards are reused. */
const BE={hist:{},prev:false};
const be$=s=>document.querySelector(s);
function bePrep(d){let n=0;(d.steps||[]).forEach((s,i)=>{if(!s._id)s._id='s'+(++n)+'_'+i});
 const byNo={};let k=0;(d.steps||[]).forEach(s=>{if(!s.ins){k++;byNo[k]=s._id}});
 (d.steps||[]).forEach(s=>{if(s.after&&byNo[s.after]&&!s._aid)s._aid=byNo[s.after]});
 (d.tables||[]).forEach(t=>{if(t.afterStep!=null&&d.steps[t.afterStep]&&!t._aid)t._aid=d.steps[t.afterStep]._id});
 if(!d.sections||!d.sections.length){d.sections=[{name:'Manufacturing operations'}];(d.steps||[]).forEach(s=>s.sec=0)}
 d.lists=d.lists||[];d.yieldCfg=Object.assign({method:'standard',auto:true,precision:2,num:'actual',den:'feed',mult:100,min:null,max:null},d.yieldCfg||{})}
/* before saving: turn the editor's step references back into step numbers / indices */
function beCommit(){const d=BM.data;d.equipment=(d.equipment||[]).filter(g=>(g.name||'').trim());const ix={},no={};let k=0;d.steps.forEach((s,i)=>{ix[s._id]=i;if(!s.ins){k++;no[s._id]=k}});
 d.steps.forEach(s=>{if(s._aid&&no[s._aid])s.after=no[s._aid];else delete s.after;if(s.ins){delete s.signMode}});
 (d.tables||[]).forEach(t=>{if(t._aid&&ix[t._aid]!=null)t.afterStep=ix[t._aid];else delete t.afterStep});
 d.yieldCfg.min=d.cfg&&d.cfg.yieldMin!=null?d.cfg.yieldMin:null;d.yieldCfg.max=d.cfg&&d.cfg.yieldMax?d.cfg.yieldMax:null}
const _bmLoad0=bmLoad;bmLoad=function(p){BM.proc=p;BM.ver=BM.all[p];BM.data=JSON.parse(JSON.stringify(BM.ver.data));bePrep(BM.data);BM.note='';bmDraw()};
const _bmLoadVer0=bmLoadVer;bmLoadVer=async function(id,ver){try{const r=await api('GET','/api/bmr/master/'+id);BM.data=r.master.data;bePrep(BM.data);BM.note='Version '+ver+' is loaded in the editor. Press “Save & apply” to restore it as the newest version.';closeModal(true);bmDraw()}catch(e){alert(e.message)}};
const _bmSave0=bmSave;bmSave=async function(){beCommit();return _bmSave0()};
const beSecOf=i=>BM.data.sections[BM.data.steps[i].sec||0];
function beNoOf(i){return BM.data.steps.slice(0,i+1).filter(z=>!z.ins).length}
function beStepLabels(){const d=BM.data,o=[];d.sections.forEach((sc,k)=>{let n=0;d.steps.forEach(s=>{if(s.sec===k){n++;o.push([s._id,sc.name+' · Step '+n])}})});return o}
/* ---- small editors */
function beSet(path,v){bmSetP(BM.data,path,v)}
function bePlain(t){return smRich((t||'').replace(/\{reactor\}/g,'[reactor]').replace(/\{qty(?::([^}]*))?\}/g,(m,a)=>'[quantity '+(a||'').trim()+']').replace(/\{choice:([^}]*)\}/g,(m,a)=>'[select: '+a.split('|').join(' / ')+']').replace(/\{sum:[^}]*\}/g,'[QC result]'))}
function beTxt(path,ph,cls){const v=bmGet(BM.data,path);return`<input data-p="${path}" class="${cls||''}" value="${esc(v??'')}" placeholder="${esc(ph||'')}" oninput="beSet('${path}',this.value)">`}
function beNum(path,ph){const v=bmGet(BM.data,path),z=path==='cfg.yieldMax';return`<input data-p="${path}" type="number" step="any" value="${v==null||(z&&!v)?'':v}" placeholder="${esc(ph||(z?'no upper limit':''))}" onchange="beSet('${path}',this.value===''?${z?0:'null'}:+this.value)">`}
function beEqSet(i,k,v){const g=BM.data.equipment[i];if(k==='name')g.name=v;else g.items=v.split(',').map(x=>x.trim()).filter(Boolean)}
function beLstSet(i,k,v){const g=BM.data.lists[i];if(k==='name')g.name=v;else g.options=v.split(',').map(x=>x.trim()).filter(Boolean)}
function beBox(t,sub,body,extra){return`<div class="aebox"><div class="aebh"><b>${t}</b>${extra||''}</div>${sub?`<div class="sub">${sub}</div>`:''}${body}</div>`}
function beHead(){const v=BM.ver,inf=BM.info[BM.proc]||{};
 return`<div class="heading"><div><div class="eyebrow">ADMIN · BMR MASTER</div><h2>Admin: edit BMR</h2><div class="sub">Configure your BMR steps and supporting masters. Every save is a new version with your reason and signature; batches already running keep their version.</div></div></div>
 <div class="aebox"><div class="aerow"><label>Process <select onchange="bmLoad(this.value)">${Object.keys(BM.all).map(p=>`<option ${p===BM.proc?'selected':''}>${esc(p)}</option>`).join('')}</select></label>
 <span>Current: <b>version ${v.version}</b> · BMR <b>${esc(v.bmrNo)}</b> · saved ${esc(fmt(v.createdAt))} by ${esc(v.createdBy)}${inf.copyOf?' · copy of '+esc(inf.copyOf):''}</span>
 <button class="btn secondary sm" onclick="bmVersions()">Version history</button><button class="btn secondary sm" onclick="bmNewProc()">+ Add new process (copy)</button></div>${BM.note?`<div class="sub" style="color:#b45309">${BM.note}</div>`:''}</div>`}
const beIsRx=g=>/reactor/i.test(g.name||'');
function beStart(d){return beBox('Start Screen &amp; Equipment Lists','The reactors the operator can choose on the start screen.',
 `${d.equipment.map((g,i)=>beIsRx(g)?`<div class="aeeq"><input class="aen" value="${esc(g.name)}" placeholder="List name" oninput="beEqSet(${i},'name',this.value)"><input class="aev" value="${esc((g.items||[]).join(', '))}" placeholder="Reactors (comma-separated, e.g. R-301G, R-301H)" oninput="beEqSet(${i},'items',this.value)"></div>`:'').join('')}
 ${d.equipment.some(beIsRx)?'':`<button class="btn secondary sm" onclick="BM.data.equipment.unshift({name:'Reactors',items:[]});bmDraw()">+ Add reactors list</button>`}
 <div class="aerow" style="margin-top:8px"><label>Yield limit (NLT %) ${beNum('cfg.yieldMin')}</label></div>`)}
function beYield(d){const y=d.yieldCfg,cu=y.method==='custom',sel=(p,opts,v)=>`<select onchange="beSet('${p}',this.value==='true'?true:this.value==='false'?false:isNaN(this.value)||this.value===''?this.value:+this.value);bmDraw()">${opts.map(o=>`<option value="${o[0]}" ${String(v)===String(o[0])?'selected':''}>${o[1]}</option>`).join('')}</select>`;
 return beBox('Yield Calculation Settings','',`<div class="aegrid">
 <label>Calculation method ${sel('yieldCfg.method',[['standard','Standard yield formula'],['custom','Custom ratio formula']],y.method)}</label>
 <label>Maximum yield limit (NMT %, optional) ${beNum('cfg.yieldMax')}</label>
 <label>Decimal precision ${sel('yieldCfg.precision',[[0,'0'],[1,'1'],[2,'2'],[3,'3']],y.precision)}</label>
 ${cu?`<label>Custom formula numerator ${sel('yieldCfg.num',[['actual','Quantity manufactured (D)'],['batch','Batch size (A)'],['prod','Product in batch: D × E ÷ 100 (E = % in last sample)']],y.num)}</label>
 <label>Custom formula denominator ${sel('yieldCfg.den',[['feed','Feed in batch: A × B ÷ 100 (B = % in first sample)'],['batch','Batch size (A)'],['actual','Quantity manufactured (D)']],y.den)}</label>
 <label>Formula multiplier ${beNum('yieldCfg.mult')}</label><label>Components added for B (first sample)<input value="${esc((y.bComps||[]).join(', '))}" placeholder="Alpha Pinene, Beta Pinene, Tricyclene, Camphene" oninput="BM.data.yieldCfg.bComps=this.value.split(',').map(x=>x.trim()).filter(Boolean)"></label><label>Components added for E (last sample)<input value="${esc((y.eComps||[]).join(', '))}" placeholder="Tricyclene, Camphene" oninput="BM.data.yieldCfg.eComps=this.value.split(',').map(x=>x.trim()).filter(Boolean)"></label>`:''}
 <label>Automatic calculation ${sel('yieldCfg.auto',[['true','Enabled'],['false','Disabled']],String(y.auto))}</label></div>
 <div class="sub">Standard: this process's approved formula from the BMR. Custom: selected numerator ÷ selected denominator × multiplier (feed composition is taken from the first QC sample or the batch start). The standard formula stays the default.</div>`)}
function beChecklist(d){return beBox('Pre-start Checklist (one per line)','',`<textarea rows="4" oninput="BM.data.checklist=this.value.split('\\n').map(x=>x.trim()).filter(Boolean)">${esc((d.checklist||[]).join('\n'))}</textarea>`)+
 beBox('Basic instruction','Shown to the operator on the first tab and printed under the header.',`<textarea rows="4" oninput="BM.data.header.notes=this.value">${esc(d.header.notes||'')}</textarea>`)}
function beLists(d){const row=(g,i,kind)=>`<div class="aeeq"><input class="aen" value="${esc(g.name)}" placeholder="List name (e.g. Feed Tank)" oninput="${kind==='eq'?'beEqSet':'beLstSet'}(${i},'name',this.value)"><input class="aev" value="${esc((g[kind==='eq'?'items':'options']||[]).join(', '))}" placeholder="Comma-separated values (e.g. T-539, T-540)" oninput="${kind==='eq'?'beEqSet':'beLstSet'}(${i},'${kind==='eq'?'items':'options'}',this.value)"><button class="btn secondary sm danger" onclick="BM.data.${kind==='eq'?'equipment':'lists'}.splice(${i},1);bmDraw()">✕</button></div>`;
 return beBox('Custom Dropdown Lists (each creates an Insert button on steps)','Tanks, filters and other equipment. The operator picks from them inside a step. They are not selected on the batch start or edit screen.',
 d.equipment.map((g,i)=>beIsRx(g)?'':row(g,i,'eq')).join('')+d.lists.map((g,i)=>row(g,i,'ls')).join('')+`<button class="btn secondary sm" onclick="BM.data.equipment.push({name:'',items:[]});bmDraw()">+ Add list</button>`)}
/* ---- steps */
function beQty(s){const out=[];(s.text||'').replace(/\{qty(?::([^}]*))?\}/g,(m,a)=>{const mm=/^\s*([\d.]+)\s*-\s*([\d.]+)\s*(.*)$/.exec(a||'');out.push({m,lo:mm?mm[1]:'',hi:mm?mm[2]:'',u:mm?mm[3]:(a||'').trim()})});return out}
function beQtySet(i,q,k,v){const s=BM.data.steps[i],a=beQty(s)[q];if(!a)return;const o=Object.assign({},a,{[k]:v});const nm='{qty:'+(o.lo!==''&&o.hi!==''?o.lo+'-'+o.hi+' ':'')+(o.u||'kg')+'}';let n=-1;s.text=s.text.replace(/\{qty(?::([^}]*))?\}/g,m=>(++n===q)?nm:m);bmDraw()}
function beTa(i){return document.getElementById('beta'+i)}
function beRec(i){const t=beTa(i);(BE.hist[i]=BE.hist[i]||{u:[],r:[]}).u.push(t.value);BE.hist[i].r=[]}
function beUp(i,v){BM.data.steps[i].text=v;const pv=document.getElementById('bepv'+i);if(pv)pv.innerHTML=bePlain(v)}
function beFmt(i,k){const t=beTa(i);if(!t)return;beRec(i);const s=t.selectionStart,e=t.selectionEnd,v=t.value,sel=v.slice(s,e);
 if(k==='undo'||k==='redo'){const h=BE.hist[i];if(!h)return;const from=k==='undo'?h.u:h.r,to=k==='undo'?h.r:h.u;from.pop();if(!from.length&&k==='undo'){}const x=from.pop();if(x==null)return;to.push(t.value);t.value=x;beUp(i,x);return}
 const w={bold:['**','**'],italic:['*','*'],underline:['__','__']}[k];let nv=v;
 if(w)nv=v.slice(0,s)+w[0]+sel+w[1]+v.slice(e);else{const a=v.lastIndexOf('\n',s-1)+1;const pre=k==='bullet'?'- ':k==='number'?'1. ':'  ';nv=v.slice(0,a)+pre+v.slice(a)}
 t.value=nv;beUp(i,nv)}
function beIns(i,tok){const t=beTa(i);beRec(i);const s=t.selectionStart??t.value.length;t.value=t.value.slice(0,s)+tok+t.value.slice(t.selectionEnd??s);beUp(i,t.value);bmDraw()}
function beStepSet(i,k,v){const s=BM.data.steps[i];
 if(k==='timeMode'){if(v==='datetime')delete s.timing;else s.timing=v==='none'?'none':v==='date'?'date':'time'}
 else if(k==='sign'){delete s.signMode;delete s.ins;if(v==='op')s.signMode='op';else if(v==='none')s.ins=true}
 else if(k==='after'){if(v)s._aid=v;else delete s._aid}
 else if(k==='optional'){if(v)s.cond=true;else delete s.cond}
 else if(k==='arReq'){if(v)s.arReq=true;else delete s.arReq}
 else if(k==='sample'){s.kind=v?'sample':'text'}
 else if(k==='table'){(BM.data.tables||[]).forEach(t=>{if(t._aid===s._id)delete t._aid});if(v!==''){const t=BM.data.tables[+v];if(t)t._aid=s._id}}
 bmDraw()}
function beMove(i,d){const a=BM.data.steps,j=i+d;if(j<0||j>=a.length)return;const x=a[i],y=a[j];if(x.sec!==y.sec){x.sec=y.sec}else{a[i]=y;a[j]=x}bmDraw()}
function beCopy(i){const c=JSON.parse(JSON.stringify(BM.data.steps[i]));c._id='s'+Date.now().toString(36);delete c._aid;c.fields=(c.fields||[]).filter(f=>f.auto);BM.data.steps.splice(i+1,0,c);bmDraw()}
function beDel(i){if(!confirm('Remove this step?'))return;const id=BM.data.steps[i]._id;BM.data.steps.splice(i,1);BM.data.steps.forEach(s=>{if(s._aid===id)delete s._aid});(BM.data.tables||[]).forEach(t=>{if(t._aid===id)delete t._aid});bmDraw()}
function beAddStep(k){const a=BM.data.steps;let at=a.length;for(let i=a.length-1;i>=0;i--){if(a[i].sec<=k){at=i+1;break}if(i===0)at=0}a.splice(at,0,{_id:'s'+Date.now().toString(36),text:'',note:'',kind:'text',fields:[],sec:k});bmDraw()}
function beAddSec(){BM.data.sections.push({name:'New section'});bmDraw()}
function beDelSec(k){if(BM.data.sections.length<2)return alert('At least one section is needed.');if(!confirm('Remove this section and all its steps?'))return;const d=BM.data;d.steps=d.steps.filter(s=>s.sec!==k);d.steps.forEach(s=>{if(s.sec>k)s.sec--});d.sections.splice(k,1);bmDraw()}
function beStep(s,i,labels){const tm=s.timing==='none'?'none':s.timing==='date'?'date':s.timing==='time'?'time':s.timing==='at'?'datetime':'datetime';const lst=(BM.data.equipment||[]).filter(g=>!beIsRx(g)).map(g=>({name:g.name,options:g.items})).concat(BM.data.lists||[]);
 const sg=s.ins?'none':s.signMode==='op'?'op':'both';const tb=BM.data.tables||[];const tcur=tb.findIndex(t=>t._aid===s._id);
 const q=beQty(s);
 return`<div class="aestep"><div class="aetop"><b>${s.ins?'•':beNoOf(i)+'.'}</b><div style="flex:1;min-width:0">
 <div class="aetool">${[['bold','<b>B</b>'],['italic','<i>I</i>'],['underline','<u>U</u>'],['number','1) List'],['bullet','• List'],['tab','Tab'],['undo','Undo'],['redo','Redo']].map(x=>`<button type="button" class="btn secondary sm" onclick="beFmt(${i},'${x[0]}')">${x[1]}</button>`).join('')}</div>
 <textarea id="beta${i}" data-p="steps.${i}.text" rows="3" placeholder="Write step instruction..." oninput="beUp(${i},this.value)" onchange="bmDraw()">${esc(s.text||'')}</textarea>
 <div class="sub aepv">Preview: <span id="bepv${i}">${bePlain(s.text||'')}</span></div></div><button class="btn secondary sm danger" onclick="beDel(${i})">✕</button></div>
 ${q.length?`<div class="aelim"><span>Limit:</span>${q.map((a,k)=>`<label>Quantity ${q.length>1?k+1:''} min <input type="number" step="any" style="width:80px" value="${a.lo}" onchange="beQtySet(${i},${k},'lo',this.value)"></label><label>max <input type="number" step="any" style="width:80px" value="${a.hi}" onchange="beQtySet(${i},${k},'hi',this.value)"></label><label>unit <input style="width:60px" value="${esc(a.u)}" onchange="beQtySet(${i},${k},'u',this.value)"></label>`).join('')}</div>`:''}
 <div class="aelim"><span>Step setup:</span>
 <label>Time: <select onchange="beStepSet(${i},'timeMode',this.value)">${[['datetime','Full date & time'],['date','Date only'],['time','Time only'],['none','No date/time']].map(o=>`<option value="${o[0]}" ${tm===o[0]?'selected':''}>${o[1]}</option>`).join('')}</select></label>
 <label>After step: <select onchange="beStepSet(${i},'after',this.value)"><option value="">No dependency</option>${labels.filter(l=>l[0]!==s._id).map(l=>`<option value="${l[0]}" ${s._aid===l[0]?'selected':''}>${esc(l[1])}</option>`).join('')}</select></label>
 <label><input type="checkbox" ${s.cond?'checked':''} onchange="beStepSet(${i},'optional',this.checked)"> Optional step</label>
 <button class="btn secondary sm" onclick="beMove(${i},-1)">↑ Move</button><button class="btn secondary sm" onclick="beMove(${i},1)">↓ Move</button><button class="btn secondary sm" onclick="beCopy(${i})">Copy step</button></div>
 <div class="aelim"><span>Insert:</span><button type="button" class="chip" onclick="beIns(${i},'{reactor}')">+ Reactor</button><button type="button" class="chip" onclick="beIns(${i},'{qty:kg}')">+ Quantity</button><button type="button" class="chip" onclick="smIns(${i},'choice')">+ Dropdown</button><button type="button" class="chip" onclick="smIns(${i},'sum')">+ Sum of QC results</button>${lst.filter(l=>l.name&&(l.options||[]).length).map(l=>`<button type="button" class="chip" onclick="beIns(${i},'{choice:${esc(l.options.join('|'))}}')">+ ${esc(l.name)}</button>`).join('')}
 <label><input type="checkbox" ${s.arReq?'checked':''} onchange="beStepSet(${i},'arReq',this.checked)"> A.R. no.</label>
 <label><input type="checkbox" ${s.kind==='sample'?'checked':''} onchange="beStepSet(${i},'sample',this.checked)"> Send sample to QC button</label>
 <label>Sign: <select onchange="beStepSet(${i},'sign',this.value)">${[['both','Operator + Supervisor'],['op','Operator only'],['none','No sign (instruction only)']].map(o=>`<option value="${o[0]}" ${sg===o[0]?'selected':''}>${o[1]}</option>`).join('')}</select></label>
 <label>Table: <select onchange="beStepSet(${i},'table',this.value)"><option value="">None</option>${tb.map((t,k)=>`<option value="${k}" ${tcur===k?'selected':''}>${esc(t.name)}</option>`).join('')}</select></label></div></div>`}
function beSteps(d){const labels=beStepLabels();return d.sections.map((sc,k)=>`<div class="aebox"><div class="aebh"><input class="aesn" value="${esc(sc.name)}" placeholder="Section name" oninput="BM.data.sections[${k}].name=this.value"><button class="btn secondary sm danger" onclick="beDelSec(${k})">Remove</button></div>
 ${d.steps.map((s,i)=>s.sec===k?beStep(s,i,labels):'').join('')}<button class="btn secondary sm" onclick="beAddStep(${k})">+ Add step</button></div>`).join('')+`<button class="btn secondary" onclick="beAddSec()">+ Add section</button>`}
/* ---- legacy cards re-used: BOM, tables, limits, breakdown / deviation, signature slots */
function beLegacy(){const keep=BM.data;const saved=$('bmrBody');const tmp=document.createElement('div');tmp.id='bmrBodyTmp';tmp.style.display='none';document.body.appendChild(tmp);
 const real=$('bmrBody');real.id='bmrBodyReal';tmp.id='bmrBody';try{_bmDrawOld()}catch(e){console.error(e)}
 const out={};[...tmp.querySelectorAll('details.panel')].forEach(dt=>{const t=(dt.querySelector('summary')||{}).textContent||'';const m=/^(\d) ·/.exec(t);if(m)out[m[1]]=(out[m[1]]||'')+(m[1]==='6'?'<b>'+esc(t.replace(/^\d · /,''))+'</b>':'')+[...dt.children].slice(1).map(x=>x.outerHTML).join('')});
 tmp.remove();real.id='bmrBody';return out}
function beBom(h){return beBox('BOM Material Master','Configure each material once. Link it to the batch-form input; the operator quantity is recorded in the step that uses it.',h||'')}
function beTables(h){return beBox('Catalyst &amp; process log tables','Reference tables print as fixed text; log tables are filled by the operator. Choose where a table appears with the “Table” list on a step.',h||'')}
function beLimits(h){return beBox('Process limits, QC sampling and constants','',h||'')}
function beDev(h){return beBox('Breakdown &amp; Deviation Management','Deviation history is recorded in the batch record.',h||'')}
function beSigs(){return beBox('Final sign-off slots','Which role signs each final slot. Step signatures are Operator + Supervisor (change a step to Operator only in its Step setup). Final order: Production Manager, then QA.',bmSlots('signatures'))}
function beRev(d){return beBox('BMR Revision &amp; Version Control','',`<div class="aegrid"><label>BMR number ${beTxt('header.bmrNo')}</label><label>Revision number ${beTxt('header.revision')}</label><label>Title ${beTxt('header.title')}</label><label>Product name ${beTxt('header.product')}</label><label>Format / document no. ${beTxt('header.formatNo')}</label><label>Effective date ${beTxt('header.effective')}</label></div><div class="sub">The change description is asked when you press Save &amp; apply and is stored with the version, the signer and the time.</div>`)}
function bePreview(d){const rows=[];d.sections.forEach((sc,k)=>{rows.push(`<tr class="f1ph"><td colspan="4">${esc(sc.name)}</td></tr>`);d.steps.forEach((s,i)=>{if(s.sec!==k)return;const tm={none:'No date/time',date:'Date',time:'Time',at:'Date & time'}[s.timing]||'From – To';const sg=s.ins?'Instruction only':s.signMode==='op'?'Operator':'Operator + Supervisor';rows.push(`<tr class="${s.ins?'f1ins':''}"><td>${s.ins?'':beNoOf(i)}</td><td class="l">${bePlain(s.text)}</td><td>${s.ins?'—':tm}</td><td>${sg}</td></tr>`)})});
 return beBox('Preview BMR','Review instructions, section order, time requirements and sign modes before saving.',BE.prev?`<div class="tw"><table class="f1t"><thead><tr><th>No.</th><th class="l">BMR instruction</th><th>Time</th><th>Sign</th></tr></thead><tbody>${rows.join('')}</tbody></table></div>`:'','<button class="btn secondary sm" onclick="BE.prev=!BE.prev;bmDraw()">'+(BE.prev?'Hide preview':'Preview complete BMR')+'</button>')}
const _bmDrawOld=bmDraw;
bmDraw=function(){const d=BM.data;if(!d)return;if(!d._ready){bePrep(d);d._ready=1}
 const keep={t:window.scrollY};let L={};try{L=beLegacy()}catch(e){console.error(e)}
 const h=beHead()+beStart(d)+beYield(d)+beChecklist(d)+beLists(d)+beSteps(d)+beBom(L['3'])+beTables(L['5'])+beLimits(L['6'])+beDev(L['7'])+beSigs()+beRev(d)+bePreview(d)+
 `<div class="actions aeact"><button class="btn secondary" onclick="bmLoad(BM.proc)">Cancel</button><button class="btn" onclick="bmSave()">Save &amp; apply</button></div>`;
 $('bmrBody').innerHTML=h;window.scrollTo(0,keep.t)};
