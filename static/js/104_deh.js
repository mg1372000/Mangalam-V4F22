/* F22: Dehydrogenation screen as in the approved draft (BMR/CAM/24): source batches with QC, one copper oxide table, reaction readings with
   operator sign, IBO sample rounds with the highlighted loading matrix, xylene block and the yield worksheet. Only the operator signs these rows. */
function dehIs(b){return !!b&&b.process==='Dehydrogenation'&&!!E2.no}
function dehD(){return ((E2.d&&E2.d.extra)||{}).deh||{}}
function dehQc(){return ((E2.d&&E2.d.deh)||{}).srcQc||{}}
function dehSigBtn(target,sg,can){return sg?e2Who(sg):(can?`<button class="btn sgn sm" onclick="e2Sign('${target}','operator')">Sign</button>`:'<span class="sub">–</span>')}
const _dehSrc=e2Sources;
e2Sources=function(nw,b,ed){return (!nw&&dehIs(b))?'':_dehSrc(nw,b,ed)};
const _dehTbl=e2TblOne;
e2TblOne=function(t,b,ed,can){if(dehIs(b)&&t.id==='t2')return'';return _dehTbl(t,b,ed,can)};
function dehSources(b,ed,can){const S=b.sources||[],q=dehQc(),sg=dehD().sign_src||{};let tot=0;S.forEach(s=>tot+=+s.kg||0);
 const bad=tot&&(tot<8000||tot>12000);
 const rows=S.map((s,i)=>{const c=q[s.src]||{};return`<tr><td class="l">${esc(s.src||'–')}</td><td>${esc(s.kg||'')}</td><td>${c.ibo!=null?esc(c.ibo):'–'}</td><td>${c.cam!=null?esc(c.cam):'–'}</td><td>${c.xy!=null?esc(c.xy):'–'}</td><td>${esc(c.ar||'')}</td><td>${dehSigBtn('src:'+i,sg[i],can&&s.src&&s.kg>0)}</td></tr>`}).join('');
 return`<div class="panel"><b>Source batches from R-501</b> <span class="sub">dewatered material. The last QC result of each batch is used for the yield. The operator signs each row.</span>
 <div class="tw"><table><thead><tr><th class="l">Saponification batch</th><th>Quantity kg</th><th>IBO %</th><th>Camphor %</th><th>Xylene %</th><th>QC A.R. no.</th><th>Operator sign</th></tr></thead><tbody>${rows||'<tr><td colspan="7" class="sub">No batch added yet.</td></tr>'}</tbody></table></div>
 <div class="${bad?'red':'sub'}" style="margin-top:6px">Total ${tot?tot.toLocaleString('en-IN'):'–'} kg · ${bad?'outside the BMR range ':'range '}8000–12000 kg.</div>${_dehSrc(false,b,ed)}</div>`}
async function dehSetKey(key,value,label){value=String(value||'').trim();if(!value)return;const old=(dehD()[key]||{}).value;
 if(old&&old!==value){const o=await ask('Correct '+label,[{id:'reason',label:'Reason for the correction (mandatory)',type:'textarea',required:true},SIGN],'Submit correction','Recorded now: <b>'+esc(old)+'</b>. The wrong entry stays visible in the correction list.');if(!o)return e2Draw();return e2Post('entry',{op:'dehSet',key,value,reason:o.reason,secret:o.password})}
 if(old===value)return;return e2Post('entry',{op:'dehSet',key,value})}
function dehXyArPanel(b,ed,can){const v=(dehD().xyAr||{}).value||'';
 return`<div class="panel"><div class="arrow"><label>A.R. / batch no. of Xylene <input class="e2t" ${ed?'':'disabled'} value="${esc(v)}" onchange="dehSetKey('xyAr',this.value,'A.R. / batch no. of Xylene')"></label><span class="${v?'sub':'red'}">${v?'Recorded with the operator sign.':'Required before the operator can sign step 4.'}</span></div></div>`}
function dehCuoCopy(i,b,ed,can){const t=(E2.md.tables||[]).find(x=>x.id==='t3');if(!t)return'';let h=_dehTbl(t,b,ed,can);
 h=h.split('id="lg_t3_').join('id="lg'+i+'_t3_').replace(/e2LogAdd\('t3',(\d+)\)/,`dehLogAdd(${i},$1)`);
 const def=i===8?'Fresh':'Spent';h=h.replace('id="lg'+i+'_t3_1" class="e2t"','id="lg'+i+'_t3_1" class="e2t" value="'+def+'"');
 return h.replace('<b>','<b>(same table as under step 4) ')}
