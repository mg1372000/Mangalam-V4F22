/* SECTION: HR Foundation UI  VERSION: 1.0
   HR company and employee master. Employee designation is job data; application role is permissions. */
let HR_COMPANIES=[],HR_EMPLOYEES=[];
function hrField(label,id,type='text',extra=''){return `<div class="field"><label>${label}</label><input id="${id}" type="${type}" ${extra}></div>`}
async function renderHRPage(){
 const root=$('hr'); if(!root)return;
 if(ME.role==='employee'){
  root.innerHTML='<div class="heading"><div><div class="eyebrow">EMPLOYEE SELF SERVICE</div><h2>My Employee Profile</h2></div></div><div class="panel" id="hrSelfProfile">Loading profile…</div>';
  const d=await api('GET','/api/hr/me'),e=d.employee;
  if(!e){$('hrSelfProfile').innerHTML='<div class="sub">Your employee record is not linked yet. Please contact HR.</div>';return}
  $('hrSelfProfile').innerHTML=`<div class="kv">${[['Employee name',e.name],['Employee ID',e.employeeNo],['Company',e.companyName+' ('+e.companyCode+')'],['Designation (job title)',e.designation],['Application role (permissions)',ROLE_LABEL[e.applicationRole]||e.applicationRole],['Department',e.department],['Plant',e.plant],['Joining date',e.joiningDate],['Employment status',e.status],['Email',e.email],['Phone',e.phone]].map(([k,v])=>`<div><span>${esc(k)}</span>${esc(v||'—')}</div>`).join('')}</div>`;
  return;
 }
 const data=await Promise.all([api('GET','/api/hr/companies'),api('GET','/api/hr/employees')]);
 HR_COMPANIES=data[0].companies||[];HR_EMPLOYEES=data[1].employees||[];
 root.innerHTML=`<div class="heading"><div><div class="eyebrow">HUMAN RESOURCES</div><h2>HR Management</h2><div class="sub">Company-specific employee numbering, individual login accounts, employment status and append-only employment history.</div></div></div>
 <div class="panel"><h3>Company master</h3><div class="formgrid">${hrField('Company name','hrCompanyName')}${hrField('Company code (2–12 characters)','hrCompanyCode')}</div><div class="actions"><button class="btn" onclick="hrAddCompany()">Add company</button></div><div class="sub" style="margin-top:8px">${HR_COMPANIES.map(c=>esc(c.code)+' — '+esc(c.name)+(c.active?'':' (inactive)')).join(' · ')||'No companies created yet.'}</div></div>
 <div class="panel"><h3>Add employee and individual login</h3><div class="sub">The employee receives one company-specific ID. The application role controls permissions; designation is only the job title.</div><div class="formgrid">
 <div class="field"><label>Company</label><select id="hrCompanySelect"><option value="">Select company</option>${HR_COMPANIES.filter(c=>c.active).map(c=>`<option value="${c.id}">${esc(c.name)} (${esc(c.code)})</option>`).join('')}</select></div>
 ${hrField('Employee full name','hrEmpName')}${hrField('Login ID','hrLoginId')}${hrField('Temporary password (8+ characters, letters and digits)','hrTempPassword','password')}
 ${hrField('Designation / job title','hrDesignation')}${hrField('Department','hrDepartment')}${hrField('Plant / location','hrPlant')}${hrField('Email','hrEmail','email')}${hrField('Phone','hrPhone','tel')}${hrField('Joining date','hrJoiningDate','date',`value="${new Date().toISOString().slice(0,10)}"`)}
 <div class="field"><label>Application role (permissions)</label><select id="hrAppRole"><option value="employee">Employee — no production permissions</option><option value="operator">Production Operator</option><option value="supervisor">Production Supervisor</option><option value="qc">QC Operator</option><option value="qc_supervisor">QC Supervisor</option><option value="manager">Manager</option><option value="qa">Quality Assurance</option></select></div>
 </div><div class="actions"><button class="btn" onclick="hrAddEmployee()">Create employee and login</button></div></div>
 <div class="panel"><h3>Link an existing production login</h3><div class="sub">Use this for current production users so they keep their existing login and application role. Linking does not change their permissions.</div><div class="formgrid">
 <div class="field"><label>Existing login ID</label><input id="hrLinkLogin"></div><div class="field"><label>Company</label><select id="hrLinkCompany"><option value="">Select company</option>${HR_COMPANIES.filter(c=>c.active).map(c=>`<option value="${c.id}">${esc(c.name)} (${esc(c.code)})</option>`).join('')}</select></div>
 ${hrField('Employee full name','hrLinkName')}${hrField('Designation / job title','hrLinkDesignation')}${hrField('Department','hrLinkDepartment')}${hrField('Plant / location','hrLinkPlant')}${hrField('Email','hrLinkEmail','email')}${hrField('Phone','hrLinkPhone','tel')}${hrField('Joining date','hrLinkJoiningDate','date',`value="${new Date().toISOString().slice(0,10)}"`)}
 </div><div class="actions"><button class="btn secondary" onclick="hrLinkExisting()">Link existing login</button></div></div>
 <div class="panel"><h3>Employee register</h3><div class="tw" id="hrEmployeeTable"></div></div>`;
 hrRenderEmployeeTable();
}
async function hrAddCompany(){
 const name=$('hrCompanyName').value.trim(),code=$('hrCompanyCode').value.trim();
 try{await api('POST','/api/hr/companies',{name,code});await renderHRPage()}catch(e){alert(e.message)}
}
async function hrLinkExisting(){
 const body={userId:$('hrLinkLogin').value,companyId:$('hrLinkCompany').value,name:$('hrLinkName').value,
  designation:$('hrLinkDesignation').value,department:$('hrLinkDepartment').value,plant:$('hrLinkPlant').value,
  email:$('hrLinkEmail').value,phone:$('hrLinkPhone').value,joiningDate:$('hrLinkJoiningDate').value};
 try{const r=await api('POST','/api/hr/employees/link-existing',body);alert('Existing login linked. Employee ID: '+r.employeeNo);await loadState();await renderHRPage()}catch(e){alert(e.message)}
}
async function hrAddEmployee(){
 const body={companyId:$('hrCompanySelect').value,name:$('hrEmpName').value,userId:$('hrLoginId').value,
  temporaryPassword:$('hrTempPassword').value,designation:$('hrDesignation').value,department:$('hrDepartment').value,
  plant:$('hrPlant').value,email:$('hrEmail').value,phone:$('hrPhone').value,joiningDate:$('hrJoiningDate').value,
  applicationRole:$('hrAppRole').value};
 try{const r=await api('POST','/api/hr/employees',body);alert('Employee created. Employee ID: '+r.employeeNo+'. The employee must change the temporary password at first login.');await loadState();await renderHRPage()}catch(e){alert(e.message)}
}
function hrRenderEmployeeTable(){
 const el=$('hrEmployeeTable');if(!el)return;
 el.innerHTML=`<table><thead><tr><th>Employee ID</th><th>Name</th><th>Company</th><th>Designation</th><th>Department</th><th>Status</th><th>Actions</th></tr></thead><tbody>${HR_EMPLOYEES.map(e=>`<tr><td>${esc(e.employeeNo)}</td><td>${esc(e.name)}<div class="sub">${esc(e.userId)}</div></td><td>${esc(e.companyName)}</td><td>${esc(e.designation||'—')}</td><td>${esc(e.department||'—')}</td><td>${e.status==='Active'?'<span class="pill g">Active</span>':'<span class="pill r">Former</span>'}</td><td><button class="btn small secondary" onclick="hrHistory('${esc(e.userId)}')">History</button> ${e.status==='Active'?'<button class="btn small warn" onclick="hrResign(\''+esc(e.userId)+'\')">Mark former</button>':'<button class="btn small secondary" onclick="hrRejoin(\''+esc(e.userId)+'\')">Rejoin</button>'}</td></tr>`).join('')}</tbody></table>`;
}
async function hrHistory(uid){
 try{const d=await api('GET','/api/hr/employees/'+encodeURIComponent(uid)+'/history');
 openModal(`<h3>Employment history · ${esc(uid)}</h3><div class="tw"><table><thead><tr><th>Date</th><th>Event</th><th>Company</th><th>Employee ID</th><th>Designation</th><th>Department</th><th>Remarks</th><th>Recorded by</th></tr></thead><tbody>${(d.history||[]).map(h=>`<tr><td>${esc(h.date)}</td><td>${esc(h.event)}</td><td>${esc(h.companyName)}</td><td>${esc(h.employeeNo)}</td><td>${esc(h.designation)}</td><td>${esc(h.department)}</td><td>${esc(h.remarks)}</td><td>${esc(h.recordedBy)}</td></tr>`).join('')}</tbody></table></div><div class="actions"><button class="btn" onclick="closeModal()">Close</button></div>`)}catch(e){alert(e.message)}
}
async function hrResign(uid){
 const d=prompt('Resignation / last working date (YYYY-MM-DD):');if(!d)return;
 const remarks=prompt('Remarks (optional):')||'';
 if(!confirm('Mark this employee as Former?'))return;
 try{await api('POST','/api/hr/employees/'+encodeURIComponent(uid)+'/resign',{resignationDate:d,remarks});await renderHRPage()}catch(e){alert(e.message)}
}
async function hrRejoin(uid){
 const e=HR_EMPLOYEES.find(x=>x.userId===uid);if(!e)return;
 const company=prompt('Enter company ID for rejoining:\n'+HR_COMPANIES.filter(c=>c.active).map(c=>c.id+': '+c.name+' ('+c.code+')').join('\n'));
 if(!company)return;
 const joiningDate=prompt('Rejoining date (YYYY-MM-DD):');if(!joiningDate)return;
 const remarks=prompt('Remarks (optional):')||'';
 try{await api('POST','/api/hr/employees/'+encodeURIComponent(uid)+'/rejoin',{companyId:company,joiningDate,designation:e.designation,department:e.department,remarks});await renderHRPage()}catch(err){alert(err.message)}
}
PAGES.hr=['hr'];PAGES.employee=['hr'];
const _hrRenderNewPage=renderNewPage;
renderNewPage=function(p){if(p==='hr'){renderHRPage().catch(e=>alert(e.message));return}_hrRenderNewPage(p)};
const _hrShowPage=showPage;
showPage=function(p){_hrShowPage(p);if(p==='hr')$('pageTitle').textContent=ME&&ME.role==='employee'?'My Employee Profile':'HR Management'};
