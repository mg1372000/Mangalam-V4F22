/* Smart BMR step text: {reactor} {choice:A|B} {qty:lo-hi unit} {sum:Comp+Comp|first|last}. Plain script, shares global scope. */
const SM_RE=/\{(reactor|choice|qty|sum)(?::([^{}]*))?\}/g;
function smSamples(no){return DB.samples.filter(s=>s.no===no&&!s.area&&s.status==='Approved'&&s.comps).sort((a,b)=>String(a.sentAt).localeCompare(String(b.sentAt)))}
function smSum(no,arg){const [cs,mode]=String(arg||'').split('|'),parts=cs.split('+').map(x=>x.trim()).filter(Boolean),ss=smSamples(no);if(!ss.length)return null;const s=(mode||'last').trim()==='first'?ss[0]:ss[ss.length-1];
 if(parts.every(p=>s.comps[p]==null))return null;return{v:Math.round(parts.reduce((a,p)=>a+(+s.comps[p]||0),0)*1000)/1000,ar:s.ar,id:s.id,mode:(mode||'last').trim(),parts}}
function smParts(s){let nq=0,nc=0;const out=[];let last=0,m;const t=s.text||'';SM_RE.lastIndex=0;
 while((m=SM_RE.exec(t))){out.push({t:'txt',v:t.slice(last,m.index)});const k=m[1],a=(m[2]||'').trim();
  if(k==='qty')out.push({t:'qty',key:'q'+(++nq),a});else if(k==='choice')out.push({t:'choice',key:'c'+(++nc),a});else out.push({t:k,a});last=m.index+m[0].length}
 out.push({t:'txt',v:t.slice(last)});return out}
const smHist=(i,key)=>{try{return(((E2.d.extra.steps||{})[i]||{}).hist||[]).filter(h=>h.key===key).map(h=>' <s>'+esc(h.value)+'</s>'+CIRC_(h.corr)).join('')}catch(e){return''}};
/* a tank dropdown in a transfer step is entered in the "Receiving tank" box of the step (saved on the batch) */
const smTankChoice=(s,o)=>/transfer|pass the reaction mass|filter.*tank/i.test(String(s.text||''))&&o.length>0&&o.every(x=>list('tanks').includes(x));
/* on-screen text with live controls */
/* F9 rich text: **bold**, *italic*, __underline__, lines starting '- ' (bullet) or '1. ', two leading spaces = indent */
function smRich(t){let h=esc(t);h=h.replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/__(.+?)__/g,'<u>$1</u>').replace(/(^|[^*])\*([^*\n]+?)\*(?!\*)/g,'$1<i>$2</i>');
 h=h.replace(/\n( *)(- |\d+\. )/g,(m,sp,mk)=>'<br>'+'&emsp;'.repeat(sp.length/2|0)+(mk==='- '?'• ':mk)).replace(/\n/g,'<br>');return h}
function smText(s,i,b,vals,ed){return smParts(s).map(p=>{
 if(p.t==='txt')return smRich(p.v);
 if(p.t==='reactor')return`<b class="smv">${esc(b.reactor)}</b>`;
 if(p.t==='choice'){const o=p.a.split('|').map(x=>x.trim()).filter(Boolean),v=vals[p.key]||'';if(smTankChoice(s,o))return b.tank?`<b class="smv">${esc(b.tank)}</b>`:'<span class="sub smv">[choose the receiving tank below]</span>';return`<select class="smin" ${ed?'':'disabled'} onchange="e2Sv(${i},'${p.key}',this.value)"><option value="">select…</option>${o.map(x=>`<option ${v===x?'selected':''}>${esc(x)}</option>`).join('')}</select>`}
 if(p.t==='qty'){const f=(s.fields||[]).find(z=>z.key===p.key)||{},v=vals[p.key]??'',out=v!==''&&e2out(v,f.min,f.max);return`<input class="smin ${out?'redin':''}" type="number" step=".01" ${ed?'':'disabled'} value="${esc(v)}" placeholder="${f.min}–${f.max}" onchange="e2Sv(${i},'${p.key}',this.value)"> <span class="sub">${esc(f.unit||'')} (${f.min}–${f.max})</span>${out?' <span class="red" style="font-size:11px">outside BMR range</span>':''}${smHist(i,p.key)}`}
 if(p.t==='sum'){const r=smSum(b.no,p.a);return r?`<b class="smv" title="${esc(r.parts.join(' + '))} · ${r.mode} sample · A.R. ${esc(r.ar||'')}">${r.v} %</b>`:`<span class="sub smv">[${esc(p.a.split('|')[0])} – waiting for QC result]</span>`}
 return''}).join('')}