const _dehAdd=e2LogAdd;
function dehCheckRow(v){if(!String(v[1]||'').trim()||!/^(fresh|spent)$/i.test(String(v[1]).trim()))return'Type must be Fresh or Spent.';if(!String(v[2]||'').trim())return'Enter the A.R. / batch no. of the catalyst.';if(!(+v[3]>0))return'Enter the CuO quantity in kg.';return''}
e2LogAdd=function(id,n){const b=e2b();if(!dehIs(b)||id!=='t3')return _dehAdd(id,n);const v=[];for(let j=0;j<n;j++)v.push($('lg_'+id+'_'+j).value);dehLogPost(v)};
function dehLogAdd(i,n){const v=[];for(let j=0;j<n;j++)v.push($('lg'+i+'_t3_'+j).value);dehLogPost(v)}
function dehLogPost(v){if(!String(v[0]||'').trim())v[0]=fmt(nowLocal());const e=dehCheckRow(v);if(e)return alert(e);v[1]=/^f/i.test(v[1].trim())?'Fresh':'Spent';{const body={op:'logAdd',table:'t3',values:v};body.rid=e2RidFor(E2.no,'add:log:t3',body);e2Post('entry',body,{id:e2Did('add:log:t3',body),label:'New row in Dehydrogenation log'})}}
function dehRdHint(rows){const ok=rows.filter(r=>r.at).map(r=>new Date(String(r.at).replace(' ','T')).getTime()).filter(x=>!isNaN(x));let h='';
 if(ok.length>1){const hr=(Math.max(...ok)-Math.min(...ok))/36e5,bad=hr<6||hr>8;h=`Total reaction time <b class="${bad?'red':''}">${hr.toFixed(1)} h</b> (limit 6–8 h).`}else h='Total reaction time is calculated from the readings: 6–8 h.';
 return`<div class="sub" style="margin:4px 0 8px">Reading every 2 hours · temperature 194 ± 4 °C (190–198) · pressure 0.1–0.5 kg/cm². ${h}</div>`}
function dehRounds(b){return samplesFor(b.no).filter(x=>/IBO check/i.test(String(x.sentRemark||'')+' '+(x.purposeLabel||''))).sort((x,y)=>(x.sentAt>y.sentAt?1:x.sentAt<y.sentAt?-1:x.id-y.id))}
function dehRowHit(lbl,v){const m=String(lbl).replace(/\s/g,'').replace(/%/g,'');if(/^>/.test(m))return v>+m.slice(1);const r=/^(\d+(?:\.\d+)?)to(\d+(?:\.\d+)?)$/.exec(m);return r?(v>+r[1]&&v<=+r[2]):false}
function dehRoundsPanel(b,ed,can){const rs=dehRounds(b),last=[...rs].reverse().find(x=>x.comps&&x.comps.IBO!=null&&x.comps.IBO!==''),iv=last?+last.comps.IBO:null,t=(E2.md.tables||[]).find(x=>x.id==='t2');
 const lim=+(cfgOf(b.process).specLimit||5);
 const rows=rs.map((x,i)=>{const v=x.comps&&x.comps.IBO!=null&&x.comps.IBO!==''?+x.comps.IBO:null;return`<tr><td>${i+1}</td><td>${esc(fmt(x.sentAt))}</td><td>${esc(x.ar||'waiting')}</td><td class="${v!=null&&v>=lim?'red':''}">${v!=null?v:(x.status==='Sent'?'waiting for QC':'–')}</td></tr>`}).join('');
 const mat=t?`<div class="tw"><table><thead><tr>${t.columns.map(c=>`<th>${esc(c.label)}</th>`).join('')}</tr></thead><tbody>${t.rows.map(r=>{const hit=iv!=null&&iv>=lim&&dehRowHit(r[0],iv);return`<tr${hit?' style="background:var(--cur,#fff6d6);font-weight:600"':''}><td>${esc(r[0])}${hit?' ◀ suggested':''}</td>${r.slice(1).map(c=>`<td>${esc(c)}</td>`).join('')}</tr>`}).join('')}</tbody></table></div>`:'';
 return`<div class="panel"><b>QC samples for IBO</b> <span class="sub">first after 6–8 hours, then every 6 hours · IBO should be below ${lim} % · shared by steps 7 and 11</span>
 <div class="tw"><table><thead><tr><th>Round</th><th>Sent</th><th>A.R. no.</th><th>IBO %</th></tr></thead><tbody>${rows||'<tr><td colspan="4" class="sub">No sample sent yet.</td></tr>'}</tbody></table></div>
 ${ed?'<button class="btn small" onclick="dehAddRound()">Add sample round</button> ':''}<span class="sub">A.R. no. and IBO % come from QC automatically.</span>
 <div style="margin-top:8px"><b>${esc(t?t.name:'Table 2')}</b> <span class="sub">suggested row for the latest IBO % (${iv==null?'no result yet':iv+' %'})</span></div>${mat}</div>`}
