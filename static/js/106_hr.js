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
  const at=await api('GET','/api/hr/attendance/mine');
  $('hrSelfProfile').insertAdjacentHTML('beforeend',`<h3 style="margin-top:18px">My attendance</h3><div class="tw"><table><thead><tr><th>Date</th><th>Status</th><th>In</th><th>Out</th><th>Hours</th><th>Approval</th></tr></thead><tbody>${(at.rows||[]).map(x=>`<tr><td>${esc(x.date)}</td><td>${esc(x.status)}</td><td>${esc(x.checkIn||'—')}</td><td>${esc(x.checkOut||'—')}</td><td>${esc(x.hours)}</td><td>${esc(x.approvalStatus)}</td></tr>`).join('')}</tbody></table></div>`);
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
 <div class="panel"><h3>Organisation, holidays, policies and shifts</h3><div class="field"><label>Company</label><select id="hrOrgCompany" onchange="hrLoadOrg()"><option value="">Select company</option>${HR_COMPANIES.filter(c=>c.active).map(c=>`<option value="${c.id}">${esc(c.name)} (${esc(c.code)})</option>`).join('')}</select></div>
 <div id="hrOrgContent" class="sub">Select a company to manage its departments, designations, holidays, policies and shifts.</div></div>
 <div class="panel"><h3>Attendance entry</h3><div class="sub">Only HR/Admin can enter attendance. Manual and Excel entries are saved as Pending until reviewed.</div><div class="formgrid">
 <div class="field"><label>Company</label><select id="hrAttendanceCompany"><option value="">Select company</option>${HR_COMPANIES.filter(c=>c.active).map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join('')}</select></div>
 ${hrField('Employee ID','hrAttendanceEmp')}${hrField('Date','hrAttendanceDate','date',`value="${new Date().toISOString().slice(0,10)}"`)}
 <div class="field"><label>Attendance status</label><select id="hrAttendanceStatus"><option>Present</option><option>Absent</option><option>Half Day</option><option>Leave</option><option>Weekly Off</option><option>Holiday</option></select></div>
 ${hrField('Check-in (HH:MM)','hrAttendanceIn','time')}${hrField('Check-out (HH:MM)','hrAttendanceOut','time')}${hrField('Remarks','hrAttendanceRemarks')}
 </div><div class="actions"><button class="btn" onclick="hrAddAttendance()">Save attendance as pending</button><button class="btn secondary" onclick="dl('/api/hr/attendance/template','Mangalam_HR_Attendance_Template.xlsx')">Download Excel template</button></div></div>
 <div class="panel"><h3>Bulk Excel attendance upload</h3><div class="sub">.xlsx files only, up to 5 MB. Common machine headers are recognized. If a machine uses unusual headers, provide a JSON column map using canonical keys: employeeNo, userId, date, status, checkIn, checkOut, shift, remarks.</div><div class="formgrid"><div class="field"><label>Company</label><select id="hrImportCompany"><option value="">Select company</option>${HR_COMPANIES.filter(c=>c.active).map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join('')}</select></div><div class="field"><label>Excel workbook</label><input id="hrAttendanceFile" type="file" accept=".xlsx"></div><div class="field"><label>Optional machine column mapping (JSON)</label><textarea id="hrColumnMap" rows="2" placeholder='{"employeeNo":"Badge Number","date":"Punch Date","status":"Attendance Status"}'></textarea></div></div><div class="actions"><button class="btn" onclick="hrUploadAttendance()">Upload attendance</button></div><div id="hrImportResult" class="sub"></div></div>
 <div class="panel"><h3>Pending attendance review</h3><div class="actions"><button class="btn secondary small" onclick="hrLoadPending()">Refresh pending records</button></div><div class="tw" id="hrPendingTable"></div></div>
 <div class="panel"><h3>Employee register</h3><div class="tw" id="hrEmployeeTable"></div></div>`;
 hrRenderEmployeeTable();hrLoadPending();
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
async function hrLoadOrg(){
 const cid=$('hrOrgCompany').value;if(!cid)return;
 try{
  const [o,h,p,sh]=await Promise.all([api('GET','/api/hr/org/'+cid),api('GET','/api/hr/holidays/'+cid),api('GET','/api/hr/policies/'+cid),api('GET','/api/hr/shifts/'+cid)]);
  const deps=o.departments||[],des=o.designations||[],shifts=sh.shifts||[];
  const options=(items,ph)=>'<option value="">'+ph+'</option>'+items.map(x=>`<option value="${x.id}">${esc(x.name||x.code)}</option>`).join('');
  $('hrOrgContent').innerHTML=`<div class="formgrid">
   <div class="field"><label>Add department</label><input id="hrDeptName"><button class="btn small" onclick="hrAddDepartment()">Add department</button></div>
   <div class="field"><label>Add sub-department under</label><select id="hrSubParent">${options(deps.filter(x=>!x.parentId),'Select parent department')}</select><input id="hrSubName" placeholder="Sub-department name"><button class="btn small" onclick="hrAddDepartment(true)">Add sub-department</button></div>
   <div class="field"><label>Add designation</label><input id="hrDesName"><button class="btn small" onclick="hrAddDesignation()">Add designation</button></div>
   <div class="field"><label>Add company holiday</label><input id="hrHolidayName" placeholder="Holiday name"><input id="hrHolidayDate" type="date"><select id="hrHolidayType"><option>Public</option><option>Company</option><option>Optional</option></select><button class="btn small" onclick="hrAddHoliday()">Add holiday</button></div>
   <div class="field"><label>Add company policy</label><input id="hrPolicyTitle" placeholder="Policy title"><textarea id="hrPolicyBody" rows="2" placeholder="Policy text"></textarea><input id="hrPolicyFrom" type="date"><label><input id="hrPolicyAck" type="checkbox"> Acknowledgement required</label><button class="btn small" onclick="hrAddPolicy()">Publish policy</button></div>
   <div class="field"><label>Add shift</label><input id="hrShiftCode" placeholder="Code"><input id="hrShiftName" placeholder="Shift name"><input id="hrShiftStart" type="time"><input id="hrShiftEnd" type="time"><input id="hrShiftBreak" type="number" min="0" max="720" value="0" placeholder="Break minutes"><button class="btn small" onclick="hrAddShift()">Add shift</button></div>
  </div>
  <div class="sectiontitle">Department hierarchy</div><div class="sub">${deps.map(x=>esc(x.name)+(x.parentId?' (sub-department)':'')).join(' · ')||'No departments yet.'}</div>
  <div class="sectiontitle">Designations</div><div class="sub">${des.map(x=>esc(x.name)).join(' · ')||'No designations yet.'}</div>
  <div class="sectiontitle">Company holidays</div><div class="sub">${(h.holidays||[]).map(x=>esc(x.date)+' — '+esc(x.name)).join(' · ')||'No holidays configured.'}</div>
  <div class="sectiontitle">Policies</div><div class="sub">${(p.policies||[]).map(x=>esc(x.title)+(x.ackRequired?' (acknowledgement required)':'')).join(' · ')||'No active policies.'}</div>
  <div class="sectiontitle">Shift definitions</div><div class="sub">${shifts.map(x=>esc(x.code)+' — '+esc(x.name)+' ('+esc(x.start)+'–'+esc(x.end)+')').join(' · ')||'No shifts configured.'}</div>`;
 }catch(e){alert(e.message)}
}
async function hrAddDepartment(sub=false){
 const cid=$('hrOrgCompany').value,name=$(sub?'hrSubName':'hrDeptName').value.trim(),parentId=sub?$('hrSubParent').value:null;
 try{await api('POST','/api/hr/departments',{companyId:cid,name,parentId});await hrLoadOrg()}catch(e){alert(e.message)}
}
async function hrAddDesignation(){
 try{await api('POST','/api/hr/designations',{companyId:$('hrOrgCompany').value,name:$('hrDesName').value});await hrLoadOrg()}catch(e){alert(e.message)}
}
async function hrAddHoliday(){
 try{await api('POST','/api/hr/holidays',{companyId:$('hrOrgCompany').value,name:$('hrHolidayName').value,date:$('hrHolidayDate').value,type:$('hrHolidayType').value});await hrLoadOrg()}catch(e){alert(e.message)}
}
async function hrAddPolicy(){
 try{await api('POST','/api/hr/policies',{companyId:$('hrOrgCompany').value,title:$('hrPolicyTitle').value,body:$('hrPolicyBody').value,effectiveFrom:$('hrPolicyFrom').value,ackRequired:$('hrPolicyAck').checked});await hrLoadOrg()}catch(e){alert(e.message)}
}
async function hrAddShift(){
 try{await api('POST','/api/hr/shifts',{companyId:$('hrOrgCompany').value,code:$('hrShiftCode').value,name:$('hrShiftName').value,start:$('hrShiftStart').value,end:$('hrShiftEnd').value,breakMinutes:$('hrShiftBreak').value});await hrLoadOrg()}catch(e){alert(e.message)}
}
async function hrAddAttendance(){
 const body={companyId:$('hrAttendanceCompany').value,employeeNo:$('hrAttendanceEmp').value,date:$('hrAttendanceDate').value,
  status:$('hrAttendanceStatus').value,checkIn:$('hrAttendanceIn').value,checkOut:$('hrAttendanceOut').value,remarks:$('hrAttendanceRemarks').value};
 try{const r=await api('POST','/api/hr/attendance/manual',body);alert('Attendance saved as Pending. Record #'+r.id);await hrLoadPending()}catch(e){alert(e.message)}
}
async function hrUploadAttendance(){
 const file=$('hrAttendanceFile').files[0];if(!file)return alert('Choose an .xlsx file.');
 const companyId=$('hrImportCompany').value;if(!companyId)return alert('Select the company.');
 let columnMap={};const raw=$('hrColumnMap').value.trim();if(raw){try{columnMap=JSON.parse(raw)}catch(e){return alert('Column map must be valid JSON.')}}
 const reader=new FileReader();reader.onload=async()=>{try{
  const contentBase64=String(reader.result).split(',')[1];
  const r=await api('POST','/api/hr/attendance/import',{companyId,filename:file.name,contentBase64,columnMap});
  $('hrImportResult').textContent='Import #'+r.importId+': '+r.acceptedRows+' accepted, '+r.errorRows+' errors. Valid rows are Pending Review.';
  await hrLoadPending();
 }catch(e){alert(e.message)}};
 reader.onerror=()=>alert('Could not read the selected workbook.');
 reader.readAsDataURL(file);
}
async function hrLoadPending(){
 try{const company=$('hrAttendanceCompany')&&$('hrAttendanceCompany').value;const d=await api('GET','/api/hr/attendance/pending'+(company?'?companyId='+encodeURIComponent(company):''));const el=$('hrPendingTable');if(!el)return;
 el.innerHTML=`<table><thead><tr><th>Date</th><th>Employee</th><th>Company</th><th>Status</th><th>In</th><th>Out</th><th>Hours</th><th>Source</th><th>Actions</th></tr></thead><tbody>${(d.rows||[]).map(r=>`<tr><td>${esc(r.date)}</td><td>${esc(r.name)}<div class="sub">${esc(r.employeeNo)}</div></td><td>${esc(r.company)}</td><td>${esc(r.status)}</td><td>${esc(r.checkIn||'—')}</td><td>${esc(r.checkOut||'—')}</td><td>${esc(r.hours)}</td><td>${esc(r.source)}</td><td><button class="btn small" onclick="hrReviewAttendance(${r.id},'Approve')">Approve</button> <button class="btn small warn" onclick="hrReviewAttendance(${r.id},'Reject')">Reject</button></td></tr>`).join('')||'<tr><td colspan="9">No pending attendance records.</td></tr>'}</tbody></table>`;
 }catch(e){alert(e.message)}
}
async function hrReviewAttendance(id,decision){
 const remarks=prompt('Review remarks (optional):')||'';
 if(!confirm(decision+' this attendance record?'))return;
 try{await api('POST','/api/hr/attendance/'+id+'/review',{decision,remarks});await hrLoadPending()}catch(e){alert(e.message)}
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