/* plain text for print / preview (values filled when known) */
function smPlain(s,b,vals){return smParts(s).map(p=>{if(p.t==='txt')return smRich(p.v);
 if(p.t==='reactor')return'<b>'+esc(b?b.reactor:'reactor')+'</b>';
 if(p.t==='choice'||p.t==='qty'){const v=(vals||{})[p.key]||(p.t==='choice'&&b&&b.tank&&smTankChoice(s,p.a.split('|').map(x=>x.trim()).filter(Boolean))?b.tank:'');if(v!=null&&v!=='')return'<b>'+esc(v)+(p.t==='qty'?' '+esc(((s.fields||[]).find(z=>z.key===p.key)||{}).unit||''):'')+'</b>';return p.t==='choice'?'<u>'+esc(p.a.split('|').map(x=>x.trim()).join(' / '))+'</u>':'<u>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;</u> '+esc(p.a.replace(/^[\d.\-–\s]+/,''))}
 if(p.t==='sum'){const r=b?smSum(b.no,p.a):null;return r?'<b>'+r.v+' %</b>':'<u>&nbsp;&nbsp;&nbsp;&nbsp;</u> %'}return''}).join('')}
/* editor: insert marker buttons */
function smBtns(i){return`<span class="sub">Insert: <button class="btn secondary sm" onclick="smIns(${i},'reactor')">Reactor</button> <button class="btn secondary sm" onclick="smIns(${i},'choice')">Dropdown</button> <button class="btn secondary sm" onclick="smIns(${i},'qty')">Quantity</button> <button class="btn secondary sm" onclick="smIns(${i},'sum')">Sum of QC results</button></span>`}
function smIns(i,k){const st=BM.data.steps[i];let m='';
 if(k==='reactor')m='{reactor}';
 else if(k==='choice'){const o=prompt('Dropdown options, separated by | (example: SF-301F|SF-302F)');if(!o)return;m='{choice:'+o.trim()+'}'}
 else if(k==='qty'){const o=prompt('Quantity with limits and unit (example: 10000-12000 kg)');if(!o)return;m='{qty:'+o.trim()+'}'}
 else{const comps=(typeof MLX!=='undefined'&&MLX)?MLX.qc.filter(x=>x.active).map(x=>x.name):[];const o=prompt('QC components to add together, joined with + (example: Tricyclene+Camphene)'+(comps.length?'\nAvailable: '+comps.join(', '):''));if(!o)return;const w=confirm('OK = LAST approved sample of the batch\nCancel = FIRST approved sample');m='{sum:'+o.trim()+'|'+(w?'last':'first')+'}'}
 st.text=(st.text||'')+(st.text&&!/\s$/.test(st.text)?' ':'')+m;bmDraw()}
/* Isomerisation yield worksheet A-F: B from the FIRST sample, E from the LAST sample */
const SM_FEED=['Alpha Pinene','Beta Pinene','Tricyclene','Camphene'],SM_TC=['Tricyclene','Camphene'];
function smYield(b){const ss=DB.samples.filter(s=>s.no===b.no&&!s.area&&s.comps&&['Pending Approval','Approved'].includes(s.status)).sort((a,c)=>String(a.sentAt).localeCompare(String(c.sentAt)));
 const sum=(s,ps)=>s?Math.round(ps.reduce((a,p)=>a+(+s.comps[p]||0),0)*1000)/1000:null;
 const A=b.batchSize||null,Bv=sum(ss[0],SM_FEED),D=b.finalQty||b.quantity||null,Ev=sum(ss[ss.length-1],SM_TC);
 const C=A&&Bv!=null?Math.round(A*Bv)/100:null,F=D&&Ev!=null?Math.round(D*Ev)/100:null,Y=C&&F!=null?Math.round(F/C*10000)/100:null,lim=cfgOf(b.process).yieldMin;
 const r=(k,l,v,u)=>`<tr><td><b>${k}</b></td><td class="l">${l}</td><td>${v==null?'—':v} ${v==null?'':u}</td></tr>`;
 return`<div class="panel"><b>Yield worksheet</b> <span class="pill ${Y==null?'':Y>=lim?'g':'r'}">${Y==null?'Awaiting data':Y+' %'}</span> <span class="sub">Limit: T+C NLT ${lim} %</span>
 <div class="tw"><table><tbody>${r('A','Batch size (charged Alpha Pinene)',A,'Kg')}${r('B','% of (α + β + T + C) in feed – first QC sample',Bv,'%')}${r('C','Quantity of (α+β+T+C) in feed = A × B ÷ 100',C,'Kg')}${r('D','Quantity manufactured',D,'Kg')}${r('E','% of T+C in final – last QC sample',Ev,'%')}${r('F','Quantity of T+C transferred = D × E ÷ 100',F,'Kg')}${r('','Yield = F ÷ C × 100',Y,'%')}</tbody></table></div><div class="sub">Filled from the QC results by the system. Provisional until the last sample is approved.</div></div>`}
const _ef96=e2Final;e2Final=function(b,ed,can,closed){const h=_ef96(b,ed,can,closed);if(b.process!=='Isomerisation')return h;const t='</h3>';const k=h.indexOf(t);return k<0?h:h.slice(0,k+t.length)+smYield(b)+h.slice(k+t.length)};
