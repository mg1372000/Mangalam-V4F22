/* SECTION: Core: sign-in, session, navigation, date helpers, dialogs  VERSION: 1.0
   Page file - replace only this file to update this part. Loaded in numeric order by index.html. */
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ORIG={product:'Isobornyl Acetate',bmrNo:'BMR/CAM/22-01',prefix:'IBA/II',reactors:'R-401H,R-401I,R-401J,R-401K,R-401L,R-401M',mReactor:'R-401M',tanks:'T-401F,T-402F',catalysts:'Tulsion T66,Indion 142,Indion 140',minBatch:8000,maxBatch:14500,mMax:9000,tempMin:35,tempMax:55,qcFirst:4,qcRepeat:4,settle:1,iba:55,ratioMin:1.3,ratioMax:1.5,yieldMin:110,yieldMax:144,mwAA:60.05,mwTC:136.23,tankCal:712,density:0.98,sessionMin:15,
arRegex:'^INP/\\d{4}/\\d{3}$',totalTol:0.5,readingInterval:0,arPrefix:'INP',defFreshPurity:99,defRecPurity:0,defRecTC:0,defCamPurity:97,consumptionPlan:'{"Fresh Acetic Acid":[1000,3000],"Recovered Acetic Acid":[3000,5500],"Pure Camphene":[4000,6000],"Top-up Camphene":null,"Catalyst":null}',qcComps:'Acid,Xylene,Low Boilers,Tricyclene,Camphene,IFA,IBA,High Boilers',reactorStatuses:'Available,Running,Hold,Breakdown,Maintenance',releaseConditions:'verified,finalqc',verifyNeedsFinalQc:0,
topup:'Not approved in supplied BMR. QA-approved formula required.',
steps:'1. Clean reactor and update status label.\n2. Charge fresh acetic acid (1,000–3,000 kg).\n3. Charge recovered acetic acid (3,000–5,500 kg).\n4. Charge pure camphene (4,000–6,000 kg); maintain 45 ± 10 °C.\n5. Charge suitable catalyst.\n6. Continue reaction at 45 ± 10 °C and record temperature.\n7. Sample after 4 hours; QC checks IBA and AA/T+C.\n8. If out of spec, continue and resample every 4 hours.\n9. Top up camphene only as per approved calculation.\n10. Stop agitator and settle for 1 hour.\n11. Transfer through SS mesh filter to T-401F/T-402F.',
checklist:'Bottom isolation and transfer valve shut.\nReactor surrounding area clean.\nCW, CHW and steam available.\nCatalyst available.'};
const GLOBAL_CFG=['arRegex','arPrefix','totalTol','reactorStatuses','releaseConditions','verifyNeedsFinalQc','sessionMin'];
const ROLE_LABEL={admin:'Admin',operator:'Production Operator',supervisor:'Production Supervisor',qc:'QC Operator',qc_supervisor:'QC Supervisor',manager:'Manager',qa:'Quality Assurance'};
const NEWP=['suggestions','overtime','archive'];
const PAGES={admin:['dashboard','batch','handover','qc','materials','reports','audit','settings',...NEWP,'users'],operator:['dashboard','batch','handover','materials','reports',...NEWP],supervisor:['dashboard','batch','handover','qc','materials','reports','audit',...NEWP],qc:['dashboard','qc','reports',...NEWP],qc_supervisor:['dashboard','qc','reports','audit',...NEWP],manager:['dashboard','batch','reports',...NEWP],qa:['dashboard','batch','reports','audit',...NEWP]};
const PROD=['operator','supervisor','admin'],SUP=['supervisor','admin'],QCOP=['qc','qc_supervisor','admin'],QCSUP=['qc_supervisor','admin'];
const ACTIVE=['Running','Hold','Completed'];
let DB={cfg:{...ORIG},cfgs:{},procs:['Esterification'],areas:[],allAreas:[],pdef:{},pool:[],operatorProcs:{},users:[],batches:[],samples:[],materials:[],audit:[],alerts:[],handovers:[],drafts:[],operators:[],reactors:[]},ME=null,lastAct=Date.now(),currentPage='dashboard',qcTab='recv',seenAlerts=null;
let PROC='Esterification';
const EST='Esterification';
const cfg=()=>DB.cfgs[PROC]||DB.cfg;
const cfgOf=p=>DB.cfgs[p]||DB.cfg;
const pdef=(p=PROC)=>DB.pdef[p]||{inputs:[],sources:false,yieldFormula:''};
const procOf=no=>{const b=DB.batches.find(x=>x.no===no);if(b)return b.process;return Object.keys(DB.cfgs).find(p=>String(no).startsWith(DB.cfgs[p].prefix+'/'))||EST};
const PB=()=>DB.batches.filter(b=>b.process===PROC);
const consNames=p=>p===EST?['Fresh Acetic Acid','Recovered Acetic Acid','Pure Camphene','Top-up Camphene','Catalyst']:(pdef(p).inputs||[]).filter(f=>f.cons).map(f=>f.label);
const specKey=(c=cfg(),p=PROC)=>p===EST?'IBA':c.specComp;
const specBad=(c,p,v)=>{if(v===null||v===undefined||v==='')return false;v=Number(v);if(p===EST)return v<Number(c.iba);return c.specMode==='min'?v<Number(c.specLimit):v>Number(c.specLimit)};
const specText=(c=cfg(),p=PROC)=>p===EST?'IBA ≥ '+c.iba+'%':c.specComp+(c.specMode==='min'?' NLT ':' NMT ')+c.specLimit+'%';
const yieldText=c=>c.yieldMax?c.yieldMin+'–'+c.yieldMax+'%':'NLT '+c.yieldMin+'%';
const yieldOk=(c,y)=>y>=c.yieldMin&&(!c.yieldMax||y<=c.yieldMax);
const list=k=>String(cfg()[k]||'').split(',').map(s=>s.trim()).filter(Boolean);
const lines=k=>String(cfg()[k]||'').split('\n').map(s=>s.trim()).filter(Boolean);
const isR=(...r)=>ME&&r.flat().includes(ME.role);
const INFLIGHT=new Set();let LASTSAVE=null,LASTMS=null;
function setSave(st,msg){const e=$('saveInd');if(!e)return;e.className='pill '+(st==='saved'?'g sv':st==='failed'?'r sv':'a');e.textContent=st==='saving'?'Saving…':st==='saved'?'Saved '+msg:st==='failed'?'Save failed':'';e.title=st==='failed'?(msg||''):'';if(st==='saved')setTimeout(()=>{if(e.textContent.startsWith('Saved'))e.textContent=''},8000)}
function netBanner(on){let b=$('netBanner');if(on){if(!b){b=document.createElement('div');b.id='netBanner';b.textContent='Network or server not reachable. Your entries on screen are kept. Nothing is saved until the connection returns.';document.body.appendChild(b)}}else if(b)b.remove();const t=$('liveTag');if(t){t.textContent=on?'● SERVER OFFLINE':'● SERVER CONNECTED';t.classList.toggle('liveoff',on)}}
window.addEventListener('offline',()=>netBanner(true));window.addEventListener('online',()=>{pollOnce&&pollOnce()});
async function api(method,url,body){
 const opt={method,headers:{'Content-Type':'application/json','X-Session':(()=>{try{return sessionStorage.getItem('mpm_tok')||''}catch(e){return ''}})()},credentials:'same-origin'};
 const write=method!=='GET'&&!/\/(login|logout)$/.test(url);let key=null;
 if(method!=='GET'&&body&&_signerPending&&(('password' in body)||('secret' in body))){body=Object.assign({},body,{signerId:_signerPending});_signerPending=''}
 if(method!=='GET')opt.body=JSON.stringify(body||{});
 if(write){key=method+url+opt.body;if(INFLIGHT.has(key))throw new Error('This action is already being processed. Please wait.');INFLIGHT.add(key);setSave('saving')}
 const t0=performance.now();let r;
 try{try{r=await fetch(url,opt)}catch(e){netBanner(true);if(write)setSave('failed','Server not reachable');throw new Error('Cannot reach the server. Check the network and that the server is running. Your entries are kept on screen.')}
 netBanner(false);LASTMS=Math.round(performance.now()-t0);
 let j=null;try{j=await r.json()}catch(e){}
 if(r.status===401&&ME&&url!=='/api/login'){try{sessionStorage.removeItem('mpm_tok')}catch(e){}showLogin('Session expired. Please sign in again.');throw new Error('Session expired. Please sign in again.')}
 if(r.status===403&&j&&j.code==='PASSWORD_CHANGE_REQUIRED'&&ME){ME.mustChange=true;if($('modal').classList.contains('hidden'))openChangePw(true)}
 if(!r.ok){if(write)setSave('failed',(j&&j.error)||'');const er=new Error((j&&j.error)||('Server error ('+r.status+')'));er.data=j;if(/^MPIN_NOT_SET: /.test(er.message)){er.message=er.message.replace('MPIN_NOT_SET: ','');if(ME&&er.message.startsWith(ME.id+' '))setTimeout(()=>{if(typeof openMpin==='function')openMpin(true)},150)}throw er}
 if(write){LASTSAVE=new Date();setSave('saved',istParts(LASTSAVE).hour+':'+istParts(LASTSAVE).minute)}
 return j}finally{if(key)INFLIGHT.delete(key)}}
