/* F20: the Samples page (own menu item): send a sample to QC and follow every sample of every process, Column and Flaker. */
Object.keys(PAGES).forEach(r=>{if(!PAGES[r].includes('samples')){const i=PAGES[r].indexOf('dashboard');PAGES[r].splice(i<0?0:i+1,0,'samples')}});
let SMF={proc:'',status:'',q:''};
const SM_AREA_CACHE={};
const smProcOf=s=>s.area||procOf(s.no);
const smAreaAllowed=area=>!(ME&&ME.role==='operator'&&Array.isArray(ME.procs)&&ME.procs.length&&!ME.procs.includes(area));
async function smAreaData(area,force=false){
 if(!force&&SM_AREA_CACHE[area])return SM_AREA_CACHE[area];
 try{SM_AREA_CACHE[area]=await api('GET','/api/area/data?area='+encodeURIComponent(area))}
 catch(e){SM_AREA_CACHE[area]={error:e.message}}
 return SM_AREA_CACHE[area]
}
function smAreaOptions(area,d){
 if(!d||d.error)return[];
 if(area==='Column')return(d.columns||[]).filter(x=>x.active&&x.active_batch).map(x=>({name:x.name,detail:x.active_batch.batch_no||x.active_batch.batchNo||''}));
 return(d.grades||[]).filter(x=>x.active&&(d.batchNow||{})[x.name]).map(x=>({name:x.name,detail:d.batchNow[x.name]}))
}
async function renderSampleSendForm(force=false){
 const source=$('smSource');if(!source)return;
 const area=source.value,procField=$('smProcField'),batchField=$('smBatchField'),equipField=$('smAreaEquipField'),btn=$('smSendBtn'),hint=$('smSendHint');
 if(procField)procField.classList.toggle('hidden',area!=='process');
 batchField.classList.toggle('hidden',area!=='process');
 equipField.classList.toggle('hidden',area==='process');
 if(area==='process'){btn.disabled=!$('smBatch').value;hint.textContent='Active reactor batches only.';return}
 $('smAreaEquipLabel').textContent=area==='Column'?'Active Column (running batch)':'Active Flaker grade';
 $('smAreaEquip').innerHTML='<option value="">Loading eligible equipment…</option>';
 const d=await smAreaData(area,force),items=smAreaOptions(area,d);
 if(source.value!==area)return;
 $('smAreaEquip').innerHTML='<option value="">Select '+(area==='Column'?'Column':'Flaker grade')+'</option>'+items.map(x=>'<option value="'+esc(x.name)+'">'+esc(x.name)+(x.detail?' · '+esc(x.detail):'')+'</option>').join('');
 btn.disabled=!items.length||!$('smAreaEquip').value;
 $('smAreaEquip').onchange=()=>{btn.disabled=!$('smAreaEquip').value};
 hint.textContent=d&&d.error?d.error:items.length?'Only active and eligible equipment is listed.':'No eligible '+(area==='Column'?'running Column':'active Flaker grade')+' is available.';
 const opt=source.querySelector('option[value="'+area+'"]');if(opt&&d&&d.error)opt.disabled=true;
}
const smProcessSend=window.sendSample;
window.sendSample=async function(){
 const area=$('smSource')&&$('smSource').value||'process';
 if(area==='process')return smProcessSend();
 if(!dtOk(['smAt']))return;
 const sentAt=getDT('smAt')||nowLocal();
 if(sentAt>nowLocal())return alert('Sample sent time cannot be in the future.');
 const equip=$('smAreaEquip').value;
 const d=await smAreaData(area,true),items=smAreaOptions(area,d);
 if(!items.some(x=>x.name===equip)){await renderSampleSendForm();return alert('That '+(area==='Column'?'Column':'Flaker grade')+' is no longer eligible. Refresh the selection.')}
 try{
  await api('POST','/api/area/samples',{area:area,equip:equip,sentAt:sentAt,remark:$('smRemark').value});
  await loadState();$('smAt').value='';$('smRemark').value='';SM_AREA_CACHE[area]=null;
  await renderSampleSendForm(true);alert('Sample recorded as sent to QC.');refreshAll()
 }catch(e){alert(e.message)}
};
function openSampleCard(id){
 const s=(DB.samples||[]).find(x=>x.id===id);if(!s)return alert('Sample record is not available. Refresh the Samples page.');
 const status=s.status||'Pending',final=status==='Approved'||status==='Rejected';
 const steps=[
  {label:'Sent',done:!!s.sentAt,at:s.sentAt},
  {label:'Received',done:!!s.receivedAt,at:s.receivedAt},
  {label:'Result entered',done:!!s.enteredAt,at:s.enteredAt},
  {label:status==='Rejected'?'Rejected':status==='Approved'?'Approved':'QC approval',done:final,at:s.decidedAt}
 ];
 const stepHtml=steps.map((x,i)=>'<div style="flex:1;min-width:105px;border-top:4px solid '+(x.done?'#067647':'#d0d5dd')+';padding:8px 8px 4px"><b>'+esc(x.label)+'</b><div class="sub">'+(x.at?esc(fmt(x.at)):(i===steps.findIndex(z=>!z.done)?'Current step':'Pending'))+'</div></div>').join('');
 const source=s.area||s.process||procOf(s.no);
 const rows=[
  ['Sample number',s.sampleNo||('#'+s.id)],['A.R. number',s.ar||'Waiting for QC receipt'],
  ['Source',source],['Equipment',s.equip||'—'],['Batch / log',s.no||'—'],
  ['Status',status],['Sent by',s.sentBy||'—'],['Sent at',s.sentAt?fmt(s.sentAt):'—'],
  ['Received by',s.receivedBy||'—'],['Received at',s.receivedAt?fmt(s.receivedAt):'—'],
  ['Result entered by',s.enteredBy||'—'],['Result entered at',s.enteredAt?fmt(s.enteredAt):'—'],
  ['Decision by',s.decidedBy||'—'],['Decision at',s.decidedAt?fmt(s.decidedAt):'—']
 ];
 const detailRows=rows.map(x=>'<tr><th style="text-align:left">'+esc(x[0])+'</th><td>'+esc(x[1])+'</td></tr>').join('');
 const comps=Object.keys(s.comps||{}).filter(k=>s.comps[k]!=null).map(k=>'<tr><td>'+esc(k)+'</td><td>'+esc(s.comps[k])+' %</td></tr>').join('');
 const result='<h4>QC result</h4>'+(comps?'<div class="tw"><table><thead><tr><th>Component</th><th>Result</th></tr></thead><tbody>'+comps+'</tbody></table></div>':'<div class="sub">No QC result entered yet.</div>')+
  '<div class="sub" style="margin-top:8px">Total: <b>'+esc(s.total==null?'—':s.total+' %')+'</b> · Specification: <b>'+esc(s.meets===true?'Within limits':s.meets===false?'OUT OF LIMITS':'Not assessed')+'</b></div>';
 const remarks='<div class="panel"><b>Remarks</b><p>'+esc(s.sentRemark||'No sending remark.')+'</p><p>'+esc(s.resultRemark||s.remarks||'No QC remark.')+'</p>'+(s.comment?'<p><b>Decision comment:</b> '+esc(s.comment)+'</p>':'')+'</div>';
 openModal('<h3>Sample '+esc(s.sampleNo||('#'+s.id))+'</h3><div class="sub">Click-through sample record · '+esc(status)+'</div>'+
  '<div style="display:flex;gap:8px;overflow-x:auto;margin:14px 0 18px">'+stepHtml+'</div>'+
  '<div class="tw"><table><tbody>'+detailRows+'</tbody></table></div>'+result+remarks+
  '<div class="actions"><button class="btn secondary" onclick="sampleHistory('+s.id+')">Changes / history</button><button class="btn secondary" onclick="closeModal()">Close</button></div>');
}
function renderSamples(){const host=$('smList');if(!host)return;
 const procs=DB.procs.concat(DB.allAreas||[]),sts=['Sent','Received','Pending Approval','Approved','Rejected'];
 const pp=$('samplePanel');pp.style.display=isR(PROD)?'':'none';
 if(isR(PROD)&&!$('smProc')){const f=document.createElement('div');f.id='smProcField';f.className='field';f.innerHTML='<label>Process</label><select id="smProc"></select>';pp.querySelector('.formgrid').insertBefore(f,pp.querySelector('.formgrid').firstChild);$('smProc').onchange=()=>{PROC=$('smProc').value;fillSelects()}}
 if($('smProc')){$('smProc').innerHTML=DB.procs.map(p=>'<option '+(p===PROC?'selected':'')+'>'+esc(p)+'</option>').join('')}
 if($('smSource')&&!$('smSource').dataset.w){$('smSource').dataset.w='1';$('smSource').onchange=()=>renderSampleSendForm(true);$('smBatch').onchange=()=>renderSampleSendForm()}
 if($('smSource'))['Column','Flaker'].forEach(a=>{const o=$('smSource').querySelector('option[value="'+a+'"]');if(o)o.disabled=!smAreaAllowed(a)})
 renderSampleSendForm();
 const fl=$('smFilters');if(!fl.dataset.b){fl.dataset.b='1';fl.innerHTML=`<div class="field"><label>Process / area</label><select id="smFP"></select></div><div class="field"><label>Status</label><select id="smFS"><option value="">All</option>${sts.map(x=>`<option>${x}</option>`).join('')}</select></div><div class="field"><label>Search</label><input id="smFQ" placeholder="Batch / Sample no. / A.R. / remark…" autocomplete="off"></div>`;
  $('smFP').onchange=()=>{SMF.proc=$('smFP').value;renderSamples()};$('smFS').onchange=()=>{SMF.status=$('smFS').value;renderSamples()};$('smFQ').oninput=()=>{SMF.q=$('smFQ').value;renderSamples()}}
 $('smFP').innerHTML='<option value="">All</option>'+procs.map(p=>`<option ${p===SMF.proc?'selected':''}>${esc(p)}</option>`).join('');
 const q=SMF.q.trim().toLowerCase();
 const rows=(DB.samples||[]).filter(s=>(!SMF.proc||smProcOf(s)===SMF.proc)&&(!SMF.status||s.status===SMF.status)&&(!q||[s.no,s.sampleNo,s.ar,s.sentRemark,s.remarks,s.equip,s.sentBy].join(' ').toLowerCase().includes(q))).sort((a,b)=>String(b.sentAt).localeCompare(String(a.sentAt)));
 $('smCount').textContent=rows.length+' sample'+(rows.length===1?'':'s');
 const pill=s=>`<span class="pill ${s.status==='Approved'?'g':s.status==='Rejected'?'r':s.status==='Pending Approval'?'b':''}">${esc(s.status)}</span>`;
 host.innerHTML=rows.length?`<table><thead><tr><th>Sent</th><th>Process</th><th>Batch / log</th><th>Sample no.</th><th>A.R. no.</th><th>Status</th><th>Result</th><th class="l">Remark</th><th>Sent by</th></tr></thead><tbody>${rows.slice(0,300).map(s=>`<tr><td>${esc(fmt(s.sentAt))}</td><td>${esc(smProcOf(s))}</td><td>${esc(s.no)}${s.equip?' <small>'+esc(s.equip)+'</small>':''}</td><td><button type="button" data-sample-id="${s.id}" style="border:0;background:none;color:var(--accent);text-decoration:underline;cursor:pointer;padding:0" onclick="openSampleCard(${s.id})">${esc(s.sampleNo||('#'+s.id))}</button></td><td>${s.ar?'<button type="button" style="border:0;background:none;color:var(--accent);text-decoration:underline;cursor:pointer;padding:0" onclick="openSampleCard('+s.id+')">'+esc(s.ar)+'</button>':'<span class="sub">waiting for QC</span>'}</td><td>${pill(s)}</td><td>${s.status==='Approved'||s.status==='Pending Approval'?(s.meets===false?'<span class="pill r">Out of limits</span>':s.meets===true?'<span class="pill g">Meets</span>':(s.total!=null?'Total '+esc(s.total)+' %':'–')):'–'}</td><td class="l">${esc(s.sentRemark||s.remarks||'')}</td><td>${esc(s.sentBy||'')}</td></tr>`).join('')}</tbody></table>`:'<div class="sub">No samples match.</div>'}
(function(){const rp=refreshAll;refreshAll=function(){const r=rp.apply(this,arguments);if(currentPage==='samples')renderSamples();return r};
 const ps=renderProcTabs;renderProcTabs=function(){const r=ps.apply(this,arguments);const el=$('procTabs');if(el&&currentPage==='samples')el.style.display='none';return r};
 const sp=showPage;showPage=function(p){const r=sp.apply(this,arguments);if(p==='samples'){$('pageTitle').textContent='Samples'}return r}})();
