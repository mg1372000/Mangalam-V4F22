/* Stage D1: Master Data page (tiles), shared Master Lists, tick-box pickers. Plain script; shares global scope. */
let MLX=null,MLTAB='qc';
const ML_NAME={qc:'QC components',equip:'Equipment',material:'Materials',test:'Extra tests'};
async function loadML(){try{MLX=await api('GET','/api/masterlists')}catch(e){MLX=null}
 if(MLX&&typeof DEF_COMPS!=='undefined'){const nz=x=>String(x).toLowerCase().replace(/\s+/g,' ').trim(),by={};MLX.qc.forEach(x=>by[nz(x.name)]=x.name);const m=DEF_COMPS.map(n=>by[nz(n)]).filter(x=>x);if(m.length)DEF_COMPS.splice(0,DEF_COMPS.length,...m)}
 return MLX}
const mlActive=k=>MLX?MLX[k].filter(x=>x.active).map(x=>x.name):[];
PAGES.qc_supervisor.push('settings');
const _showPage90=showPage;showPage=function(p){_showPage90(p);if(p==='settings'){$('pageTitle').textContent='Master Data';mdHome()}};
/* ---- tiles ---- */
function mdTiles(){const a=ME.role==='admin',t=[];
 if(a)t.push(['lists','▤','Master Lists','QC components, equipment and materials – made once, used everywhere'],['bmr','❖','BMR Documents','Edit the BMR of each process (versions, steps, limits)'],['colflk','▥','Column & Flaker Setup','Columns, flaker grades, month codes'],['users','☺','Users & MPIN','Users, roles, plants, departments'],['mpin','⌁','MPIN Signing Window','Configure same-browser signing grace after logout'],['batchno','№','Batch Number Control','Allow authorized production roles to correct started batch numbers'],['backup','⬇','Backup','Download a data export']);
 t.push(['qcusers','◈','QC Analysts List','Who appears in the QC dropdowns (set once)']);return t}
function mdHome(){document.querySelectorAll('#settings .mdv').forEach(x=>x.classList.add('hidden'));$('mdBar').classList.add('hidden');$('mdHome').classList.remove('hidden');
 $('mdHome').innerHTML=`<div class="heading"><div><div class="eyebrow">ADMIN CONTROL</div><h2>Master Data</h2><div class="sub">Everything that is set once and used everywhere. Pick a tile.</div></div></div><div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px">${mdTiles().map(([k,i,t,d])=>`<button class="panel" style="text-align:left;cursor:pointer;padding:20px" onclick="mdOpen('${k}')"><div style="font-size:30px">${i}</div><div style="font-weight:700;font-size:17px;margin-top:6px">${t}</div><div class="sub">${d}</div></button>`).join('')}</div>`}
async function mdOpen(v){if(v==='bmr'){showPage('bmrmaster');return}if(v==='users'){showPage('users');return}
 $('mdHome').classList.add('hidden');$('mdBar').classList.remove('hidden');
 document.querySelectorAll('#settings .mdv').forEach(x=>x.classList.toggle('hidden',x.dataset.v!==v));
 if(v==='lists'){await loadML();drawML()}
 if(v==='colflk'){await loadML();renderAreaAdmin()}
 if(v==='qcusers'){await loadRoster();$('mdQc').innerHTML=qcListPanel()||'<div class="panel sub">Only the QC Supervisor or Admin can set this list.</div>'}
 if(v==='mpin'){await loadMpinGrace()}if(v==='batchno'){await loadBatchNumberSetting()}}