/* double-click guard: a second click on the same button within 0.7 s is ignored */
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button');if(!b||b.dataset.noguard)return;const n=Date.now();if(b._t&&n-b._t<700){e.stopImmediatePropagation();e.preventDefault();return}b._t=n},true);
async function loadState(){const s=await api('GET','/api/state');
 const cfgs={};Object.keys(s.cfgs||{}).forEach(p=>cfgs[p]={...ORIG,...s.cfgs[p]});
 DB={cfg:{...ORIG,...s.cfg},cfgs,procs:s.procs||[EST],areas:s.areas||[],allAreas:s.allAreas||[],pdef:s.pdef||{},pool:s.pool||[],operatorProcs:s.operatorProcs||{},users:s.users||[],batches:s.batches,samples:s.samples||[],materials:s.materials,ledgerMats:s.ledgerMats||null,audit:s.audit||[],alerts:s.alerts||[],handovers:s.handovers||[],drafts:s.drafts||[],operators:s.operators||[],reactors:s.reactors||[],matBal:s.matBal||[],arNext:s.arNext||{prefix:'INP/',next:1},token:s.token,shift:s.shift,roster:s.roster||{prod:[],qc:[],shiftKey:''},supervisors:s.supervisors||[],ui:s.ui||{},tests:s.tests||{}};
 if(!DB.procs.includes(PROC))PROC=DB.procs[0];
 if(ME&&s.me){ME.mustChange=s.me.mustChange;ME.viewOnly=s.me.viewOnly||[]}netBanner(false);renderProcTabs();$('shiftTag').textContent='Shift '+(s.shift||'');notifyNew()}
