/* SECTION: HR Foundation UI  VERSION: 1.0
   HR company and employee master. Employee designation is job data; application role is permissions. */
let HR_COMPANIES=[],HR_EMPLOYEES=[],HR_ATTENDANCE_ROWS=[];
function hrField(label,id,type='text',extra=''){return `<div class="field"><label>${label}</label><input id="${id}" type="${type}" ${extra}></div>`}
async function renderHRPage(){
 const root=$('hr'); if(!root)return;
 if(ME.role==='manager'){
  root.innerHTML='<div class="heading"><div><div class="eyebrow">TEAM OVERVIEW</div><h2>Manager HR Dashboard</h2><div class="sub">Read-only attendance and shift visibility for your direct reports. Attendance entry and corrections remain HR/Admin-only.</div></div></div><div class="panel" id="hrManagerDashboard">Loading team…</div><div class="panel"><h3>Leave approvals assigned to you</h3><div class="tw" id="hrManagerLeaveQueue"></div></div><div class="panel"><h3>Company announcements</h3><div id="hrManagerAnnouncements"></div><div class="sectiontitle">In-app notifications</div><div id="hrNotificationList"></div></div>';
  const [dash,queue]=await Promise.all([api('GET','/api/hr/manager/dashboard'),api('GET','/api/hr/leave/queue')]);
  $('hrManagerDashboard').innerHTML=`<div class="kpis"><div class="kpi"><div class="label">DIRECT REPORTS</div><strong>${dash.teamCount}</strong></div><div class="kpi"><div class="label">PENDING LEAVE APPROVALS</div><strong>${dash.pendingLeaveApprovals}</strong></div></div><div class="tw"><table><thead><tr><th>Employee</th><th>Designation</th><th>Department</th><th>Shift</th><th>Attendance</th></tr></thead><tbody>${dash.team.map(e=>`<tr><td>${esc(e.name)}<div class="sub">${esc(e.employeeNo)}</div></td><td>${esc(e.designation||'—')}</td><td>${esc(e.department||'—')}</td><td>${e.shift?esc(e.shift.name+' ('+e.shift.code+') '+e.shift.start+'–'+e.shift.end):'—'}</td><td>${e.attendance?esc(e.attendance.status+' / '+e.attendance.approvalStatus+' / '+e.attendance.hours+' h'):'No record'}</td></tr>`).join('')||'<tr><td colspan="5">No active direct reports assigned.</td></tr>'}</tbody></table></div>`;
  $('hrManagerLeaveQueue').innerHTML=`<table><thead><tr><th>Employee</th><th>Leave type</th><th>Dates</th><th>Days</th><th>Reason</th><th>Actions</th></tr></thead><tbody>${(queue.requests||[]).map(x=>`<tr><td>${esc(x.name)}</td><td>${esc(x.leaveType)}</td><td>${esc(x.startDate)} – ${esc(x.endDate)}</td><td>${esc(x.days)}</td><td>${esc(x.reason)}</td><td><button class="btn small" onclick="hrDecideLeave(${x.id},'Approve')">Approve</button> <button class="btn small warn" onclick="hrDecideLeave(${x.id},'Reject')">Reject</button></td></tr>`).join('')||'<tr><td colspan="6">No leave approvals assigned.</td></tr>'}</tbody></table>`;
  await hrLoadManagerComms();
  const me=await api('GET','/api/hr/me');
  if(me.employee){
   const e=me.employee;
   $('hrManagerDashboard').insertAdjacentHTML('afterend','<div class="panel"><h3>My employee self-service</h3><div id="hrSelfProfile"></div></div>');
   $('hrSelfProfile').innerHTML=`<div class="kv">${[['Employee name',e.name],['Employee ID',e.employeeNo],['Company',e.companyName+' ('+e.companyCode+')'],['Designation (job title)',e.designation],['Application role (permissions)',ROLE_LABEL[e.applicationRole]||e.applicationRole],['Department',e.department],['Joining date',e.joiningDate]].map(([k,v])=>`<div><span>${esc(k)}</span>${esc(v||'—')}</div>`).join('')}</div>`;
   const at=await api('GET','/api/hr/attendance/mine');
   $('hrSelfProfile').insertAdjacentHTML('beforeend',`<h3>My attendance</h3><div class="tw"><table><thead><tr><th>Date</th><th>Status</th><th>Hours</th><th>Approval</th></tr></thead><tbody>${(at.rows||[]).map(x=>`<tr><td>${esc(x.date)}</td><td>${esc(x.status)}</td><td>${esc(x.hours)}</td><td>${esc(x.approvalStatus)}</td></tr>`).join('')}</tbody></table></div>`);
   await hrLoadEmployeeSchedule(e);await hrLoadEmployeeLeave(e);await hrLoadEmployeeComms(e);
  }
  return;
 }
 if(!['admin','hr'].includes(ME.role)){
  root.innerHTML='<div class="heading"><div><div class="eyebrow">EMPLOYEE SELF SERVICE</div><h2>My Employee Profile</h2></div></div><div class="panel" id="hrSelfProfile">Loading profile…</div>';
  const d=await api('GET','/api/hr/me'),e=d.employee;
  if(!e){$('hrSelfProfile').innerHTML='<div class="sub">Your employee record is not linked yet. Please contact HR.</div>';return}
  $('hrSelfProfile').innerHTML=`<div class="kv">${[['Employee name',e.name],['Employee ID',e.employeeNo],['Company',e.companyName+' ('+e.companyCode+')'],['Designation (job title)',e.designation],['Application role (permissions)',ROLE_LABEL[e.applicationRole]||e.applicationRole],['Department',e.department],['Plant',e.plant],['Joining date',e.joiningDate],['Employment status',e.status],['Email',e.email],['Phone',e.phone]].map(([k,v])=>`<div><span>${esc(k)}</span>${esc(v||'—')}</div>`).join('')}</div>`;
  const at=await api('GET','/api/hr/attendance/mine');
  $('hrSelfProfile').insertAdjacentHTML('beforeend',`<h3 style="margin-top:18px">My attendance</h3><div class="tw"><table><thead><tr><th>Date</th><th>Status</th><th>In</th><th>Out</th><th>Hours</th><th>Approval</th></tr></thead><tbody>${(at.rows||[]).map(x=>`<tr><td>${esc(x.date)}</td><td>${esc(x.status)}</td><td>${esc(x.checkIn||'—')}</td><td>${esc(x.checkOut||'—')}</td><td>${esc(x.hours)}</td><td>${esc(x.approvalStatus)}</td></tr>`).join('')}</tbody></table></div>`);
  await hrLoadEmployeeSchedule(e);
  await hrLoadEmployeeLeave(e);
  await hrLoadEmployeeComms(e);
  return;
 }
 const data=await Promise.all([api('GET','/api/hr/companies'),api('GET','/api/hr/employees'),api('GET','/api/hr/dashboard')]);
 HR_COMPANIES=data[0].companies||[];HR_EMPLOYEES=data[1].employees||[];const summary=data[2];
 root.innerHTML=`<div class="heading"><div><div class="eyebrow">HUMAN RESOURCES</div><h2>HR Management</h2><div class="sub">Company-specific employee numbering, individual login accounts, employment status and append-only employment history.</div></div></div>
 <div class="kpis"><div class="kpi"><div class="label">COMPANIES</div><strong>${summary.companies}</strong></div><div class="kpi"><div class="label">ACTIVE EMPLOYEES</div><strong>${summary.activeEmployees}</strong></div><div class="kpi"><div class="label">FORMER EMPLOYEES</div><strong>${summary.formerEmployees}</strong></div><div class="kpi"><div class="label">PENDING ATTENDANCE</div><strong>${summary.pendingAttendance}</strong></div><div class="kpi"><div class="label">PENDING LEAVE</div><strong>${summary.pendingLeaveRequests}</strong></div></div>
 <div class="panel"><h3>Company master</h3><div class="formgrid">${hrField('Company name','hrCompanyName')}${hrField('Company code (2–12 characters)','hrCompanyCode')}</div><div class="actions"><button class="btn" onclick="hrAddCompany()">Add company</button></div><div class="sub" style="margin-top:8px">${HR_COMPANIES.map(c=>esc(c.code)+' — '+esc(c.name)+(c.active?'':' (inactive)')).join(' · ')||'No companies created yet.'}</div></div>
 <div class="panel"><h3>Add employee and individual login</h3><div class="sub">The employee receives one company-specific ID. The application role controls permissions; designation is only the job title.</div><div class="formgrid">
 <div class="field"><label>Company</label><select id="hrCompanySelect"><option value="">Select company</option>${HR_COMPANIES.filter(c=>c.active).map(c=>`<option value="${c.id}">${esc(c.name)} (${esc(c.code)})</option>`).join('')}</select></div>
 ${hrField('Employee full name','hrEmpName')}${hrField('Date of birth','hrDateOfBirth','date')}${hrField('Login ID','hrLoginId')}${hrField('Temporary password (8+ characters, letters and digits)','hrTempPassword','password')}
 ${hrField('Designation / job title','hrDesignation')}${hrField('Department','hrDepartment')}${hrField('Plant / location','hrPlant')}${hrField('Email','hrEmail','email')}${hrField('Phone','hrPhone','tel')}${hrField('Joining date','hrJoiningDate','date',`value="${new Date().toISOString().slice(0,10)}"`)}
 <div class="field"><label>Application role (permissions)</label><select id="hrAppRole"><option value="employee">Employee — no production permissions</option><option value="operator">Production Operator</option><option value="supervisor">Production Supervisor</option><option value="qc">QC Operator</option><option value="qc_supervisor">QC Supervisor</option><option value="manager">Manager</option><option value="qa">Quality Assurance</option></select></div>
 </div><div class="actions"><button class="btn" onclick="hrAddEmployee()">Create employee and login</button></div></div>
 <div class="panel"><h3>Link an existing production login</h3><div class="sub">Use this for current production users so they keep their existing login and application role. Linking does not change their permissions.</div><div class="formgrid">
 <div class="field"><label>Existing login ID</label><input id="hrLinkLogin"></div><div class="field"><label>Company</label><select id="hrLinkCompany"><option value="">Select company</option>${HR_COMPANIES.filter(c=>c.active).map(c=>`<option value="${c.id}">${esc(c.name)} (${esc(c.code)})</option>`).join('')}</select></div>
 ${hrField('Employee full name','hrLinkName')}${hrField('Date of birth','hrLinkDob','date')}${hrField('Designation / job title','hrLinkDesignation')}${hrField('Department','hrLinkDepartment')}${hrField('Plant / location','hrLinkPlant')}${hrField('Email','hrLinkEmail','email')}${hrField('Phone','hrLinkPhone','tel')}${hrField('Joining date','hrLinkJoiningDate','date',`value="${new Date().toISOString().slice(0,10)}"`)}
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
 <div class="panel"><h3>Attendance register and corrections</h3><div class="formgrid"><div class="field"><label>From</label><input id="hrAttendanceFrom" type="date"></div><div class="field"><label>To</label><input id="hrAttendanceTo" type="date"></div></div><div class="actions"><button class="btn secondary small" onclick="hrLoadAttendanceRecords()">Load records</button></div><div class="tw" id="hrAttendanceRecords"></div></div>
 <div class="panel"><h3>Announcements and in-app notifications</h3><div class="formgrid">
 ${hrField('Announcement title','hrAnnTitle')}${hrField('Expiry date (optional)','hrAnnExpiry','date')}
 <div class="field"><label>Audience company (blank = all companies)</label><select id="hrAnnCompany"><option value="">All companies — cross-company</option>${HR_COMPANIES.filter(c=>c.active).map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join('')}</select></div>
 ${hrField('Department (optional)','hrAnnDepartment')}${hrField('Plant / location (optional)','hrAnnPlant')}
 <div class="field"><label><input type="checkbox" id="hrAnnAck"> Require employee acknowledgement</label></div>
 <div class="field"><label>Announcement text</label><textarea id="hrAnnBody" rows="3"></textarea></div>
 </div><div class="actions"><button class="btn" onclick="hrPublishAnnouncement()">Publish announcement</button><button class="btn secondary" onclick="hrLoadAnnouncements()">Refresh announcements</button></div><div id="hrAnnouncementList" class="tw"></div>
 <div class="sectiontitle">My in-app notifications</div><div class="actions"><button class="btn secondary small" onclick="hrLoadNotifications()">Refresh</button><button class="btn secondary small" onclick="hrReadAllNotifications()">Mark all read</button></div><div id="hrNotificationList" class="tw"></div></div>
 <div class="panel"><h3>Leave management</h3><div class="sub">Company-specific leave types, annual allocations and configurable sequential approval workflow.</div><div class="formgrid">
 <div class="field"><label>Leave type code</label><input id="hrLeaveCode"></div><div class="field"><label>Leave type name</label><input id="hrLeaveName"></div>
 <div class="field"><label><input id="hrLeavePaid" type="checkbox" checked> Paid leave</label><label><input id="hrLeaveHalf" type="checkbox" checked> Half-day allowed</label></div>
 <div class="field"><label><input id="hrLeaveCarry" type="checkbox"> Carry-forward allowed</label><input id="hrLeaveCarryLimit" type="number" min="0" step="0.5" value="0" placeholder="Carry-forward limit"></div>
 <div class="field"><label><input id="hrLeaveEncash" type="checkbox"> Encashment allowed</label><button class="btn small" onclick="hrAddLeaveType()">Add leave type</button></div>
 </div>
 <div class="sectiontitle">Default approval workflow</div><div class="formgrid">
 <div class="field"><label>Workflow name</label><input id="hrWorkflowName" value="Standard Leave Approval"></div>
 <div class="field"><label>Steps (JSON)</label><textarea id="hrWorkflowSteps" rows="3">[{"type":"Manager"},{"type":"Role","role":"hr"}]</textarea></div>
 <div class="field"><label><input id="hrWorkflowDefault" type="checkbox" checked> Set as default workflow</label><button class="btn small" onclick="hrAddLeaveWorkflow()">Save workflow</button></div>
 </div>
 <div class="sectiontitle">Leave allocation</div><div class="formgrid">
 ${hrField('Employee login ID','hrLeaveUser')}${hrField('Leave type ID','hrLeaveTypeId','number')}${hrField('Year','hrLeaveYear','number',`value="${new Date().getFullYear()}"`)}${hrField('Allocated days','hrLeaveAllocation','number','min="0" step="0.5"')}
 </div><div class="actions"><button class="btn" onclick="hrAllocateLeave()">Save allocation</button></div>
 <div class="sectiontitle">Compensatory off credit</div><div class="formgrid">
 ${hrField('Employee login ID','hrCompOffUser')}${hrField('COMP_OFF leave type ID','hrCompOffType','number')}${hrField('Year','hrCompOffYear','number',`value="${new Date().getFullYear()}"`)}${hrField('Days to credit','hrCompOffDays','number','min="0.5" step="0.5"')}${hrField('Reason','hrCompOffReason')}
 </div><div class="actions"><button class="btn secondary" onclick="hrCreditCompOff()">Credit Comp Off</button></div>
 <div class="sectiontitle">Carry-forward and leave encashment</div><div class="formgrid">
 ${hrField('Employee login ID','hrCarryUser')}${hrField('Leave type ID','hrCarryType','number')}${hrField('Previous year','hrCarryYear','number',`value="${new Date().getFullYear()-1}"`)}
 <div class="field"><button class="btn secondary" onclick="hrCarryForward()">Process carry-forward</button></div>
 ${hrField('Employee login ID','hrEncashUser')}${hrField('Leave type ID','hrEncashType','number')}${hrField('Year','hrEncashYear','number',`value="${new Date().getFullYear()}"`)}${hrField('Days to encash','hrEncashDays','number','min="0.5" step="0.5"')}
 </div><div class="actions"><button class="btn secondary" onclick="hrEncashLeave()">Encash leave</button></div>
 <div class="sectiontitle">Pending approval queue</div><div class="actions"><button class="btn secondary small" onclick="hrLoadLeaveQueue()">Refresh leave queue</button></div><div class="tw" id="hrLeaveQueue"></div>
 <div class="sectiontitle">Leave calendar</div><div class="formgrid"><div class="field"><label>From</label><input id="hrLeaveCalendarFrom" type="date"></div><div class="field"><label>To</label><input id="hrLeaveCalendarTo" type="date"></div></div><div class="actions"><button class="btn secondary small" onclick="hrLoadLeaveCalendar()">Load leave calendar</button></div><div class="tw" id="hrLeaveCalendar"></div>
 <div class="sectiontitle">Leave report</div><div class="formgrid"><div class="field"><label>From</label><input id="hrLeaveReportFrom" type="date"></div><div class="field"><label>To</label><input id="hrLeaveReportTo" type="date"></div></div><div class="actions"><button class="btn secondary small" onclick="hrLoadLeaveReport()">Run report</button></div><div class="tw" id="hrLeaveReport"></div>
 </div>
 <div class="panel"><h3>My employee self-service</h3><div id="hrSelfProfile"></div></div>
 <div class="panel"><h3>Employee register</h3><div class="tw" id="hrEmployeeTable"></div></div>`;
 hrRenderEmployeeTable();hrLoadPending();hrLoadAttendanceRecords();hrLoadLeaveQueue();hrLoadAnnouncements();hrLoadNotifications();hrLoadHRPersonal();
}
async function hrAddCompany(){
 const name=$('hrCompanyName').value.trim(),code=$('hrCompanyCode').value.trim();
 try{await api('POST','/api/hr/companies',{name,code});await renderHRPage()}catch(e){alert(e.message)}
}
async function hrLinkExisting(){
 const body={userId:$('hrLinkLogin').value,companyId:$('hrLinkCompany').value,name:$('hrLinkName').value,dateOfBirth:$('hrLinkDob').value,
  designation:$('hrLinkDesignation').value,department:$('hrLinkDepartment').value,plant:$('hrLinkPlant').value,
  email:$('hrLinkEmail').value,phone:$('hrLinkPhone').value,joiningDate:$('hrLinkJoiningDate').value};
 try{const r=await api('POST','/api/hr/employees/link-existing',body);alert('Existing login linked. Employee ID: '+r.employeeNo);await loadState();await renderHRPage()}catch(e){alert(e.message)}
}
async function hrAddEmployee(){
 const body={companyId:$('hrCompanySelect').value,name:$('hrEmpName').value,dateOfBirth:$('hrDateOfBirth').value,userId:$('hrLoginId').value,
  temporaryPassword:$('hrTempPassword').value,designation:$('hrDesignation').value,department:$('hrDepartment').value,
  plant:$('hrPlant').value,email:$('hrEmail').value,phone:$('hrPhone').value,joiningDate:$('hrJoiningDate').value,
  applicationRole:$('hrAppRole').value};
 try{const r=await api('POST','/api/hr/employees',body);alert('Employee created. Employee ID: '+r.employeeNo+'. The employee must change the temporary password at first login.');await loadState();await renderHRPage()}catch(e){alert(e.message)}
}
async function hrLoadOrg(){
 const cid=$('hrOrgCompany').value;if(!cid)return;
 try{
  const [o,h,p,sh,chart]=await Promise.all([api('GET','/api/hr/org/'+cid),api('GET','/api/hr/holidays/'+cid),api('GET','/api/hr/policies/'+cid),api('GET','/api/hr/shifts/'+cid),api('GET','/api/hr/org-chart/'+cid)]);
  const deps=o.departments||[],des=o.designations||[],shifts=sh.shifts||[],orgRows=chart.employees||[];
  const orgByManager={};orgRows.forEach(e=>{const k=e.reportsTo||'';(orgByManager[k]||(orgByManager[k]=[])).push(e)});
  const orgTree=(manager,depth=0,seen=[])=>(orgByManager[manager]||[]).map(e=>{if(seen.includes(e.userId))return '';return '<div style="padding-left:'+(depth*18)+'px">• '+esc(e.name)+' — '+esc(e.designation||'')+' <span class="sub">('+esc(e.department||'')+')</span></div>'+orgTree(e.userId,depth+1,seen.concat(e.userId))}).join('');
  const options=(items,ph)=>'<option value="">'+ph+'</option>'+items.map(x=>`<option value="${x.id}">${esc(x.name||x.code)}</option>`).join('');
  $('hrOrgContent').innerHTML=`<div class="formgrid">
   <div class="field"><label>Add department</label><input id="hrDeptName"><button class="btn small" onclick="hrAddDepartment()">Add department</button></div>
   <div class="field"><label>Add sub-department under</label><select id="hrSubParent">${options(deps.filter(x=>!x.parentId),'Select parent department')}</select><input id="hrSubName" placeholder="Sub-department name"><button class="btn small" onclick="hrAddDepartment(true)">Add sub-department</button></div>
   <div class="field"><label>Add designation</label><input id="hrDesName"><button class="btn small" onclick="hrAddDesignation()">Add designation</button></div>
   <div class="field"><label>Add company holiday</label><input id="hrHolidayName" placeholder="Holiday name"><input id="hrHolidayDate" type="date"><select id="hrHolidayType"><option>Public</option><option>Company</option><option>Optional</option></select><button class="btn small" onclick="hrAddHoliday()">Add holiday</button></div>
   <div class="field"><label>Add company policy</label><input id="hrPolicyTitle" placeholder="Policy title"><textarea id="hrPolicyBody" rows="2" placeholder="Policy text"></textarea><input id="hrPolicyFrom" type="date"><label><input id="hrPolicyAck" type="checkbox"> Acknowledgement required</label><button class="btn small" onclick="hrAddPolicy()">Publish policy</button></div>
   <div class="field"><label>Add shift</label><input id="hrShiftCode" placeholder="Code"><input id="hrShiftName" placeholder="Shift name"><input id="hrShiftStart" type="time"><input id="hrShiftEnd" type="time"><input id="hrShiftBreak" type="number" min="0" max="720" value="0" placeholder="Break minutes"><button class="btn small" onclick="hrAddShift()">Add shift</button></div>
   <div class="field"><label>Assign employee organisation</label><input id="hrOrgEmployee" placeholder="Employee login ID"><select id="hrOrgDepartment">${options(deps,'Department')}</select><select id="hrOrgDesignation">${options(des,'Designation')}</select><select id="hrOrgManager">${options(HR_EMPLOYEES.filter(e=>e.status==='Active'&&e.companyId===Number(cid)&&['manager','admin','hr'].includes(e.applicationRole)).map(e=>({id:e.userId,name:e.name+' ('+e.employeeNo+')'})),'Reporting manager')}</select><button class="btn small" onclick="hrAssignOrganisation()">Save employee organisation</button></div>
   <div class="field"><label>Assign employee shift</label><input id="hrShiftEmployee" placeholder="Employee login ID"><select id="hrShiftSelect">${options(shifts,'Shift')}</select><input id="hrShiftFrom" type="date"><input id="hrShiftTo" type="date"><button class="btn small" onclick="hrAssignShift()">Assign shift</button></div>
   <div class="field"><label>Create shift rotation</label><input id="hrRotationName" placeholder="Rotation name"><textarea id="hrRotationSteps" rows="2" placeholder='[{"shiftId":1,"days":7},{"shiftId":2,"days":7}]'></textarea><button class="btn small" onclick="hrAddRotation()">Create rotation</button></div>
   <div class="field"><label>Assign rotation / weekly offs</label><input id="hrRotationEmployee" placeholder="Employee login ID"><input id="hrRotationId" type="number" placeholder="Rotation ID"><input id="hrRotationStart" type="date"><button class="btn small" onclick="hrAssignRotation()">Assign rotation</button><input id="hrWeeklyDays" placeholder="Weekly off days 0–6, comma separated"><button class="btn small" onclick="hrSetWeeklyOffs()">Save weekly offs</button></div>
  </div>
  <div class="sectiontitle">Department hierarchy</div><div class="sub">${deps.map(x=>esc(x.name)+(x.parentId?' (sub-department)':'')).join(' · ')||'No departments yet.'}</div>
  <div class="sectiontitle">Designations</div><div class="sub">${des.map(x=>esc(x.name)).join(' · ')||'No designations yet.'}</div>
  <div class="sectiontitle">Organisation chart</div><div class="sub">${orgTree('')||'No reporting relationships assigned.'}</div>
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
async function hrAssignOrganisation(){
 try{await api('POST','/api/hr/employees/'+encodeURIComponent($('hrOrgEmployee').value)+'/organisation',{departmentId:$('hrOrgDepartment').value,designationId:$('hrOrgDesignation').value,reportsToUserId:$('hrOrgManager').value});alert('Employee organisation updated.')}catch(e){alert(e.message)}
}
async function hrAssignShift(){
 try{await api('POST','/api/hr/shifts/assign',{userId:$('hrShiftEmployee').value,shiftId:$('hrShiftSelect').value,effectiveFrom:$('hrShiftFrom').value,effectiveTo:$('hrShiftTo').value});alert('Shift assigned.')}catch(e){alert(e.message)}
}
async function hrAddRotation(){
 let steps;try{steps=JSON.parse($('hrRotationSteps').value)}catch(e){return alert('Rotation steps must be valid JSON.')}
 try{const r=await api('POST','/api/hr/shift-rotations',{companyId:$('hrOrgCompany').value,name:$('hrRotationName').value,steps});$('hrRotationId').value=r.id;alert('Rotation created. ID: '+r.id)}catch(e){alert(e.message)}
}
async function hrAssignRotation(){
 try{await api('POST','/api/hr/shift-rotations/assign',{userId:$('hrRotationEmployee').value,patternId:$('hrRotationId').value,startDate:$('hrRotationStart').value});alert('Rotation assigned.')}catch(e){alert(e.message)}
}
async function hrSetWeeklyOffs(){
 const raw=$('hrWeeklyDays').value.trim(),weekdays=raw?raw.split(',').map(x=>Number(x.trim())):[];
 try{await api('POST','/api/hr/weekly-offs',{userId:$('hrRotationEmployee').value,weekdays});alert('Weekly offs saved.')}catch(e){alert(e.message)}
}
async function hrAddShift(){
 try{await api('POST','/api/hr/shifts',{companyId:$('hrOrgCompany').value,code:$('hrShiftCode').value,name:$('hrShiftName').value,start:$('hrShiftStart').value,end:$('hrShiftEnd').value,breakMinutes:$('hrShiftBreak').value});await hrLoadOrg()}catch(e){alert(e.message)}
}
async function hrLoadHRPersonal(){
 try{
  const me=await api('GET','/api/hr/me');if(!me.employee){$('hrSelfProfile').innerHTML='<div class="sub">This account is not linked to an employee record.</div>';return}
  const e=me.employee;
  $('hrSelfProfile').innerHTML=`<div class="kv">${[['Employee name',e.name],['Employee ID',e.employeeNo],['Company',e.companyName+' ('+e.companyCode+')'],['Designation (job title)',e.designation],['Application role (permissions)',ROLE_LABEL[e.applicationRole]||e.applicationRole],['Department',e.department],['Joining date',e.joiningDate]].map(([k,v])=>`<div><span>${esc(k)}</span>${esc(v||'—')}</div>`).join('')}</div>`;
  const at=await api('GET','/api/hr/attendance/mine');
  $('hrSelfProfile').insertAdjacentHTML('beforeend',`<h3>My attendance</h3><div class="tw"><table><thead><tr><th>Date</th><th>Status</th><th>Hours</th><th>Approval</th></tr></thead><tbody>${(at.rows||[]).map(x=>`<tr><td>${esc(x.date)}</td><td>${esc(x.status)}</td><td>${esc(x.hours)}</td><td>${esc(x.approvalStatus)}</td></tr>`).join('')}</tbody></table></div>`);
  await hrLoadEmployeeSchedule(e);await hrLoadEmployeeLeave(e);await hrLoadEmployeeComms(e);
 }catch(e){$('hrSelfProfile').textContent='Self-service unavailable: '+e.message}
}
async function hrLoadManagerComms(){
 try{
  const [me,ann,not]=await Promise.all([api('GET','/api/hr/me'),api('GET','/api/hr/announcements'),api('GET','/api/hr/notifications')]);
  $('hrManagerAnnouncements').innerHTML=(ann.announcements||[]).map(a=>`<div class="panel"><strong>${esc(a.title)}</strong><p>${esc(a.body)}</p>${a.ackRequired?(a.acknowledged?'<span class="pill g">Acknowledged</span>':'<button class="btn small" onclick="hrAckAnnouncement('+a.id+')">Acknowledge</button>'):''}</div>`).join('')||'<div class="sub">No announcements.</div>';
  await hrRenderNotifications(not.notifications||[]);
 }catch(e){$('hrManagerAnnouncements').textContent='Announcements unavailable: '+e.message}
}
async function hrLoadEmployeeSchedule(e){
 try{
  const from=new Date(),to=new Date();to.setDate(to.getDate()+13);
  const iso=d=>d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
  const d=await api('GET','/api/hr/employees/'+encodeURIComponent(e.userId)+'/schedule?from='+iso(from)+'&to='+iso(to));
  $('hrSelfProfile').insertAdjacentHTML('beforeend',`<h3 style="margin-top:18px">My upcoming shift schedule</h3><div class="tw"><table><thead><tr><th>Date</th><th>Shift</th><th>Hours</th><th>Weekly off</th><th>Holiday</th></tr></thead><tbody>${(d.schedule||[]).map(x=>`<tr><td>${esc(x.date)}</td><td>${x.shift?esc(x.shift.name+' ('+x.shift.code+')'):'—'}</td><td>${x.shift?esc(x.shift.start+'–'+x.shift.end):'—'}</td><td>${x.weeklyOff?'Yes':'—'}</td><td>${esc(x.holiday||'—')}</td></tr>`).join('')}</tbody></table></div>`);
 }catch(err){$('hrSelfProfile').insertAdjacentHTML('beforeend','<div class="sub">Shift schedule unavailable: '+esc(err.message)+'</div>')}
}
async function hrLoadEmployeeComms(e){
 try{
  const [ann,pol,not]=await Promise.all([api('GET','/api/hr/announcements'),api('GET','/api/hr/policies/'+e.companyId),api('GET','/api/hr/notifications')]);
  const root=$('hrSelfProfile');
  if(!$('hrNotificationList'))root.insertAdjacentHTML('beforeend',`<h3 style="margin-top:18px">Company announcements</h3><div>${(ann.announcements||[]).map(a=>`<div class="panel"><strong>${esc(a.title)}</strong><div class="sub">${esc(a.publishedAt)}</div><p>${esc(a.body)}</p>${a.ackRequired?(a.acknowledged?'<span class="pill g">Acknowledged</span>':'<button class="btn small" onclick="hrAckAnnouncement('+a.id+')">Acknowledge</button>'):''}</div>`).join('')||'<div class="sub">No announcements.</div>'}</div>
  <h3 style="margin-top:18px">Company policies</h3><div>${(pol.policies||[]).map(p=>`<div class="panel"><strong>${esc(p.title)}</strong><p>${esc(p.body)}</p>${p.ackRequired?(p.acknowledged?'<span class="pill g">Acknowledged</span>':'<button class="btn small" onclick="hrAckPolicy('+p.id+')">Acknowledge policy</button>'):''}</div>`).join('')||'<div class="sub">No active policies.</div>'}</div>`);
  root.insertAdjacentHTML('beforeend',`<h3 style="margin-top:18px">In-app notifications</h3><div class="actions"><button class="btn small secondary" onclick="hrLoadNotifications()">Refresh</button><button class="btn small secondary" onclick="hrReadAllNotifications()">Mark all read</button></div><div id="hrNotificationList"></div>`);
  await hrRenderNotifications(not.notifications||[]);
 }catch(err){$('hrSelfProfile').insertAdjacentHTML('beforeend','<div class="sub">Announcements or notifications unavailable: '+esc(err.message)+'</div>')}
}
async function hrPublishAnnouncement(){
 try{const r=await api('POST','/api/hr/announcements',{title:$('hrAnnTitle').value,body:$('hrAnnBody').value,companyId:$('hrAnnCompany').value,
  department:$('hrAnnDepartment').value,plant:$('hrAnnPlant').value,ackRequired:$('hrAnnAck').checked,expiresOn:$('hrAnnExpiry').value});
 alert('Announcement published to '+r.recipients+' employee account(s).');await hrLoadAnnouncements()}catch(e){alert(e.message)}
}
async function hrLoadAnnouncements(){
 try{const d=await api('GET','/api/hr/announcements');$('hrAnnouncementList').innerHTML=(d.announcements||[]).map(a=>`<div class="panel"><strong>${esc(a.title)}</strong><div class="sub">${a.companyId?'Company '+a.companyId:'Cross-company'} · ${esc(a.publishedAt)}</div><p>${esc(a.body)}</p><div class="sub">${a.ackRequired?(a.acknowledged?'Acknowledged':'Acknowledgement required'):'No acknowledgement required'}</div></div>`).join('')||'<div class="sub">No announcements published.</div>'}catch(e){alert(e.message)}
}
async function hrAckAnnouncement(id){try{await api('POST','/api/hr/announcements/'+id+'/ack',{});await renderHRPage()}catch(e){alert(e.message)}}
async function hrAckPolicy(id){try{await api('POST','/api/hr/policies/'+id+'/ack',{});await renderHRPage()}catch(e){alert(e.message)}}
async function hrLoadNotifications(){
 try{const d=await api('GET','/api/hr/notifications');await hrRenderNotifications(d.notifications||[])}catch(e){alert(e.message)}
}
async function hrRenderNotifications(rows,targetId='hrNotificationList'){
 const el=$(targetId);if(!el)return;
 el.innerHTML=(rows||[]).map(n=>`<div class="panel"><strong>${esc(n.title)}</strong><div class="sub">${esc(n.createdAt)} · ${n.read?'Read':'Unread'}</div><p>${esc(n.body)}</p>${n.read?'':'<button class="btn small secondary" onclick="hrReadNotification('+n.id+')">Mark read</button>'}</div>`).join('')||'<div class="sub">No notifications.</div>';
}
async function hrReadNotification(id){try{await api('POST','/api/hr/notifications/'+id+'/read',{});await hrLoadNotifications()}catch(e){alert(e.message)}}
async function hrReadAllNotifications(){try{await api('POST','/api/hr/notifications/read-all',{});await hrLoadNotifications()}catch(e){alert(e.message)}}
async function hrLoadEmployeeLeave(e){
 try{
  const [types,bal,req]=await Promise.all([api('GET','/api/hr/leave/types/'+e.companyId),api('GET','/api/hr/leave/balances'),api('GET','/api/hr/leave/mine')]);
  $('hrSelfProfile').insertAdjacentHTML('beforeend',`<h3 style="margin-top:18px">My leave balances</h3><div class="tw"><table><thead><tr><th>Leave type</th><th>Allocated</th><th>Carry forward</th><th>Used</th><th>Available</th></tr></thead><tbody>${(bal.balances||[]).map(x=>`<tr><td>${esc(x.name)}</td><td>${esc(x.allocated)}</td><td>${esc(x.carriedForward)}</td><td>${esc(x.used)}</td><td>${esc(x.available)}</td></tr>`).join('')}</tbody></table></div>
  <h3 style="margin-top:18px">Apply for leave</h3><div class="formgrid"><div class="field"><label>Leave type</label><select id="empLeaveType">${(types.types||[]).filter(x=>x.active).map(x=>`<option value="${x.id}">${esc(x.name)}</option>`).join('')}</select></div>
  ${hrField('From date','empLeaveStart','date')}${hrField('To date','empLeaveEnd','date')}<div class="field"><label><input type="checkbox" id="empLeaveHalf"> Half day (single date only)</label></div>${hrField('Reason','empLeaveReason')}</div><div class="actions"><button class="btn" onclick="hrSubmitLeave()">Submit leave request</button></div>
  <h3 style="margin-top:18px">My leave requests</h3><div class="tw"><table><thead><tr><th>Type</th><th>Dates</th><th>Days</th><th>Status</th><th>Reason</th><th></th></tr></thead><tbody>${(req.requests||[]).map(x=>`<tr><td>${esc(x.leaveType)}</td><td>${esc(x.startDate)} – ${esc(x.endDate)}</td><td>${esc(x.days)}</td><td>${esc(x.status)}</td><td>${esc(x.reason)}</td><td>${x.status==='Pending'?'<button class="btn small warn" onclick="hrCancelLeave('+x.id+')">Cancel</button>':''}</td></tr>`).join('')}</tbody></table></div>`);
 }catch(e){$('hrSelfProfile').insertAdjacentHTML('beforeend','<div class="sub">Leave self-service is not available yet: '+esc(e.message)+'</div>')}
}
async function hrSubmitLeave(){
 try{const r=await api('POST','/api/hr/leave/apply',{leaveTypeId:$('empLeaveType').value,startDate:$('empLeaveStart').value,endDate:$('empLeaveEnd').value,halfDay:$('empLeaveHalf').checked,reason:$('empLeaveReason').value});alert('Leave request submitted for '+r.days+' day(s).');await renderHRPage()}catch(e){alert(e.message)}
}
async function hrCancelLeave(id){if(!confirm('Cancel this pending leave request?'))return;try{await api('POST','/api/hr/leave/'+id+'/cancel',{});await renderHRPage()}catch(e){alert(e.message)}}
async function hrAddLeaveType(){
 try{await api('POST','/api/hr/leave/types',{companyId:$('hrOrgCompany').value,code:$('hrLeaveCode').value,name:$('hrLeaveName').value,paid:$('hrLeavePaid').checked,halfDayAllowed:$('hrLeaveHalf').checked,carryForwardAllowed:$('hrLeaveCarry').checked,carryForwardLimit:$('hrLeaveCarryLimit').value,encashmentAllowed:$('hrLeaveEncash').checked});alert('Leave type created.');}catch(e){alert(e.message)}
}
async function hrAddLeaveWorkflow(){
 let steps;try{steps=JSON.parse($('hrWorkflowSteps').value)}catch(e){return alert('Approval steps must be valid JSON.')}
 try{await api('POST','/api/hr/leave/workflows',{companyId:$('hrOrgCompany').value,name:$('hrWorkflowName').value,steps,isDefault:$('hrWorkflowDefault').checked});alert('Leave approval workflow saved.')}catch(e){alert(e.message)}
}
async function hrAllocateLeave(){
 try{await api('POST','/api/hr/leave/allocate',{userId:$('hrLeaveUser').value,leaveTypeId:$('hrLeaveTypeId').value,year:$('hrLeaveYear').value,allocated:$('hrLeaveAllocation').value});alert('Leave allocation saved.')}catch(e){alert(e.message)}
}
async function hrCreditCompOff(){
 try{await api('POST','/api/hr/leave/comp-off',{userId:$('hrCompOffUser').value,leaveTypeId:$('hrCompOffType').value,year:$('hrCompOffYear').value,days:$('hrCompOffDays').value,remarks:$('hrCompOffReason').value});alert('Comp Off credited.')}catch(e){alert(e.message)}
}
async function hrCarryForward(){
 try{const r=await api('POST','/api/hr/leave/carry-forward',{userId:$('hrCarryUser').value,leaveTypeId:$('hrCarryType').value,fromYear:$('hrCarryYear').value});alert('Carried forward '+r.carriedForward+' day(s).')}catch(e){alert(e.message)}
}
async function hrEncashLeave(){
 try{await api('POST','/api/hr/leave/encash',{userId:$('hrEncashUser').value,leaveTypeId:$('hrEncashType').value,year:$('hrEncashYear').value,days:$('hrEncashDays').value});alert('Leave encashment recorded.')}catch(e){alert(e.message)}
}
async function hrLoadLeaveCalendar(){
 try{const cid=$('hrOrgCompany').value,d=await api('GET','/api/hr/leave/calendar/'+cid+'?from='+encodeURIComponent($('hrLeaveCalendarFrom').value)+'&to='+encodeURIComponent($('hrLeaveCalendarTo').value));
 $('hrLeaveCalendar').innerHTML=`<table><thead><tr><th>Employee</th><th>Leave type</th><th>Dates</th><th>Days</th></tr></thead><tbody>${d.events.map(x=>`<tr><td>${esc(x.name)}<div class="sub">${esc(x.employeeNo)}</div></td><td>${esc(x.leaveType)}</td><td>${esc(x.startDate)} – ${esc(x.endDate)}</td><td>${esc(x.days)}</td></tr>`).join('')||'<tr><td colspan="4">No approved leave in this period.</td></tr>'}</tbody></table>`}catch(e){alert(e.message)}
}
async function hrLoadLeaveQueue(){
 try{const d=await api('GET','/api/hr/leave/queue');$('hrLeaveQueue').innerHTML=`<table><thead><tr><th>Employee</th><th>Leave type</th><th>Dates</th><th>Days</th><th>Reason</th><th>Step</th><th>Actions</th></tr></thead><tbody>${(d.requests||[]).map(x=>`<tr><td>${esc(x.name)}<div class="sub">${esc(x.employeeNo)}</div></td><td>${esc(x.leaveType)}</td><td>${esc(x.startDate)} – ${esc(x.endDate)}</td><td>${esc(x.days)}</td><td>${esc(x.reason)}</td><td>${esc(x.step)}</td><td><button class="btn small" onclick="hrDecideLeave(${x.id},'Approve')">Approve</button> <button class="btn small warn" onclick="hrDecideLeave(${x.id},'Reject')">Reject</button></td></tr>`).join('')||'<tr><td colspan="7">No leave requests awaiting your approval.</td></tr>'}</tbody></table>`}catch(e){alert(e.message)}
}
async function hrDecideLeave(id,decision){
 const remarks=prompt('Approval remarks (optional):')||'';if(!confirm(decision+' this leave request?'))return;
 try{await api('POST','/api/hr/leave/'+id+'/decide',{decision,remarks});await hrLoadLeaveQueue()}catch(e){alert(e.message)}
}
async function hrLoadLeaveReport(){
 try{const cid=$('hrOrgCompany').value,d=await api('GET','/api/hr/leave/report/'+cid+'?from='+encodeURIComponent($('hrLeaveReportFrom').value)+'&to='+encodeURIComponent($('hrLeaveReportTo').value));
 $('hrLeaveReport').innerHTML=`<table><thead><tr><th>Leave type</th><th>Status</th><th>Requests</th><th>Days</th></tr></thead><tbody>${d.rows.map(x=>`<tr><td>${esc(x.leaveType)}</td><td>${esc(x.status)}</td><td>${esc(x.requests)}</td><td>${esc(x.days)}</td></tr>`).join('')}</tbody></table>`}catch(e){alert(e.message)}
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
async function hrLoadAttendanceRecords(){
 try{const company=$('hrAttendanceCompany').value,from=$('hrAttendanceFrom').value,to=$('hrAttendanceTo').value;
  const q=new URLSearchParams();if(company)q.set('companyId',company);if(from)q.set('from',from);if(to)q.set('to',to);
  const d=await api('GET','/api/hr/attendance/records?'+q.toString());
  HR_ATTENDANCE_ROWS=d.rows||[];
  $('hrAttendanceRecords').innerHTML=`<table><thead><tr><th>Date</th><th>Employee</th><th>Company</th><th>Status</th><th>In</th><th>Out</th><th>Hours</th><th>Approval</th><th></th></tr></thead><tbody>${HR_ATTENDANCE_ROWS.map(r=>`<tr><td>${esc(r.date)}</td><td>${esc(r.name)}<div class="sub">${esc(r.employeeNo)}</div></td><td>${esc(r.company)}</td><td>${esc(r.status)}</td><td>${esc(r.checkIn||'—')}</td><td>${esc(r.checkOut||'—')}</td><td>${esc(r.hours)}</td><td>${esc(r.approvalStatus)}</td><td><button class="btn small secondary" onclick="hrCorrectAttendance(${r.id})">Correct</button></td></tr>`).join('')||'<tr><td colspan="9">No attendance records in this period.</td></tr>'}</tbody></table>`;
 }catch(e){alert(e.message)}
}
async function hrCorrectAttendance(id){
 const row=HR_ATTENDANCE_ROWS.find(x=>x.id===id);if(!row)return;
 const nextStatus=prompt('Correct attendance status (Present, Absent, Half Day, Leave, Weekly Off, Holiday):',row.status);if(!nextStatus)return;
 const nextIn=prompt('Correct check-in (HH:MM, blank if none):',row.checkIn||'');if(nextIn===null)return;
 const nextOut=prompt('Correct check-out (HH:MM, blank if none):',row.checkOut||'');if(nextOut===null)return;
 const reason=prompt('Reason for correction (required):','');if(!reason)return;
 try{await api('POST','/api/hr/attendance/'+id+'/correct',{status:nextStatus,checkIn:nextIn,checkOut:nextOut,remarks:reason+' | '+(row.remarks||'')});alert('Corrected. Record is Pending for HR/Admin approval again.');await hrLoadAttendanceRecords();await hrLoadPending()}catch(e){alert(e.message)}
}
async function hrReviewAttendance(id,decision){
 const remarks=prompt('Review remarks (optional):')||'';
 if(!confirm(decision+' this attendance record?'))return;
 try{await api('POST','/api/hr/attendance/'+id+'/review',{decision,remarks});await hrLoadPending()}catch(e){alert(e.message)}
}
function hrRenderEmployeeTable(){
 const el=$('hrEmployeeTable');if(!el)return;
 el.innerHTML=`<table><thead><tr><th>Employee ID</th><th>Name</th><th>Company</th><th>Designation (job title)</th><th>Application role (permissions)</th><th>Department</th><th>Status</th><th>Actions</th></tr></thead><tbody>${HR_EMPLOYEES.map(e=>`<tr><td>${esc(e.employeeNo)}</td><td>${esc(e.name)}<div class="sub">${esc(e.userId)}</div></td><td>${esc(e.companyName)}</td><td>${esc(e.designation||'—')}</td><td>${esc(ROLE_LABEL[e.applicationRole]||e.applicationRole||'—')}</td><td>${esc(e.department||'—')}</td><td>${e.status==='Active'?'<span class="pill g">Active</span>':'<span class="pill r">Former</span>'}</td><td><button class="btn small secondary" onclick="hrEditEmployee('${esc(e.userId)}')">Edit</button> <button class="btn small secondary" onclick="hrHistory('${esc(e.userId)}')">History</button> ${e.status==='Active'?'<button class="btn small warn" onclick="hrResign(\''+esc(e.userId)+'\')">Mark former</button>':'<button class="btn small secondary" onclick="hrRejoin(\''+esc(e.userId)+'\')">Rejoin</button>'}</td></tr>`).join('')}</tbody></table>`;
}
async function hrEditEmployee(uid){
 const e=HR_EMPLOYEES.find(x=>x.userId===uid);if(!e)return;
 openModal(`<h3>Edit employee profile · ${esc(uid)}</h3><div class="sub">This edits job and personal profile fields only. Employee ID and application role are managed separately.</div><div class="formgrid">
 <div class="field"><label>Employee name</label><input id="hrEditName" value="${esc(e.name)}"></div>
 <div class="field"><label>Date of birth</label><input id="hrEditDob" type="date" value="${esc(e.dateOfBirth||'')}"></div>
 <div class="field"><label>Designation / job title</label><input id="hrEditDesignation" value="${esc(e.designation||'')}"></div>
 <div class="field"><label>Department</label><input id="hrEditDepartment" value="${esc(e.department||'')}"></div>
 <div class="field"><label>Plant / location</label><input id="hrEditPlant" value="${esc(e.plant||'')}"></div>
 <div class="field"><label>Email</label><input id="hrEditEmail" value="${esc(e.email||'')}"></div>
 <div class="field"><label>Phone</label><input id="hrEditPhone" value="${esc(e.phone||'')}"></div></div>
 <div class="actions"><button class="btn" onclick="hrSaveEmployeeProfile('${esc(uid)}')">Save profile</button><button class="btn secondary" onclick="closeModal()">Cancel</button></div>`)
}
async function hrSaveEmployeeProfile(uid){
 try{await api('POST','/api/hr/employees/'+encodeURIComponent(uid)+'/profile',{name:$('hrEditName').value,dateOfBirth:$('hrEditDob').value,
  designation:$('hrEditDesignation').value,department:$('hrEditDepartment').value,plant:$('hrEditPlant').value,email:$('hrEditEmail').value,phone:$('hrEditPhone').value});
 closeModal();await renderHRPage()}catch(e){alert(e.message)}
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
PAGES.hr=['hr','overtime'];PAGES.employee=['hr','overtime'];
const _hrRenderNewPage=renderNewPage;
renderNewPage=function(p){if(p==='hr'){renderHRPage().catch(e=>alert(e.message));return}_hrRenderNewPage(p)};
const _hrShowPage=showPage;
showPage=function(p){_hrShowPage(p);if(p==='hr')$('pageTitle').textContent=ME&&ME.role==='employee'?'My Employee Profile':'HR Management'};
