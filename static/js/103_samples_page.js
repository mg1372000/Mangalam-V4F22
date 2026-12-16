/* F20: the Samples page (own menu item): send a sample to QC and follow every sample of every process, Column and Flaker. */
Object.keys(PAGES).forEach(r=>{if(!PAGES[r].includes('samples')){const i=PAGES[r].indexOf('dashboard');PAGES[r].splice(i<0?0:i+1,0,'samples')}});
let SMF={proc:'',status:'',q:''};
const smProcOf=s=>s.area||procOf(s.no);
function renderSamples(){const host=$('smList');if(!host)return;
 const procs=DB.procs.concat(DB.allAreas||[]),sts=['Sent','Received','Pending Approval','Approved','Rejected'];
 const pp=$('samplePanel');pp.style.display=isR(PROD)?'':'none';
 if(isR(PROD)&&!$('smProc')){const f=document.createElement('div');f.className='field';f.innerHTML='<label>Process</label><select id="smProc"></select>';pp.querySelector('.formgrid').insertBefore(f,pp.querySelector('.formgrid').firstChild);$('smProc').onchange=()=>{PROC=$('smProc').value;fillSelects()}}
 if($('smProc')){$('smProc').innerHTML=DB.procs.map(p=>`<option ${p===PROC?'selected':''}>${esc(p)}</option>`).join('')}
 const fl=$('smFilters');if(!fl.dataset.b){fl.dataset.b='1';fl.innerHTML=`<div class="field"><label>Process / area</label><select id="smFP"></select></div><div class="field"><label>Status</label><select id="smFS"><option value="">All</option>${sts.map(x=>`<option>${x}</option>`).join('')}</select></div><div class="field"><label>Search</label><input id="smFQ" placeholder="Batch / A.R. / remark…" autocomplete="off"></div>`;
  $('smFP').onchange=()=>{SMF.proc=$('smFP').value;renderSamples()};$('smFS').onchange=()=>{SMF.status=$('smFS').value;renderSamples()};$('smFQ').oninput=()=>{SMF.q=$('smFQ').value;renderSamples()}}
 $('smFP').innerHTML='<option value="">All</option>'+procs.map(p=>`<option ${p===SMF.proc?'selected':''}>${esc(p)}</option>`).join('');
 const q=SMF.q.trim().toLowerCase();
 const rows=(DB.samples||[]).filter(s=>(!SMF.proc||smProcOf(s)===SMF.proc)&&(!SMF.status||s.status===SMF.status)&&(!q||[s.no,s.ar,s.sentRemark,s.remarks,s.equip,s.sentBy].join(' ').toLowerCase().includes(q))).sort((a,b)=>String(b.sentAt).localeCompare(String(a.sentAt)));
 $('smCount').textContent=rows.length+' sample'+(rows.length===1?'':'s');
 const pill=s=>`<span class="pill ${s.status==='Approved'?'g':s.status==='Rejected'?'r':s.status==='Pending Approval'?'b':''}">${esc(s.status)}</span>`;
 host.innerHTML=rows.length?`<table><thead><tr><th>Sent</th><th>Process</th><th>Batch / log</th><th>A.R. no.</th><th>Status</th><th>Result</th><th class="l">Remark</th><th>Sent by</th></tr></thead><tbody>${rows.slice(0,300).map(s=>`<tr><td>${esc(fmt(s.sentAt))}</td><td>${esc(smProcOf(s))}</td><td>${esc(s.no)}${s.equip?' <small>'+esc(s.equip)+'</small>':''}</td><td>${s.ar?esc(s.ar):'<span class="sub">waiting for QC</span>'}</td><td>${pill(s)}</td><td>${s.status==='Approved'||s.status==='Pending Approval'?(s.meets===false?'<span class="pill r">Out of limits</span>':s.meets===true?'<span class="pill g">Meets</span>':(s.total!=null?'Total '+esc(s.total)+' %':'–')):'–'}</td><td class="l">${esc(s.sentRemark||s.remarks||'')}</td><td>${esc(s.sentBy||'')}</td></tr>`).join('')}</tbody></table>`:'<div class="sub">No samples match.</div>'}
(function(){const rp=refreshAll;refreshAll=function(){const r=rp.apply(this,arguments);if(currentPage==='samples')renderSamples();return r};
 const ps=renderProcTabs;renderProcTabs=function(){const r=ps.apply(this,arguments);const el=$('procTabs');if(el&&currentPage==='samples')el.style.display='none';return r};
 const sp=showPage;showPage=function(p){const r=sp.apply(this,arguments);if(p==='samples'){$('pageTitle').textContent='Samples'}return r}})();