function startSession(){$('loginPass').value='';lastAct=Date.now();window._bInit=false;if(ME&&ME.mustChange){$('loginGate').style.display='none';openChangePw(true);return}$('loginGate').style.display='none';renderProfile();buildNav();showPage('dashboard');try{if('Notification' in window&&Notification.permission==='default')Notification.requestPermission()}catch(e){}}
async function login(){
 const id=$('loginUser').value.trim(),pw=$('loginPass').value,err=$('loginError');err.textContent='';
 try{const r=await api('POST','/api/login',{id,password:pw});try{sessionStorage.setItem('mpm_tok',r.token)}catch(e){}ME={...r.user};seenAlerts=null;if(!ME.mustChange)await loadState()}catch(e){ME=null;err.textContent=e.message;return}
 startSession()}
function showLogin(msg){ME=null;closeModal(true);closeAsk();$('loginGate').style.display='grid';$('loginError').textContent=msg||''}
function logout(msg){const done=()=>{try{sessionStorage.removeItem('mpm_tok')}catch(e){}};if(ME)api('POST','/api/logout',{}).then(done,done);else done();showLogin(typeof msg==='string'?msg:'')}
async function boot(){initDT();try{const r=await api('GET','/api/me');if(r.user){ME={...r.user};if(!ME.mustChange)await loadState();startSession()}}catch(e){ME=null}$('loginUser').disabled=false;$('clock').textContent=fmt(new Date().toISOString())}
setInterval(()=>{if(ME&&Date.now()-lastAct>cfg().sessionMin*60000)logout('Session expired due to inactivity.')},15000);
function renderCurrent(){if(!ME)return;({dashboard:renderDash,batch:()=>{renderDrafts();renderOpen();fillSelects()},handover:renderHandover,qc:()=>{const a=document.activeElement;if(a&&$('qcBody').contains(a)&&/INPUT|SELECT|TEXTAREA/.test(a.tagName))return;renderQC()},materials:renderMaterials,reports:renderReactorTable,audit:()=>{}}[currentPage]||(()=>{}))()}
async function pollOnce(){if(!ME||document.hidden)return;try{const r=await api('GET','/api/ping');if(r.token!==DB.token){await loadState();renderCurrent()}}catch(e){}}
setInterval(pollOnce,20000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)pollOnce()});
['click','keydown','input'].forEach(e=>document.addEventListener(e,()=>{lastAct=Date.now()}));
function pwOk(p){return p.length>=8&&/[A-Za-z]/.test(p)&&/\d/.test(p)}
function openChangePw(forced){if(!ME)return;openModal(`<h3>${forced?'You must set a new password to continue':'Change password'}</h3><div class="formgrid" style="grid-template-columns:1fr"><div class="field"><label>Current password</label><input id="cpOld" type="password"></div><div class="field"><label>New password (min 8, letters + digits)</label><input id="cpNew" type="password"></div><div class="field"><label>Confirm new password</label><input id="cpNew2" type="password"></div></div><div id="cpErr" style="color:#b42323;font-size:12px;margin-top:8px"></div><div class="actions"><button class="btn" onclick="doChangePw(${forced})">Save password</button>${forced?'':'<button class="btn secondary" onclick="closeModal()">Cancel</button>'}</div>`,forced)}
async function doChangePw(forced){const o=$('cpOld').value,n=$('cpNew').value,n2=$('cpNew2').value,e=$('cpErr');if(!pwOk(n)){e.textContent='New password must be 8+ characters with letters and digits.';return}if(n!==n2){e.textContent='Passwords do not match.';return}if(n===o){e.textContent='Choose a different password.';return}try{await api('POST','/api/change-password',{old:o,new:n})}catch(x){e.textContent=x.message;return}try{sessionStorage.removeItem('mpm_tok')}catch(x){}ME=null;closeModal(true);showLogin('Password changed. Please sign in again with your new password.')}
function openModal(html,locked){$('modalBody').innerHTML=html;$('modal').classList.remove('hidden');$('modal').dataset.locked=locked?'1':''}
function closeModal(force){if($('modal').dataset.locked==='1'&&force!==true)return;$('modal').classList.add('hidden');$('modal').dataset.locked=''}
/* ---- small question dialog: reason / password (electronic signature) ---- */
let _askRes=null;
function closeAsk(){$('askModal').classList.add('hidden');if(_askRes){const r=_askRes;_askRes=null;r(null)}}
function ask(title,fields,okLabel,note){const show=()=>new Promise(res=>{if(_askRes){_askRes(null)}_askRes=res;
 $('askBody').innerHTML=`<h3>${esc(title)}</h3>${note?`<div class="sub">${note}</div>`:''}`+fields.map(f=>`<div class="field" style="margin:10px 0"><label>${esc(f.label)}</label>${f.type==='textarea'?`<textarea id="ak_${f.id}" rows="3">${esc(f.value||'')}</textarea>`:f.type==='select'?`<select id="ak_${f.id}">${f.options.map(o=>`<option>${esc(o)}</option>`).join('')}</select>`:f.type==='datetime-local'?dtField('ak_'+f.id,f.value):f.type==='mpin'?`<div style="display:flex;gap:10px;flex-wrap:wrap"><div><label style="font-size:11px">Signing as</label><br>${signerSel(f.roles)}</div><div><label style="font-size:11px">${esc(f.label)}</label><br><input id="ak_${f.id}" type="password" inputmode="numeric" maxlength="6" pattern="[0-9]*" size="8" autocomplete="off"></div></div><div class="sub">Another person can sign here with their own user ID and MPIN.</div>`:`<input id="ak_${f.id}" type="${f.type||'text'}" value="${esc(f.value||'')}" autocomplete="off">`}</div>`).join('')+`<div id="akErr" style="color:#b42323;font-size:12px"></div><div class="actions"><button class="btn" id="akOk">${esc(okLabel||'OK')}</button><button class="btn secondary" id="akNo">Cancel</button></div>`;
 $('askModal').classList.remove('hidden');
 $('akOk').onclick=()=>{const o={};for(const f of fields){let v=$('ak_'+f.id).value;if(f.type==='datetime-local'){v=parseDT(v);if(v===null){$('akErr').textContent='Use DD/MM/YYYY HH:MM (24-hour).';return}}if(f.type==='mpin'){if(!/^\d{6}$/.test(v)){$('akErr').textContent='Enter the 6-digit MPIN.';return}o.signer=$('ak_signer').value.trim();_signerPending=(o.signer&&ME&&o.signer!==ME.id)?o.signer:''}if(f.required&&!String(v).trim()){$('akErr').textContent=f.label+' is required.';return}o[f.id]=v}_askRes=null;$('askModal').classList.add('hidden');res(o)};
 $('akNo').onclick=()=>closeAsk();
 const first=$('askBody').querySelector('input,textarea,select');if(first)first.focus()});return fields.some(f=>f.type==='mpin')?loadSigners().then(show):show()}