async function loadBatchNumberSetting(){
 try{
  const r=await api('GET','/api/batch-number-edit-setting');
  $('batchNoEditPanel').innerHTML=`<div class="heading"><div><div class="eyebrow">BATCH TRACEABILITY</div><h2>Batch Number Control</h2><div class="sub">When enabled, Operators, Supervisors and Managers can correct the number of an already-started batch. Every linked live record stays attached to the batch. The correction requires a reason and MPIN and is written to the append-only audit trail.</div></div></div><div class="panel"><label style="display:flex;gap:10px;align-items:center"><input id="batchNoEditEnabled" type="checkbox" ${r.enabled?'checked':''}> Allow batch-number corrections</label><div class="sub">Default: Off. Admin can enable or disable this control at any time.</div><div class="field"><label>Reason for changing this setting (required for audit)</label><input id="batchNoEditReason" maxlength="300" placeholder="Enter reason"></div><div class="actions"><button class="btn" onclick="saveBatchNumberSetting()">Save setting</button></div></div>`;
 }catch(e){$('batchNoEditPanel').innerHTML='<div class="notice bad">Could not load batch-number setting: '+esc(e.message)+'</div>'}
}
async function saveBatchNumberSetting(){
 const enabled=$('batchNoEditEnabled').checked,reason=$('batchNoEditReason').value.trim();
 if(!reason)return alert('Enter a reason for the audit trail.');
 try{await api('PUT','/api/batch-number-edit-setting',{enabled,reason});alert('Batch-number setting saved.');await loadBatchNumberSetting()}
 catch(e){alert(e.message)}
}
async function loadMpinGrace(){
 try{
  const r=await api('GET','/api/mpin-signing-settings');
  $('mpinGracePanel').innerHTML=`<div class="heading"><div><div class="eyebrow">SIGNATURE SECURITY</div><h2>MPIN Signing Window</h2><div class="sub">A user who has signed in with their own ID and password can continue signing with their own MPIN on this same browser after logout. The authorization expires after the configured time. It does not depend on the shift roster.</div></div></div><div class="panel"><div class="field" style="max-width:320px"><label>Grace period after logout (minutes)</label><input id="mpinGraceMinutes" type="number" min="0" max="60" step="1" value="${r.graceMinutes}"><div class="sub">0 disables signing after logout. Allowed range: 0–60 minutes. Default: 10 minutes.</div></div><div class="field"><label>Reason for changing this setting (required for audit)</label><input id="mpinGraceReason" maxlength="300" placeholder="Enter reason"></div><div class="actions"><button class="btn" onclick="saveMpinGrace()">Save MPIN setting</button></div></div>`;
 }catch(e){$('mpinGracePanel').innerHTML='<div class="notice bad">Could not load MPIN signing settings: '+esc(e.message)+'</div>'}
}
async function saveMpinGrace(){
 const minutes=Number($('mpinGraceMinutes').value),reason=$('mpinGraceReason').value.trim();
 if(!Number.isInteger(minutes)||minutes<0||minutes>60){alert('Enter a whole number from 0 to 60 minutes.');return}
 if(!reason){alert('Enter a reason for the audit trail.');return}
 try{await api('PUT','/api/mpin-signing-settings',{graceMinutes:minutes,reason});alert('MPIN signing window saved.');await loadMpinGrace()}
 catch(e){alert(e.message)}
}
/* ---- master lists screen ---- */
function drawML(){if(!MLX){$('mdLists').innerHTML='<div class="notice bad">Could not load the lists.</div>';return}
 const k=MLTAB,L=MLX[k],extra=k==='qc'?'<th>Unit</th><th>Default min %</th><th>Default max %</th>':k==='equip'?'<th>Equipment ID</th><th>Type</th><th>MOC</th><th>Material</th><th>Density kg/L</th><th>Capacity L</th><th>Calibration</th>':k==='material'?'<th>Density kg/L</th>':k==='test'?'<th>Unit</th><th>Min</th><th>Max</th><th>Applies to</th>':'<th>Unit</th>';
 const warn=(MLX.unlisted.length?`<div class="notice bad">Names in use but not in a list: ${MLX.unlisted.map(x=>esc(x.name)).join(', ')} <button class="btn small" onclick="mlRescan()">Add them</button></div>`:'')+(MLX.dupes.length?`<div class="notice"><b>Please confirm – these look like the same name written differently:</b> ${MLX.dupes.map(g=>'['+esc(KN(g.kind))+'] '+g.names.map(esc).join(' / ')).join(' ; ')}. Rename one so both match (the rename shows everywhere).</div>`:'');
 $('mdLists').innerHTML=`<div class="heading"><div><div class="eyebrow">MASTER DATA</div><h2>Master Lists</h2><div class="sub">Written once here, picked by tick box in every BMR, Column and Flaker. A name that is not in the list cannot be typed there. Renaming changes the name everywhere (old records and reprints too); the audit trail keeps the old name.</div></div><button class="btn secondary" onclick="mlRescan()">Check existing names</button></div>${warn}
 <div class="subtabs">${Object.keys(ML_NAME).map(x=>`<button class="${x===k?'on':''}" onclick="MLTAB='${x}';drawML()">${ML_NAME[x]} (${MLX[x].length})</button>`).join('')}</div>
 <div class="panel"><div class="tw"><table><thead><tr><th>Name</th>${extra}<th>Used in</th><th>Status</th><th></th></tr></thead><tbody>${L.map((x,i)=>`<tr><td><b>${esc(x.name)}</b>${x.locked?' <span class="pill b" title="Used by a formula or a fixed BMR line – rename not allowed">fixed</span>':''}</td>${k==='qc'?`<td>${esc(x.unit)}</td><td>${x.lo??''}</td><td>${x.hi??''}</td>`:k==='equip'?`<td>${esc(x.equipment_id||'')}</td><td>${esc(x.equipment_type||x.area||'')}</td><td>${esc(x.moc||'')}</td><td>${esc(x.material_name||'')}</td><td>${x.density??(x.material_name?'Not set':'')}</td><td>${x.capacity_l??''}</td><td>${esc(x.last_calibration_date||'—')} / ${esc(x.next_calibration_due||'—')}</td>`:k==='material'?`<td>${x.density??''}</td>`:k==='test'?`<td>${esc(x.unit)}</td><td>${x.lo??''}</td><td>${x.hi??''}</td><td>${esc(x.area||'All processes')}</td>`:`<td>${esc(x.unit)}</td>`}<td><small>${esc(x.uses.join(', ')||'—')}</small></td><td>${x.active?'Active':'<span class="pill a">off</span>'}</td><td><button class="btn small secondary" onclick="mlEdit(${i})">Edit / rename</button> <button class="btn small secondary" onclick="mlOnOff(${i})">${x.active?'Switch off':'Switch on'}</button></td></tr>`).join('')||'<tr><td colspan="7" class="sub">Empty.</td></tr>'}</tbody></table></div>
 <div class="actions"><button class="btn" onclick="mlEdit(-1)">+ Add ${esc(KN(k))}</button></div></div>`}
