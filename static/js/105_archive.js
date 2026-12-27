/* Completed BMR archive page: historical search, revision viewing and on-demand PDF. */
let AR={page:0,limit:20,q:'',timer:null,loading:false};
async function archiveLoad(page){
 if(typeof page==='number')AR.page=page;
 if(AR.loading)return;
 AR.loading=true;
 const table=$('archiveTable');if(table)table.innerHTML='<div class="empty">Loading archive…</div>';
 const retryBtn=$('archiveRetryBtn');
 if(retryBtn)retryBtn.style.display=ME&&['admin','supervisor'].includes(ME.role)?'':'none';
 try{
  const q=new URLSearchParams({q:AR.q,limit:String(AR.limit),offset:String(AR.page*AR.limit)});
  const r=await api('GET','/api/archive?'+q.toString());
  const rows=r.rows||[];
  table.innerHTML=rows.length?'<table><thead><tr><th>Batch</th><th>Process</th><th>Status</th><th>Completed / verified</th><th>Revision</th><th></th></tr></thead><tbody>'+
   rows.map(x=>'<tr><td><b>'+esc(x.batch_no)+'</b></td><td>'+esc(x.process)+'</td><td><span class="pill">'+esc(x.source_status)+'</span></td><td>'+esc(fmt(x.source_updated_at))+'</td><td>'+esc(x.current_revision)+'</td><td><button class="btn small" onclick="archiveOpen(\''+esc(x.batch_no)+'\')">Open record</button></td></tr>').join('')+
   '</tbody></table>':'<div class="empty">No archived batches match this search.</div>';
  $('archivePager').innerHTML='<button class="btn small secondary" '+(AR.page?'':'disabled')+' onclick="archiveLoad('+(AR.page-1)+')">‹ Previous</button><span class="sub">Page '+(AR.page+1)+'</span><button class="btn small secondary" '+(r.hasMore?'':'disabled')+' onclick="archiveLoad('+(AR.page+1)+')">Next ›</button>';
  const rb=$('archiveRetryBtn');if(rb)rb.style.display=ME&&['admin','supervisor'].includes(ME.role)?'':'none';
  const jobs=$('archiveJobs');
  if(jobs&&ME&&['admin','supervisor'].includes(ME.role)){
   try{const j=await api('GET','/api/archive/jobs');const pending=(j.jobs||[]).filter(x=>x.status!=='done');
    jobs.innerHTML=pending.length?'<div class="notice"><b>Archive transfers needing attention</b><div>'+pending.map(x=>esc(x.batch_no)+' · '+esc(x.status)+(x.last_error?' — '+esc(x.last_error):'')).join('<br>')+'</div></div>':'';
   }catch(e){jobs.innerHTML='<div class="notice">'+esc(e.message)+'</div>'}
  }else if(jobs)jobs.innerHTML='';
 }catch(e){
  table.innerHTML='<div class="notice">'+esc(e.message)+'</div>';$('archivePager').innerHTML='';
  const jobs=$('archiveJobs');
  if(jobs&&ME&&['admin','supervisor'].includes(ME.role)){
   try{const j=await api('GET','/api/archive/jobs');const pending=(j.jobs||[]).filter(x=>x.status!=='done');
    jobs.innerHTML=pending.length?'<div class="notice"><b>Archive transfers needing attention</b><div>'+pending.map(x=>esc(x.batch_no)+' · '+esc(x.status)+(x.last_error?' — '+esc(x.last_error):'')).join('<br>')+'</div></div>':'';
   }catch(x){jobs.innerHTML='<div class="notice">'+esc(x.message)+'</div>'}
  }
 }
 finally{AR.loading=false}
}
function archiveSearchChanged(){
 AR.q=$('archiveSearch').value.trim();AR.page=0;
 if(AR.timer)clearTimeout(AR.timer);
 AR.timer=setTimeout(()=>archiveLoad(0),300);
}
async function archiveOpen(no){
 try{
  const [r,v]=await Promise.all([
   api('GET','/api/archive/'+encodeURIComponent(no)),
   api('GET','/api/archive/'+encodeURIComponent(no)+'/revisions')
  ]);
  const b=r.batch||{},t=r.tables||{},samples=t.samples||[],readings=t.temperature_readings||[];
  const info=[['Batch',b.batch_no],['Process',b.process],['Status',b.status],['Reactor',b.reactor],
   ['Batch size',b.batch_size],['Start',fmt(b.start_at)],['End',fmt(b.end_at)],
   ['Verified by',b.approved_by],['Verified at',fmt(b.approved_at)],['Released by',b.release_by],
   ['Released at',fmt(b.release_at)],['Yield %',b.yield_pct],['Archive revision',r.revision]];
  const rows=info.map(x=>'<tr><th style="text-align:left">'+esc(x[0])+'</th><td>'+esc(x[1]??'—')+'</td></tr>').join('');
  const rev=(v.revisions||[]).map(x=>'Revision '+esc(x.revision)+' · '+esc(fmt(x.archived_at))+' · '+esc(x.archived_by)).join('<br>')||'No revision history.';
  const qc=samples.map(s=>'<tr><td>'+esc(s.sample_no||s.id)+'</td><td>'+esc(s.ar_no||'—')+'</td><td>'+esc(s.purpose||'—')+'</td><td>'+esc(s.status)+'</td><td>'+esc(s.entered_by||'—')+'</td><td>'+esc(s.decided_by||'—')+'</td></tr>').join('');
  const tables=['temperature_readings','batch_consumption','batch_sources','material_transactions','sample_history','related_batches'];
  const counts=tables.map(k=>'<tr><td>'+esc(k.replaceAll('_',' '))+'</td><td>'+((t[k]||[]).length)+'</td></tr>').join('');
  openModal('<h3>Archived BMR · '+esc(no)+'</h3><div class="sub">Read-only historical snapshot. Revision '+esc(r.revision)+' · SHA-256 '+esc(r.checksum)+'</div>'+
   '<div class="actions"><button class="btn" onclick="archiveDownloadPdf(\''+esc(no)+'\')">Generate / download PDF</button><button class="btn secondary" onclick="closeModal()">Close</button></div>'+
   '<h4>Batch record</h4><div class="tw"><table><tbody>'+rows+'</tbody></table></div>'+
   '<h4>QC samples</h4><div class="tw"><table><thead><tr><th>Sample</th><th>A.R.</th><th>Purpose</th><th>Status</th><th>Entered by</th><th>Decision by</th></tr></thead><tbody>'+qc+'</tbody></table></div>'+
   '<h4>Archived linked record counts</h4><div class="tw"><table><tbody>'+counts+'</tbody></table></div>'+
   '<h4>Revision history</h4><div class="sub">'+rev+'</div>'+
   '<details style="margin-top:12px"><summary style="cursor:pointer;font-weight:700">View full archived record data</summary><pre style="white-space:pre-wrap;max-height:45vh;overflow:auto;font-size:11px">'+esc(JSON.stringify(t,null,2))+'</pre></details>');
 }catch(e){alert(e.message)}
}
async function archiveDownloadPdf(no){
 try{
  const token=(()=>{try{return sessionStorage.getItem('mpm_tok')||''}catch(e){return ''}})();
  const res=await fetch('/api/archive/'+encodeURIComponent(no)+'/pdf',{headers:{'X-Session':token},credentials:'same-origin'});
  if(!res.ok){let msg='PDF generation failed.';try{msg=(await res.json()).error||msg}catch(e){}throw new Error(msg)}
  const blob=await res.blob(),url=URL.createObjectURL(blob),a=document.createElement('a');
  a.href=url;a.download='BMR_'+String(no).replace(/[^A-Za-z0-9_.-]+/g,'_')+'.pdf';
  document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1500);
 }catch(e){alert(e.message)}
}
async function archiveRetry(){
 if(!confirm('Retry pending and failed completed-BMR archive transfers?'))return;
 try{const r=await api('POST','/api/archive/retry',{});alert('Archive retry finished. Processed: '+r.processed);await archiveLoad(AR.page)}
 catch(e){alert(e.message)}
}
(function(){
 const old=refreshAll;
 refreshAll=function(){const r=old.apply(this,arguments);if(currentPage==='archive')archiveLoad(AR.page);return r};
})();
