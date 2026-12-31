/* F20: the Samples page (own menu item): send a sample to QC and follow every sample of every process, Column and Flaker. */
Object.keys(PAGES).forEach(r=>{if(!PAGES[r].includes('samples')){const i=PAGES[r].indexOf('dashboard');PAGES[r].splice(i<0?0:i+1,0,'samples')}});
let SMF={proc:'',status:'',q:''};
const SM_AREA_CACHE={};
const smProcOf=s=>s.area||procOf(s.no);
const smAreaAllowed=area=>!Array.isArray(DB.areas)||DB.areas.includes(area);
async function smAreaData(area,force=false){
 if(!force&&SM_AREA_CACHE[area])return SM_AREA_CACHE[area];
 try{SM_AREA_CACHE[area]=await api('GET','/api/area/data?area='+encodeURIComponent(area))}
 catch(e){SM_AREA_CACHE[area]={error:e.message}}
 return SM_AREA_CACHE[area]
}
function smAreaOptions(area,d){
 if(!d||d.error)return[];
 if(area==='Column')return(d.columns||[]).filter(x=>x.active&&x.active_batch).map(x=>({name:x.name,detail:x.active_batch.batch_no||x.active_batch.batchNo||'',product:x.active_batch.product||''}));
 return(d.grades||[]).filter(x=>x.active&&(d.batchNow||{})[x.name]).map(x=>({name:x.name,detail:d.batchNow[x.name],product:x.name}));
}
let SM_OPTIONS={};
async function smOptions(source,batchNo,force=false){
 const key=source+'|'+(batchNo||'');
 if(force)delete SM_OPTIONS[key];
 if(SM_OPTIONS[key])return SM_OPTIONS[key];
 const url='/api/samples/options?source='+encodeURIComponent(source)+(batchNo?'&batchNo='+encodeURIComponent(batchNo):'');
 try{SM_OPTIONS[key]=await api('GET',url)}catch(e){SM_OPTIONS[key]={error:e.message}}
 return SM_OPTIONS[key];
}
function smDrawTestChecks(opt){
 const box=$('smTestChecks');if(!box)return;
 const rows=[];
 (opt.components||[]).forEach(x=>rows.push({name:x.name,kind:'component',unit:'%'}));
 (opt.extraTests||[]).forEach(x=>rows.push({name:x.name,kind:'extra',unit:x.unit||''}));
 box.innerHTML=rows.map(x=>'<label style="display:flex;gap:7px;align-items:center;border:1px solid var(--line);border-radius:8px;padding:7px"><input type="checkbox" class="smTestCheck" data-kind="'+x.kind+'" value="'+esc(x.name)+'" '+(/^gc(\s|$)/i.test(x.name)?'checked':'')+'><span>'+esc(x.name)+(x.unit?' <small class="sub">('+esc(x.unit)+')</small>':'')+'</span></label>').join('')||'<span class="sub">No active Master QC components or Extra tests are configured.</span>';
}
async function renderSampleSendForm(force=false){
 const source=$('smSource');if(!source)return;
 const area=source.value,procField=$('smProcField'),batchField=$('smBatchField'),equipField=$('smAreaEquipField'),btn=$('smSendBtn'),hint=$('smSendHint');
 const process=area==='process',tank=area==='Tank',other=area==='Other',column=area==='Column',flaker=area==='Flaker';
 if(procField)procField.classList.toggle('hidden',!process);
 batchField.classList.toggle('hidden',!process);
 equipField.classList.toggle('hidden',!(column||flaker||tank));
 $('smAreaProcessField').classList.toggle('hidden',!column);
 $('smOtherBatchField').classList.toggle('hidden',!other);
 $('smProductField').classList.add('hidden');
 $('smSampleTypeField').classList.toggle('hidden',false);
 $('smTestField').classList.toggle('hidden',!(tank||other));
 $('smSampleType').classList.toggle('hidden',!(process||column));
 $('smSampleTypeText').classList.toggle('hidden',process||column);
 $('smSampleType').innerHTML='<option value="">Select sample type</option>';
 $('smSampleTypeText').value='';
 $('smProduct').value='';$('smBatchDisplay').value='';$('smBatchDisplayField').classList.add('hidden');
 if(process){
  const no=$('smBatch').value;
  const opt=await smOptions('Reactor',no,force);
  $('smSampleType').innerHTML='<option value="">Select BMR sampling step</option>'+(opt.sampleTypes||[]).map(x=>'<option value="'+x.step+'">'+esc(x.label)+'</option>').join('');
  $('smProduct').value=(DB.batches||[]).find(x=>x.no===no)?.product||'';
  $('smProductField').classList.toggle('hidden',!$('smProduct').value);
  $('smSampleTypeField').classList.toggle('hidden',false);
  btn.disabled=!no||!(opt.sampleTypes||[]).length;
  hint.textContent=opt.error||(!no?'Select an active reactor batch.':(opt.sampleTypes||[]).length?'Sample type is taken from the selected batch BMR.':'No sampling instruction is defined in this batch BMR.');
  return;
 }
 if(column||flaker){
  $('smAreaEquipLabel').textContent=column?'Active Column':'Active Flaker grade';
  $('smAreaEquip').innerHTML='<option value="">Loading…</option>';
  const d=await smAreaData(area,force),items=smAreaOptions(area,d);
  if(source.value!==area)return;
  $('smAreaEquip').innerHTML='<option value="">Select '+(column?'Column':'Flaker grade')+'</option>'+items.map(x=>'<option value="'+esc(x.name)+'">'+esc(x.name)+(x.detail?' · '+esc(x.detail):'')+'</option>').join('');
  $('smAreaEquip').onchange=()=>{
   const x=items.find(z=>z.name===$('smAreaEquip').value);
   $('smProduct').value=x?x.product:'';
   $('smProductField').classList.toggle('hidden',!$('smProduct').value);
   $('smBatchDisplay').value=x?x.detail:'';
   $('smBatchDisplayField').classList.toggle('hidden',!x||tank);
   btn.disabled=!x;
  };
  $('smSampleType').classList.toggle('hidden',!column);
  $('smSampleTypeText').classList.toggle('hidden',column);
  if(column)$('smSampleType').innerHTML='<option value="">Select sample type</option>'+['Top','Feed','Reflux','Bottom'].map(x=>'<option>'+x+'</option>').join('');
  hint.textContent=d&&d.error?d.error:items.length?'Only active eligible equipment is listed.':('No eligible '+(column?'running Column':'active Flaker grade')+' is available.');
  btn.disabled=!items.length;
  return;
 }
 const opt=await smOptions(area,'',force);
 if(source.value!==area)return;
 if(tank){
  $('smAreaEquipLabel').textContent='Tank';
  $('smAreaEquip').innerHTML='<option value="">Select Tank</option>'+(opt.tanks||[]).map(x=>'<option value="'+esc(x.id)+'" data-product="'+esc(x.product)+'">'+esc(x.name)+' · '+esc(x.id)+'</option>').join('');
  $('smAreaEquip').onchange=()=>{const x=(opt.tanks||[]).find(z=>z.id===$('smAreaEquip').value);$('smProduct').value=x?x.product:'';$('smProductField').classList.toggle('hidden',!$('smProduct').value);$('smBatchDisplay').value='';$('smBatchDisplayField').classList.add('hidden');btn.disabled=!x};
  hint.textContent=opt.error||'Tank product is linked to the Material selected in Equipment Master.';
 }else{
  $('smAreaEquipField').classList.add('hidden');
  hint.textContent=opt.error||'Enter the batch number and sample type manually.';
 }
 smDrawTestChecks(opt);
 btn.disabled=!!opt.error;
}
window.sendSample=async function(){
 const source=$('smSource').value,at=getDT('smAt')||nowLocal();
 if(!dtOk(['smAt']))return;
 if(at>nowLocal())return alert('Sample date and time cannot be in the future.');
 const remark=$('smRemark').value,sampleType=(source==='process'||source==='Column')?$('smSampleType').value:$('smSampleTypeText').value.trim();
 if(!sampleType)return alert('Select or enter the sample type.');
 try{
  if(source==='process'){
   const no=$('smBatch').value;if(!no)return alert('Select an active reactor batch.');
   const step=Number(sampleType),opt=await smOptions('Reactor',no),chosen=(opt.sampleTypes||[]).find(x=>x.step===step);
   if(!chosen)return alert('Select a sampling step from the batch BMR.');
   await api('POST','/api/batches/'+encodeURIComponent(no)+'/samples',{sentAt:at,remark:remark,step:step,sampleType:chosen.label});
  }else if(source==='Column'||source==='Flaker'){
   const equip=$('smAreaEquip').value;if(!equip)return alert('Select equipment.');
   await api('POST','/api/area/samples',{area:source,equip:equip,sentAt:at,remark:remark,sampleType:sampleType,process:source==='Column'?$('smAreaProcess').value:''});
  }else{
   const components=[...document.querySelectorAll('.smTestCheck[data-kind="component"]:checked')].map(x=>x.value);
   const extraTests=[...document.querySelectorAll('.smTestCheck[data-kind="extra"]:checked')].map(x=>x.value);
   if(!components.length)return alert('Select at least one QC component.');
   const body={source:source,sentAt:at,remark:remark,sampleType:sampleType,components:components,extraTests:extraTests};
   if(source==='Tank'){if(!$('smAreaEquip').value)return alert('Select a Tank.');body.equipmentId=$('smAreaEquip').value}
   else{body.batchNo=$('smOtherBatch').value.trim();if(!body.batchNo)return alert('Enter the batch number.')}
   await api('POST','/api/samples/send',body);
  }
  await loadState();$('smAt').value='';$('smRemark').value='';$('smOtherBatch').value='';$('smSampleTypeText').value='';
  SM_AREA_CACHE.Column=null;SM_AREA_CACHE.Flaker=null;SM_OPTIONS={};
  await renderSampleSendForm(true);alert('Sample recorded as sent to QC.');refreshAll();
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
  ['Source',s.source||source],['Equipment',s.equip||'—'],['Product',s.productName||'—'],['Sample type',s.sampleType||'—'],['Process',s.sampleProcess||'—'],['Batch / log',s.no||'—'],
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
 const procs=[...new Set(DB.procs.concat(DB.allAreas||[],['Tank','Other']))],sts=['Sent','Received','Pending Approval','Approved','Rejected'];
 const pp=$('samplePanel');pp.style.display=isR(PROD)?'':'none';
 if(isR(PROD)&&!$('smProc')){const f=document.createElement('div');f.id='smProcField';f.className='field';f.innerHTML='<label>Process</label><select id="smProc"></select>';const sourceField=$('smSource').parentElement;sourceField.parentNode.insertBefore(f,sourceField.nextSibling);$('smProc').onchange=()=>{PROC=$('smProc').value;fillSelects();renderSampleSendForm(true)}}
 if($('smProc')){$('smProc').innerHTML=DB.procs.map(p=>'<option '+(p===PROC?'selected':'')+'>'+esc(p)+'</option>').join('')}
 if($('smSource')&&!$('smSource').dataset.w){$('smSource').dataset.w='1';$('smSource').onchange=()=>renderSampleSendForm(true);$('smBatch').onchange=()=>renderSampleSendForm(true)}
 if($('smSource'))['Column','Flaker'].forEach(a=>{const o=$('smSource').querySelector('option[value="'+a+'"]');if(o)o.disabled=!smAreaAllowed(a)})
 if($('smAt')&&!getDT('smAt'))$('smAt').value=dtToText(nowLocal(),true)
 renderSampleSendForm();
 const fl=$('smFilters');if(!fl.dataset.b){fl.dataset.b='1';fl.innerHTML=`<div class="field"><label>Process / area</label><select id="smFP"></select></div><div class="field"><label>Status</label><select id="smFS"><option value="">All</option>${sts.map(x=>`<option>${x}</option>`).join('')}</select></div><div class="field"><label>Search</label><input id="smFQ" placeholder="Batch / Sample no. / A.R. / remark…" autocomplete="off"></div>`;
  $('smFP').onchange=()=>{SMF.proc=$('smFP').value;renderSamples()};$('smFS').onchange=()=>{SMF.status=$('smFS').value;renderSamples()};$('smFQ').oninput=()=>{SMF.q=$('smFQ').value;renderSamples()}}
 $('smFP').innerHTML='<option value="">All</option>'+procs.map(p=>`<option ${p===SMF.proc?'selected':''}>${esc(p)}</option>`).join('');
 const q=SMF.q.trim().toLowerCase();
 const rows=(DB.samples||[]).filter(s=>(!SMF.proc||smProcOf(s)===SMF.proc)&&(!SMF.status||s.status===SMF.status)&&(!q||[s.no,s.sampleNo,s.ar,s.sentRemark,s.remarks,s.equip,s.sentBy,s.sampleType,s.productName,s.source].join(' ').toLowerCase().includes(q))).sort((a,b)=>String(b.sentAt).localeCompare(String(a.sentAt)));
 $('smCount').textContent=rows.length+' sample'+(rows.length===1?'':'s');
 const pill=s=>`<span class="pill ${s.status==='Approved'?'g':s.status==='Rejected'?'r':s.status==='Pending Approval'?'b':''}">${esc(s.status)}</span>`;
 host.innerHTML=rows.length?`<table><thead><tr><th>Sent</th><th>Source</th><th>Process</th><th>Product</th><th>Sample type</th><th>Batch / log</th><th>Sample no.</th><th>A.R. no.</th><th>Status</th><th>Result</th><th class="l">Remark</th><th>Sent by</th></tr></thead><tbody>${rows.slice(0,300).map(s=>`<tr><td>${esc(fmt(s.sentAt))}</td><td>${esc(s.source||smProcOf(s))}${s.equip?' <small>'+esc(s.equip)+'</small>':''}</td><td>${esc(s.sampleProcess||'—')}</td><td>${esc(s.productName||'—')}</td><td>${esc(s.sampleType||'—')}</td><td>${esc(s.no||'—')}</td><td><button type="button" data-sample-id="${s.id}" style="border:0;background:none;color:var(--accent);text-decoration:underline;cursor:pointer;padding:0" onclick="openSampleCard(${s.id})">${esc(s.sampleNo||('#'+s.id))}</button></td><td>${s.ar?'<button type="button" style="border:0;background:none;color:var(--accent);text-decoration:underline;cursor:pointer;padding:0" onclick="openSampleCard('+s.id+')">'+esc(s.ar)+'</button>':'<span class="sub">waiting for QC</span>'}</td><td>${pill(s)}</td><td>${s.status==='Approved'||s.status==='Pending Approval'?(s.meets===false?'<span class="pill r">Out of limits</span>':s.meets===true?'<span class="pill g">Meets</span>':(s.total!=null?'Total '+esc(s.total)+' %':'–')):'–'}</td><td class="l">${esc(s.sentRemark||s.remarks||'')}</td><td>${esc(s.sentBy||'')}</td></tr>`).join('')}</tbody></table>`:'<div class="sub">No samples match.</div>'}
(function(){const rp=refreshAll;refreshAll=function(){const r=rp.apply(this,arguments);if(currentPage==='samples')renderSamples();return r};
 const ps=renderProcTabs;renderProcTabs=function(){const r=ps.apply(this,arguments);const el=$('procTabs');if(el&&currentPage==='samples')el.style.display='none';return r};
 const sp=showPage;showPage=function(p){const r=sp.apply(this,arguments);if(p==='samples'){$('pageTitle').textContent='Samples'}return r}})();