let _signerPending='';let SIGNERS=[],QUICK_SWITCH_SIGNERS=[],SIGNROS={};
async function loadSigners(){try{const r=await api('GET','/api/signers');SIGNERS=r.users;QUICK_SWITCH_SIGNERS=r.quickSwitchUsers||[];SIGNROS=r.bySection||{}}catch(e){SIGNERS=[];QUICK_SWITCH_SIGNERS=[];SIGNROS={}}}
function signersHere(){const sec=(typeof AREA!=='undefined'&&AREA)||(typeof PROC!=='undefined'&&PROC)||'',ro=SIGNROS[sec]||[];return QUICK_SWITCH_SIGNERS.filter(u=>!(u.role==='operator'&&ro.length&&!ro.includes(u.id)&&!(ME&&u.id===ME.id)))}
function signerSel(roles){const l=SIGNERS.filter(u=>(!roles||roles.includes(u.role)||u.role==='admin'||(ME&&u.id===ME.id)));if(!l.length)return `<input id="ak_signer" value="${esc(ME?ME.id:'')}" size="12" autocomplete="off">`;
 return `<select id="ak_signer">${l.map(u=>`<option value="${esc(u.id)}" ${ME&&u.id===ME.id?'selected':''}>${esc(u.name)} (${esc(u.id)} · ${esc(({qa:'QA',manager:'Production Manager',qc_supervisor:'QC Supervisor'})[u.role]||u.role)})</option>`).join('')}</select>`}