async function dehAddRound(){try{await api('POST','/api/batches/'+encodeURIComponent(E2.no)+'/samples',{sentAt:nowLocal(),purpose:'inprocess',remark:'[Sample] IBO check'});await loadState();e2Flash('Sample sent to QC');e2Draw()}catch(e){alert(e.message)}}
function dehXylPanel(b,ed,can){const ss=samplesFor(b.no).filter(x=>/GC after cooling|Xylene check/i.test(String(x.sentRemark||''))).sort((x,y)=>(x.sentAt>y.sentAt?1:x.sentAt<y.sentAt?-1:x.id-y.id)),s=ss[ss.length-1],D=dehD();
 let size=0;(b.sources||[]).forEach(z=>size+=+z.kg||0);
 const xy=s&&s.comps&&s.comps.Xylene!=null&&s.comps.Xylene!==''?+s.comps.Xylene:null,low=xy!=null&&xy<30,need=low?size*(30-xy)/70:0;
 const kg=(D.xylKg||{}).value||'',ar=(D.xylAr||{}).value||'';
 const rec=low?`<div class="arrow"><label>Recovered xylene charged (kg) <input class="e2t" type="number" step="any" ${ed?'':'disabled'} value="${esc(kg)}" onchange="dehSetKey('xylKg',this.value,'recovered xylene kg')"></label><label>A.R. / batch no. <input class="e2t" ${ed?'':'disabled'} value="${esc(ar)}" onchange="dehSetKey('xylAr',this.value,'recovered xylene A.R. / batch no.')"></label></div>`:'';
 return`<div class="panel"><b>Xylene content</b> <span class="sub">from QC (GC sample of step 12)</span><table><tbody>
 <tr><td>QC A.R. no.</td><td>${s?esc(s.ar||'waiting for QC'):'<span class="sub">No GC sample sent yet. Send it from the Samples tab.</span>'}</td></tr>
 <tr><td>Xylene %</td><td class="${low?'red':''}">${xy!=null?xy+' <span class="sub">'+(low?'below 30 %':'within limit')+'</span>':'–'}</td></tr>
 <tr><td>Xylene to be charged = Batch size × (30 − % xylene) ÷ (100 − 30)</td><td>${xy==null?'–':(low?`<b>${Math.round(need).toLocaleString('en-IN')} kg</b> of recovered xylene from T-600T1`:'0 kg <span class="sub">not required</span>')}</td></tr></tbody></table>${rec}</div>`}
function dehAfter(i,b,ed,can){if(!dehIs(b))return'';
 if(i===1)return dehSources(b,ed,can);
 if(i===3)return dehXyArPanel(b,ed,can);
 if(i===8||i===9)return dehCuoCopy(i,b,ed,can);
 if(i===6||i===10)return dehRoundsPanel(b,ed,can);
 if(i===12)return dehXylPanel(b,ed,can);
 return''}
const _dehYield=f1Yield;
f1Yield=function(b,ed,can,closed){const h=_dehYield(b,ed,can,closed);if(!dehIs(b))return h;
 const A=b.yieldE,B=b.yieldG,Y=b.yield,f=v=>v==null||v===''?'–':(+v).toFixed(2)+' %';
 return`<div class="panel"><b>Yield worksheet</b><table><tbody>
 <tr><td><b>A</b> % of (IBO + Camphor) in feed, weighted by kg <span class="sub">= Σ[(IBO + Camphor) ÷ (100 − Xylene) × 100 × kg] ÷ Σ kg, last QC sample of each R-501 batch</span></td><td>${f(A)}</td></tr>
 <tr><td><b>B</b> % of Camphor in final <span class="sub">= Camphor ÷ (100 − Xylene) × 100, last QC sample of this batch</span></td><td>${f(B)}</td></tr>
 <tr><td><b>Yield</b> = B ÷ A × 100</td><td class="${Y!=null&&Y<75?'red':''}"><b>${Y==null?'–':(+Y).toFixed(1)+' %'}</b></td></tr></tbody></table>
 <div class="sub">Limit: NLT 75 %. Provisional until the last sample is approved.</div></div>`+h};