const KN=k=>({qc:'QC component',equip:'Equipment',material:'Material',test:'Extra test'}[k]);
function mlEdit(i){const k=MLTAB,x=i<0?{name:'',unit:'',lo:null,hi:null,tag:'',area:'',locked:false}:MLX[k][i],f=(l,id,v,t)=>`<div class="field"><label>${l}</label><input id="${id}" ${t||''} value="${esc(v??'')}"></div>`;
 openModal(`<h3>${i<0?'Add':'Edit'} ${esc(KN(k))}</h3><div class="formgrid">${f('Name','mlN',x.name,x.locked?'readonly':'maxlength="60"')}${k==='equip'?f('Equipment ID','mlEid',x.equipment_id,'required maxlength="60"')+`<div class="field"><label>Equipment Type</label><select id="mlEtype" required><option value="">Select type</option>${['Reactor','Tank','Filter','Vessel','Pump','Condenser','Heat Exchanger','Dryer','Flaker','Other'].map(v=>`<option value="${v}" ${x.equipment_type===v?'selected':''}>${v}</option>`).join('')}</select></div>`+f('MOC','mlMoc',x.moc)+f('Legacy tag number','mlT',x.tag)+f('Area / location','mlA',x.area)+`<div class="field"><label>Material Name</label><select id="mlMaterial" onchange="mlMaterialDensity()"><option value="">Select material</option>${MLX.material.filter(m=>m.active).map(m=>`<option value="${esc(m.name)}" ${x.material_name===m.name?'selected':''}>${esc(m.name)}</option>`).join('')}</select><div class="sub" id="mlDensityHint">Linked density: ${x.material_name?((MLX.material.find(m=>m.name===x.material_name)||{}).density??'Not set'):'—'} kg/L</div></div>`+f('Capacity (L)','mlCapacity',x.capacity_l,'type="number" min="0.001" step="any"')+f('Last calibration date','mlCalLast',x.last_calibration_date,'type="date"')+f('Next calibration due date','mlCalNext',x.next_calibration_due,'type="date"'):k==='material'?f('Density (kg/L)','mlDensity',x.density,'type="number" min="0.0001" step="any"'):f('Unit','mlU',x.unit||(k==='qc'?'%':'kg'))}${k==='qc'||k==='test'?f(k==='qc'?'Default minimum %':'Minimum (blank = none)','mlLo',x.lo,'type="number" step="any"')+f(k==='qc'?'Default maximum %':'Maximum (blank = none)','mlHi',x.hi,'type="number" step="any"'):''}${k==='test'?`<div class="field"><label>Applies to</label><select id="mlA"><option value="">All processes</option>${DB.procs.concat(Object.keys(DB.pdef||{})).filter((v,i,a)=>a.indexOf(v)===i).map(p=>`<option ${x.area===p?'selected':''}>${esc(p)}</option>`).join('')}</select></div>`:''}${i>=0&&!x.locked?f('Reason (needed only if you change the name)','mlR',''):''}</div>${x.locked?'<div class="sub">This name is used by a formula or a fixed BMR line, so it cannot be renamed.</div>':''}<div class="actions"><button class="btn" onclick="mlSave(${i})">Save</button><button class="btn secondary" onclick="closeModal()">Cancel</button></div>`)}