const SIGN={id:'password',label:'Electronic signature – 6-digit MPIN',type:'mpin',required:true};
/* ---- browser notification + sound for supervisors ---- */
function beep(){try{const u=(typeof DB!=='undefined'&&DB.ui)||{};if(u.notifSound===false)return;const vol=(u.notifVol==null?60:u.notifVol)/100;if(vol<=0)return;const a=new (window.AudioContext||window.webkitAudioContext)(),o=a.createOscillator(),g=a.createGain();o.connect(g);g.connect(a.destination);o.frequency.value=880;g.gain.value=.3*vol;o.start();setTimeout(()=>{o.stop();a.close()},350)}catch(e){}}
function notifyNew(){if(!ME)return;const open=DB.alerts.filter(a=>a.status==='Open');if(seenAlerts===null){seenAlerts=new Set(open.map(a=>a.id));return}
 const fresh=open.filter(a=>!seenAlerts.has(a.id));fresh.forEach(a=>seenAlerts.add(a.id));
 if(fresh.length){beep();try{if('Notification' in window&&Notification.permission==='granted')new Notification('Mangalam alert',{body:fresh[0].message+(fresh.length>1?' (+'+(fresh.length-1)+' more)':'')})}catch(e){}}}
/* ---------- process tabs, global search, system health ---------- */
function renderProcTabs(){const el=$('procTabs');if(!el)return;el.style.display=(DB.procs.length>1&&!['clog','clogadm','bmrmaster'].includes(currentPage))?'':'none';
 el.innerHTML=DB.procs.map(p=>{const n=DB.alerts.filter(a=>a.status==='Open'&&a.process===p).length;return`<button data-p="${esc(p)}" class="${p===PROC?'on':''}">${esc(p)}${n?`<span class="badge">${n}</span>`:''}</button>`}).join('');
 el.querySelectorAll('button').forEach(b=>b.onclick=()=>setProc(b.dataset.p))}