async function mlSave(i){const k=MLTAB,old=i<0?null:MLX[k][i],g=id=>$(id)?$(id).value:'';
 const body={name:g('mlN'),unit:g('mlU'),tag:g('mlT'),area:g('mlA'),lo:g('mlLo'),hi:g('mlHi'),reason:g('mlR'),density:g('mlDensity'),equipment_id:g('mlEid'),equipment_type:g('mlEtype'),moc:g('mlMoc'),material_name:g('mlMaterial'),capacity_l:g('mlCapacity'),last_calibration_date:g('mlCalLast'),next_calibration_due:g('mlCalNext')};
 try{const r=i<0?await api('POST','/api/masterlists/'+k,body):await api('PUT','/api/masterlists/'+k+'/'+encodeURIComponent(old.name),body);closeModal();await loadML();drawML();await loadState();if(r.moved)alert('Renamed. '+r.moved+' place(s) now show the new name.')}catch(e){alert(e.message)}}
async function mlOnOff(i){const x=MLX[MLTAB][i];try{await api('POST','/api/masterlists/'+MLTAB+'/'+encodeURIComponent(x.name)+'/active',{active:!x.active});await loadML();drawML()}catch(e){alert(e.message)}}
async function mlRescan(){try{const r=await api('POST','/api/masterlists/rescan',{});await loadML();drawML();alert(r.added?r.added+' existing name(s) were added to the lists.':'Nothing new found – every name in use is already in the lists.'+(r.dupes.length?' Some look-alike names need your confirmation (shown on the page).':''))}catch(e){alert(e.message)}}
/* ---- tick-box pickers in the BMR editor ---- */
const _bmI90=bmI;
bmI=function(p,o){const m=/^cfg\.(reactors|tanks|catalysts|qcComps)$/.exec(p);if(MLX&&m){const kind={reactors:'equip',tanks:'equip',catalysts:'material',qcComps:'qc'}[m[1]],cur=String(bmGet(BM.data,p)||'').split(',').map(x=>x.trim()).filter(x=>x),all=[...new Set([...mlActive(kind),...cur])];
  return`<div style="display:flex;flex-wrap:wrap;gap:4px 12px;max-height:150px;overflow:auto;border:1px solid var(--line);border-radius:8px;padding:6px">${all.map(n=>`<label style="display:flex;gap:4px;align-items:center"><input type="checkbox" ${cur.includes(n)?'checked':''} onchange="bmPick('${p}',this)" value="${esc(n)}">${esc(n)}</label>`).join('')||'<span class="sub">The list is empty – add names under Master Lists.</span>'}</div>`}
 if(MLX&&(p==='cfg.mReactor'||p==='cfg.specComp')){const src=String(bmGet(BM.data,p==='cfg.mReactor'?'cfg.reactors':'cfg.qcComps')||'').split(',').map(x=>x.trim()).filter(x=>x);return _bmI90(p,{sel:p==='cfg.mReactor'?['',...src]:src})}
 return _bmI90(p,o)};
function bmPick(p,el){const box=el.closest('div'),v=[...box.querySelectorAll('input:checked')].map(x=>x.value).join(',');bmSetP(BM.data,p,v);bmDraw()}
const _rbm90=renderBmrMaster;renderBmrMaster=async function(){await loadML();return _rbm90()};
const _rad90=renderAreaAdmin;renderAreaAdmin=async function(){if(!MLX)await loadML();return _rad90()};
/* ---- Column / Flaker components: pick from the list ---- */
compRow=function(p,c){c=c||{};const names=MLX?[...new Set([...mlActive('qc'),...(c.n?[c.n]:[])])]:null;
 const nm=names?`<select class="${p}n" onchange="mlCompDef(this)"><option value="">Select component</option>${names.map(n=>`<option ${n===c.n?'selected':''}>${esc(n)}</option>`).join('')}</select>`:`<input class="${p}n" placeholder="Component name" value="${esc(c.n||'')}" maxlength="40">`;
 return`<div class="srcrow ${p}row" style="grid-template-columns:2fr 1fr 1fr auto">${nm}<input class="${p}min" type="number" step="any" placeholder="Min %" value="${c.min??''}"><input class="${p}max" type="number" step="any" placeholder="Max %" value="${c.max??''}"><button type="button" class="btn small red" onclick="this.parentNode.remove()">✕</button></div>`};