function setProc(p){if(p===PROC||!DB.procs.includes(p))return;PROC=p;window._bInit=false;repRows=null;qcHist=null;traceRows=null;FS={mode:'draft',draftId:null,no:''};renderProcTabs();refreshAll()}
let _gsT=null;
function wireSearch(){const i=$('gSearch');if(!i||i._w)return;i._w=1;i.addEventListener('input',()=>{clearTimeout(_gsT);_gsT=setTimeout(doSearch,350)});document.addEventListener('click',e=>{if(!e.target.closest('#gResults')&&e.target!==i)$('gResults').classList.add('hidden')})}
async function doSearch(){const q=$('gSearch').value.trim(),box=$('gResults');if(q.length<2){box.classList.add('hidden');return}
 try{const r=await api('GET','/api/search?q='+encodeURIComponent(q));box.innerHTML=r.rows.length?r.rows.map(x=>`<div class="gr" data-no="${esc(x.no)}" data-p="${esc(x.process)}"><b>${esc(x.no)}</b> · ${esc(x.reactor)} · ${esc(x.process)} · ${esc(x.status)}${x.ar?' · A.R. '+esc(x.ar):''}</div>`).join(''):'<div class="gr">No match.</div>';box.classList.remove('hidden');
  box.querySelectorAll('.gr[data-no]').forEach(d=>d.onclick=()=>{box.classList.add('hidden');if(d.dataset.p!==PROC)setProc(d.dataset.p);batchDetail(d.dataset.no)})}catch(e){}}
async function openHealth(){try{const h=await api('GET','/api/system-health');
 const row=(a,b)=>`<tr><td>${a}</td><td><b>${b}</b></td></tr>`;
 openModal(`<h3>System health</h3><table><tbody>${row('Server','<span class="pill g">Online</span>')}${row('Database',h.dbOk?'<span class="pill g">Connected</span> '+esc(h.database)+' ('+h.dbMs+' ms)':'<span class="pill r">Error</span>')}${row('API response (this browser, last call)',LASTMS==null?'—':LASTMS+' ms')}${row('Last saved entry (server)',fmt(h.lastWrite))}${row('Last successful save in this session',LASTSAVE?fmt(LASTSAVE.toISOString()):'—')}${row('Last backup',h.lastBackup?fmt(h.lastBackup):'No backup recorded yet')}${row('Server uptime',h.uptimeMin+' min')}${row('Open alerts',h.openAlerts)}${row('QC results awaiting approval',h.pendingQc)}${row('Handovers awaiting confirmation',h.pendingHandovers)}${row('Batches to verify / to release',h.pendingVerify+' / '+h.pendingRelease)}${row('Signed in as',esc(h.user)+' · '+esc(ROLE_LABEL[h.role]||h.role))}${row('Session','Auto logout after '+cfg().sessionMin+' min of inactivity')}</tbody></table><div class="actions"><button class="btn secondary" onclick="closeModal()">Close</button></div>`)}catch(e){alert(e.message)}}
/* ---------- nav ---------- */
function buildNav(){document.querySelectorAll('#nav button').forEach(b=>{b.style.display=PAGES[ME.role].includes(b.dataset.page)?'block':'none';b.onclick=()=>showPage(b.dataset.page)});
 $('dashNew').style.display=isR(PROD)?'':'none';
 $('matEntry').style.display=isR(PROD)?'':'none';$('readingPanel').style.display=isR(PROD)?'':'none';$('samplePanel').style.display=isR(PROD)?'':'none';
 $('batchForm').style.display=isR(PROD)?'':'none';
 $('healthBtn').style.display=isR('admin','supervisor','qc_supervisor')?'':'none';wireSearch();}
function showPage(p){if(!ME||!PAGES[ME.role].includes(p))return;currentPage=p;
 document.querySelectorAll('.page').forEach(x=>x.classList.add('hidden'));$(p).classList.remove('hidden');if(p==='reports')repRows=null;if(p==='audit')auditRows=null;if(p==='qc')qcHist=null;
 document.querySelectorAll('#nav button').forEach(x=>x.classList.toggle('active',x.dataset.page===p));
 $('pageTitle').textContent={dashboard:'Production Dashboard',batch:'Batch & BMR',handover:'Shift Handover',qc:'QC Samples & Results',materials:'Raw Material Management',reports:'Reports',archive:'BMR Archive',audit:'Audit Trail',settings:'Admin Settings',suggestions:'Suggestions',overtime:'Overtime',users:'User Management'}[p];
 refreshAll();renderNewPage(p);}