function mlCompDef(sel){const x=MLX&&MLX.qc.find(q=>q.name===sel.value);if(!x)return;const r=sel.parentNode,mi=r.querySelector('[class$=min]'),ma=r.querySelector('[class$=max]');if(mi&&mi.value==='')mi.value=x.lo??'';if(ma&&ma.value==='')ma.value=x.hi??''}
/* ---- dates: typed dd/mm/yyyy (hh:mm) text field with a calendar button; the original date input stays hidden and keeps the value ---- */
const _dp2=n=>String(n).padStart(2,'0');
function dtToText(v,time){if(!v)return'';const m=/^(\d{4})-(\d\d)-(\d\d)(?:T(\d\d):(\d\d))?/.exec(v);if(!m)return'';return m[3]+'/'+m[2]+'/'+m[1]+(time?' '+(m[4]||'00')+':'+(m[5]||'00'):'')}
function dtFromText(t,time){t=String(t||'').trim();if(!t)return'';const m=(time?/^(\d{1,2})\/(\d{1,2})\/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?$/:/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/).exec(t);if(!m)return null;
 const d=+m[1],mo=+m[2],y=+m[3],h=+(m[4]||0),mi=+(m[5]||0);if(mo<1||mo>12||d<1||h>23||mi>59||y<2000||y>2100)return null;const dim=new Date(y,mo,0).getDate();if(d>dim)return null;
 return y+'-'+_dp2(mo)+'-'+_dp2(d)+(time?'T'+_dp2(h)+':'+_dp2(mi):'')}
function dtEnhance(real){if(real._dtx)return;real._dtx=1;const time=real.type==='datetime-local';
 const w=document.createElement('span');w.className='dtw';w.style.cssText='position:relative;display:inline-flex;gap:4px;align-items:center;max-width:100%';
 const t=document.createElement('input');t.type='text';t.className=real.className.replace(/\bdt\b/,'')+' dttxt';t.placeholder=time?'dd/mm/yyyy hh:mm':'dd/mm/yyyy';t.maxLength=time?16:10;t.autocomplete='off';t.style.minWidth=time?'150px':'110px';
 real.parentNode.insertBefore(w,real);w.appendChild(t);w.appendChild(real);
 real.style.cssText+=';position:absolute;left:0;bottom:0;width:1px;height:1px;opacity:0;pointer-events:none';real.tabIndex=-1;
 const b=document.createElement('button');b.type='button';b.className='btn small secondary';b.textContent='📅';b.title='Pick from calendar';b.setAttribute('data-noguard','1');w.appendChild(b);
 const sync=()=>{if(document.activeElement!==t){const x=dtToText(real.value,time);if(t.value!==x)t.value=x}t.disabled=real.disabled;b.disabled=real.disabled;t.readOnly=real.readOnly;t.classList.remove('bad')};
 const parse=()=>{const iso=dtFromText(t.value,time);if(iso===null){t.style.borderColor='#c0392b';t.title='Write the date as '+(time?'DD/MM/YYYY HH:MM (24-hour)':'DD/MM/YYYY');return}t.style.borderColor='';t.title='';if(real.value!==iso){real.value=iso;real.dispatchEvent(new Event('input',{bubbles:true}));real.dispatchEvent(new Event('change',{bubbles:true}))}};
 t.addEventListener('input',()=>{let v=t.value.replace(/[^0-9\/: ]/g,'');t.value=v;const iso=dtFromText(v,time);if(iso&&(!time||/:\d\d\s*$/.test(v)))parse()});t.addEventListener('blur',()=>{parse();if(dtFromText(t.value,time)===null&&t.value.trim()){real.value='';real.dispatchEvent(new Event('change',{bubbles:true}))}if(dtFromText(t.value,time)!==null)sync()});t.addEventListener('keydown',e=>{if(e.key==='Enter')parse()});
 real.addEventListener('change',()=>{t.style.borderColor='';t.value=dtToText(real.value,time)});
 b.onclick=()=>{try{real.showPicker()}catch(e){real.focus()}};real._dtSync=sync;t.value=dtToText(real.value,time);real.dataset.dtw='1';sync()}
function dtScan(){document.querySelectorAll('input[type=datetime-local],input[type=date]').forEach(i=>{if(!i._dtx)dtEnhance(i);else if(i._dtSync)i._dtSync()})}
setInterval(dtScan,400);
/* A new date box is converted in the same frame it is added, so the browser's own calendar icon is never shown before the 📅 button. */
new MutationObserver(()=>{if([...document.querySelectorAll('input[type=datetime-local],input[type=date]')].some(i=>!i._dtx))dtScan()}).observe(document.documentElement,{childList:true,subtree:true});

function mlMaterialDensity(){const n=$('mlMaterial').value,m=MLX&&MLX.material.find(x=>x.name===n);$('mlDensityHint').textContent='Linked density: '+(m&&m.density!=null?m.density:'Not set')+' kg/L';}