function refreshAll(){buildNav();renderProcTabs();fillSelects();renderDash();if(currentPage==='batch'){if(!window._bInit)newDraft();$('stepsView').textContent=cfg().steps;renderDrafts();renderOpen();renderReadings();$('stepsView').textContent=cfg().steps;applyBatchTab();derived()}if(currentPage==='handover')renderHandover();if(currentPage==='qc')renderQC();if(currentPage==='materials')renderMaterials();if(currentPage==='reports')renderReports();if(currentPage==='audit')renderAudit();if(currentPage==='settings'&&typeof mdHome==='function')mdHome()}
/* ---------- helpers ---------- */
function istParts(d){return Object.fromEntries(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Kolkata',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(d).map(x=>[x.type,x.value]))}
function fmt(v){if(!v)return '—';const t=String(v);if(/^\d{4}-\d\d-\d\dT\d\d:\d\d$/.test(t))return t.slice(8,10)+'/'+t.slice(5,7)+'/'+t.slice(0,4)+' '+t.slice(11,16);const d=new Date(v);if(isNaN(d))return '—';const p=istParts(d);return p.day+'/'+p.month+'/'+p.year+' '+p.hour+':'+p.minute}
function nowLocal(){const p=istParts(new Date());return p.year+'-'+p.month+'-'+p.day+'T'+p.hour+':'+p.minute}
const isoText=i=>i||'';
function parseDT(t){return t||''}
const getDT=id=>parseDT($(id).value)||'';
const setDT=(id,iso)=>{$(id).value=isoText(iso)};
function setNow(id){$(id).value=isoText(nowLocal());$(id).dispatchEvent(new Event('change',{bubbles:true}));$(id).dispatchEvent(new Event('blur'))}
function dtOk(ids){for(const id of ids){const el=$(id);if(parseDT(el.value)===null){alert('Date and time must be written as DD/MM/YYYY HH:MM (24-hour), e.g. 11/11/2026 07:30.');el.focus();return false}}return true}
function dtField(id,iso){return `<input id="${id}" class="dt" type="datetime-local" value="${isoText(iso)}"> <button type="button" class="btn small secondary" onclick="setNow('${id}')">Now</button>`}
document.addEventListener('blur',e=>{const t=e.target;if(t&&t.classList&&t.classList.contains('dt'))t.classList.toggle('redin',parseDT(t.value)===null)},true);
function initDT(){document.querySelectorAll('input.dt').forEach(i=>{i.type='datetime-local';i.removeAttribute('placeholder');i.removeAttribute('maxlength');if(i.nextElementSibling&&i.nextElementSibling.dataset&&i.nextElementSibling.dataset.now)return;const b=document.createElement('button');b.type='button';b.className='btn small secondary';b.textContent='Now';b.dataset.now='1';b.style.marginTop='4px';b.onclick=()=>setNow(i.id);i.after(b)})}
const hrs=(a,b)=>{if(!a||!b)return null;const n=(new Date(b)-new Date(a))/36e5;return n>=0?n:null};
const nv=id=>Number($(id).value)||0;
const fh=h=>h<1?Math.round(h*60)+' min':h.toFixed(1)+' h';
const isActive=b=>ACTIVE.includes(b.status);
const activeBatch=r=>DB.batches.find(b=>b.reactor===r&&isActive(b));
const samplesFor=no=>DB.samples.filter(s=>s.no===no&&!s.area);   // batch samples only (not Tank/Other/Column/Flaker)
const rstat=r=>DB.reactors.find(x=>x.reactor===r)||{};
function stage(b){if(b.status==='Hold')return 'On Hold';if(b.status==='Completed')return 'Completed – awaiting verification';if(b.status!=='Running')return b.status;
 if(b.settleStart&&!b.settleEnd)return 'Settling';if(b.settleEnd)return 'Transfer';if(b.reactionStart&&!b.reactionEnd)return 'Reaction';if(b.reactionEnd)return 'Awaiting settling';return 'Charging'}
function lastTemp(b){const r=b.readings||[];return r.length?r[r.length-1]:null}
const tempBad=(t,c=cfg())=>t!==null&&t!==undefined&&(t<c.tempMin||t>c.tempMax);
const p2Bad=(v,c=cfg())=>!!(c.pLabel&&c.pMax&&v!==null&&v!==undefined&&(v<c.pMin||v>c.pMax));
const statPill=s=>({Running:'g',Hold:'a',Completed:'b',Verified:'b',Released:'g',Cancelled:'r'}[s]||'');
function dur(iso){if(!iso)return '';const m=Math.max(0,Math.round((Date.now()-new Date(iso))/6e4));return m<60?m+' min':Math.floor(m/60)+' h '+(m%60)+' min'}
const openAlerts=()=>DB.alerts.filter(a=>a.status==='Open');
const canClose=a=>isR('admin')||(a.roles.split(',').includes(ME.role)&&(a.kind!=='param'||ME.role==='supervisor'));
async function run(fn,msg){try{const r=await fn();await loadState();refreshAll();if(msg)alert(msg);return r}catch(e){alert(e.message)}}
