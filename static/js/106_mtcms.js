/* SECTION: MTCMS policy administration UI
   V4F22 owns policy publication and the integration outbox only.
   Training assignments, assessment records and qualification decisions remain in MTCMS. */

const MTCMS_RESOURCES = ['reactor','column','flaker','batch','sample','qc','bmr'];
let MTCMS_POLICIES = [];
let MTCMS_RULES = [];

const _mdTiles106 = mdTiles;
mdTiles = function () {
  return _mdTiles106().concat([['mtcms','▣','Training Policy (MTCMS)','Versioned training requirements and manufacturing operation mapping']]);
};

const _mdOpen106 = mdOpen;
mdOpen = async function (v) {
  await _mdOpen106(v);
  if (v === 'mtcms') await mtcmsReload();
};

async function mtcmsReload() {
  const el = $('mdMtcms');
  if (!el) return;
  el.innerHTML = '<div class="panelhead"><h3>Training policy</h3></div><div class="sub">Loading policy versions…</div>';
  try {
    const r = await api('GET', '/api/mtcms/policies');
    MTCMS_POLICIES = Array.isArray(r.policies) ? r.policies : [];
    mtcmsRender();
  } catch (e) {
    el.innerHTML = '<div class="notice bad">Unable to load training policies: ' + esc(e.message) + '</div><div class="actions"><button class="btn secondary" onclick="mtcmsReload()">Retry</button></div>';
  }
}

function mtcmsStatus(status) {
  const styles = { active:'g', draft:'a', superseded:'b' };
  return '<span class="pill ' + (styles[status] || '') + '">' + esc(status || 'unknown') + '</span>';
}

function mtcmsScopeText(applicability) {
  applicability = applicability || {};
  const labels = { company:'Company', department:'Department', sub_department:'Sub-department', designation:'Designation', shift:'Shift' };
  const parts = Object.keys(labels).filter(k => Array.isArray(applicability[k]) && applicability[k].length)
    .map(k => labels[k] + ': ' + applicability[k].join(', '));
  return parts.length ? parts.map(esc).join(' · ') : 'All employees (subject to MTCMS applicability rules)';
}

function mtcmsRender() {
  const el = $('mdMtcms');
  if (!el) return;
  const rows = MTCMS_POLICIES.map(p => {
    const actions = '<button class="btn small secondary" onclick="mtcmsViewPolicy(' + Number(p.id) + ')">View</button> ' +
      (p.status === 'draft' ? '<button class="btn small secondary" onclick="mtcmsEditPolicy(' + Number(p.id) + ')">Edit draft</button> <button class="btn small" onclick="mtcmsBeginActivate(' + Number(p.id) + ')">Activate</button>' : '');
    return '<tr><td><b>#' + Number(p.id) + ' · ' + esc(p.name) + '</b></td><td>' + mtcmsStatus(p.status) + '</td>' +
      '<td>' + esc(p.createdBy || '—') + '</td><td>' + esc(p.effectiveAt ? fmt(p.effectiveAt) : '—') + '</td>' +
      '<td>' + (p.rules || []).length + '</td><td>' + mtcmsScopeText(p.applicability) + '</td><td>' + actions + '</td></tr>';
  }).join('');
  el.innerHTML = '<div class="heading"><div><div class="eyebrow">ADMIN CONTROL · MTCMS</div><h2>Training Policy</h2>' +
    '<div class="sub">Create versioned requirements for the external Manufacturing Training & Competency Management System.</div></div>' +
    '<button class="btn" onclick="mtcmsNewPolicy()">＋ New policy draft</button></div>' +
    '<div class="notice"><b>Integration boundary:</b> V4F22 stores policy versions and sends employee events. MTCMS remains authoritative for assignments, attendance, assessments, approvals, expiry and qualification. Saving or activating a policy here does not itself block manufacturing operations.</div>' +
    '<div class="panel"><div class="panelhead"><h3>Policy versions</h3><button class="btn small secondary" onclick="mtcmsReload()">Refresh</button></div>' +
    '<div class="tw"><table><thead><tr><th>Policy</th><th>Status</th><th>Created by</th><th>Effective</th><th>Rules</th><th>Applicability</th><th>Actions</th></tr></thead><tbody>' +
    (rows || '<tr><td colspan="7" class="sub">No training policy has been created yet.</td></tr>') +
    '</tbody></table></div><div class="sub" style="margin-top:10px">Superseded versions remain visible for traceability. Create a new draft to change an active policy; active versions are immutable.</div></div>';
}

function mtcmsNewPolicy() {
  MTCMS_RULES = [];
  mtcmsEditorDialog({
    id:null, name:'', reason:'', applicability:{},
    settings:{new_joiners:true,pass_mark:70,max_attempts:3,department_approval:true,qa_approval:false,validity_days:365,reminders_days:[30,15,7],restrict_until_cleared:true}
  });
}

function mtcmsEditPolicy(id) {
  const p = MTCMS_POLICIES.find(x => Number(x.id) === Number(id));
  if (!p || p.status !== 'draft') { alert('Only draft policies can be edited.'); return; }
  MTCMS_RULES = (p.rules || []).map(r => ({...r}));
  mtcmsEditorDialog({...p, settings:{...(p.settings || {})}, applicability:{...(p.applicability || {})}, reason:''});
}

function mtcmsCsvValues(value) {
  return String(value || '').split(',').map(x => x.trim()).filter(Boolean);
}

function mtcmsReadEditor() {
  const val = id => $(id) ? $(id).value : '';
  const checked = id => !!($(id) && $(id).checked);
  const rules = [...document.querySelectorAll('.mtcms-rule')].map(row => ({
    operation: row.querySelector('.mtcms-operation').value.trim(),
    resource_type: row.querySelector('.mtcms-resource').value,
    training_programme_id: row.querySelector('.mtcms-programme').value.trim(),
    mandatory: row.querySelector('.mtcms-mandatory').checked
  }));
  return {
    id: $('mtcmsPolicyId').value ? Number($('mtcmsPolicyId').value) : null,
    name: val('mtcmsName').trim(),
    reason: val('mtcmsReason').trim(),
    applicability: {
      company: mtcmsCsvValues(val('mtcmsCompany')),
      department: mtcmsCsvValues(val('mtcmsDepartment')),
      sub_department: mtcmsCsvValues(val('mtcmsSubDepartment')),
      designation: mtcmsCsvValues(val('mtcmsDesignation')),
      shift: mtcmsCsvValues(val('mtcmsShift'))
    },
    settings: {
      new_joiners: checked('mtcmsNewJoiners'),
      pass_mark: Number(val('mtcmsPassMark')),
      max_attempts: Number(val('mtcmsMaxAttempts')),
      department_approval: checked('mtcmsDeptApproval'),
      qa_approval: checked('mtcmsQaApproval'),
      validity_days: Number(val('mtcmsValidity')),
      reminders_days: mtcmsCsvValues(val('mtcmsReminders')).map(Number),
      restrict_until_cleared: checked('mtcmsRestrict')
    },
    rules
  };
}

function mtcmsRuleRowsHtml() {
  return MTCMS_RULES.map((r, i) =>
    '<div class="panel mtcms-rule" style="padding:10px;margin:8px 0">' +
    '<div class="formgrid" style="grid-template-columns:2fr 1fr 2fr auto">' +
    '<div class="field"><label>Operation code</label><input class="mtcms-operation" maxlength="120" value="' + esc(r.operation || '') + '" placeholder="reactor.batch.start"></div>' +
    '<div class="field"><label>Resource type</label><select class="mtcms-resource">' + MTCMS_RESOURCES.map(x => '<option value="' + x + '"' + (r.resource_type === x ? ' selected' : '') + '>' + x + '</option>').join('') + '</select></div>' +
    '<div class="field"><label>MTCMS programme ID</label><input class="mtcms-programme" maxlength="120" value="' + esc(r.training_programme_id || '') + '" placeholder="Programme ID from MTCMS"></div>' +
    '<div class="field"><label>Mandatory</label><label><input type="checkbox" class="mtcms-mandatory"' + (r.mandatory === false ? '' : ' checked') + '> Yes</label></div>' +
    '</div><div class="actions"><button class="btn small red" onclick="mtcmsRemoveRule(' + i + ')">Remove rule</button></div></div>'
  ).join('') || '<div class="sub">No operation rules added. Do not activate until the approved training-to-operation map is complete.</div>';
}

function mtcmsEditorDialog(data) {
  const s = data.settings || {};
  const a = data.applicability || {};
  const field = (label,id,value,placeholder) => '<div class="field"><label>' + label + '</label><input id="' + id + '" value="' + esc(value || '') + '" placeholder="' + esc(placeholder || '') + '"></div>';
  const lockedField = (label,id,value) => '<div class="field"><label>' + label + '</label><input id="' + id + '" value="' + esc(value || '') + '" disabled><small class="sub">Unavailable until the employee source provides this field.</small></div>';
  const tick = (label,id,value) => '<label style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="' + id + '"' + (value ? ' checked' : '') + '> ' + label + '</label>';
  openModal('<h3>' + (data.id ? 'Edit training policy draft' : 'New training policy draft') + '</h3>' +
    '<input type="hidden" id="mtcmsPolicyId" value="' + (data.id || '') + '">' +
    '<div class="formgrid">' + field('Policy name','mtcmsName',data.name) +
    field('Change reason (required)','mtcmsReason',data.reason,'Why is this policy being created or changed?') + '</div>' +
    '<h4>Employee applicability</h4><div class="sub">Enter comma-separated exact values. Leave a scope empty when the policy is not limited by that dimension. Company currently maps to the plant field in V4F22.</div>' +
    '<div class="formgrid">' + field('Company / plant','mtcmsCompany',(a.company || []).join(',')) +
    field('Department','mtcmsDepartment',(a.department || []).join(',')) +
    field('Sub-department','mtcmsSubDepartment',(a.sub_department || []).join(',')) +
    field('Designation','mtcmsDesignation',(a.designation || []).join(',')) +
    field('Shift','mtcmsShift',(a.shift || []).join(',')) + '</div>' +
    '<h4>Training settings</h4><div class="formgrid">' +
    '<div class="field"><label>Pass mark (%)</label><input id="mtcmsPassMark" type="number" min="0" max="100" step="0.1" value="' + esc(s.pass_mark ?? 70) + '"></div>' +
    '<div class="field"><label>Maximum attempts</label><input id="mtcmsMaxAttempts" type="number" min="1" max="20" step="1" value="' + esc(s.max_attempts ?? 3) + '"></div>' +
    '<div class="field"><label>Validity (days)</label><input id="mtcmsValidity" type="number" min="1" max="3650" step="1" value="' + esc(s.validity_days ?? 365) + '"></div>' +
    field('Reminder offsets (days before expiry)','mtcmsReminders',(s.reminders_days || [30,15,7]).join(','),'30,15,7') + '</div>' +
    '<div style="display:grid;gap:8px;margin:12px 0">' +
    tick('Apply to new joiners','mtcmsNewJoiners',s.new_joiners !== false) +
    tick('Department evaluation / approval required','mtcmsDeptApproval',s.department_approval !== false) +
    tick('QA approval required','mtcmsQaApproval',!!s.qa_approval) +
    tick('Restrict mapped operations until clearance','mtcmsRestrict',s.restrict_until_cleared !== false) + '</div>' +
    '<h4>Operation-to-training rules</h4><div class="sub">Use stable operation codes and programme IDs confirmed by MTCMS and approved by the site. The adapter does not enforce these mappings yet.</div>' +
    '<div id="mtcmsRuleRows">' + mtcmsRuleRowsHtml() + '</div>' +
    '<div class="actions"><button class="btn secondary" onclick="mtcmsAddRule()">＋ Add operation rule</button></div>' +
    '<div class="actions"><button class="btn" onclick="mtcmsSaveDraft()">Save draft</button><button class="btn secondary" onclick="closeModal()">Cancel</button></div>');
}

function mtcmsAddRule() {
  const current = mtcmsReadEditor();
  MTCMS_RULES = current.rules.concat([{operation:'',resource_type:'reactor',training_programme_id:'',mandatory:true}]);
  mtcmsEditorDialog(current);
}

function mtcmsRemoveRule(index) {
  const current = mtcmsReadEditor();
  MTCMS_RULES = current.rules.filter((_,i) => i !== index);
  mtcmsEditorDialog(current);
}

async function mtcmsSaveDraft() {
  const d = mtcmsReadEditor();
  if (!d.name || !d.reason) { alert('Policy name and change reason are required.'); return; }
  if (d.settings.pass_mark < 0 || d.settings.pass_mark > 100 ||
      !Number.isInteger(d.settings.max_attempts) || d.settings.max_attempts < 1 || d.settings.max_attempts > 20 ||
      !Number.isInteger(d.settings.validity_days) || d.settings.validity_days < 1 || d.settings.validity_days > 3650 ||
      d.settings.reminders_days.some(x => !Number.isInteger(x) || x < 0 || x > 365)) {
    alert('Check the pass mark, attempts, validity and reminder offsets.'); return;
  }
  for (const r of d.rules) {
    if (!r.operation || !/^[a-z][a-z0-9_.-]{2,119}$/.test(r.operation) || !r.training_programme_id) {
      alert('Every rule needs a valid operation code and MTCMS programme ID.'); return;
    }
  }
  const body = {name:d.name,reason:d.reason,applicability:d.applicability,settings:d.settings,rules:d.rules};
  try {
    await api(d.id ? 'PUT' : 'POST', d.id ? '/api/mtcms/policies/' + d.id : '/api/mtcms/policies', body);
    closeModal();
    await mtcmsReload();
  } catch (e) { alert(e.message); }
}

function mtcmsViewPolicy(id) {
  const p = MTCMS_POLICIES.find(x => Number(x.id) === Number(id));
  if (!p) return;
  const rules = (p.rules || []).map(r => '<tr><td>' + esc(r.operation) + '</td><td>' + esc(r.resource_type) + '</td><td>' + esc(r.training_programme_id) + '</td><td>' + (r.mandatory ? 'Yes' : 'No') + '</td></tr>').join('');
  openModal('<h3>Training policy #' + Number(p.id) + ' · ' + esc(p.name) + '</h3>' +
    '<p>' + mtcmsStatus(p.status) + '</p><p class="sub">Created by ' + esc(p.createdBy || '—') + ' · ' + esc(p.createdAt ? fmt(p.createdAt) : '—') + '</p>' +
    '<p><b>Reason:</b> ' + esc(p.reason || '—') + '</p><p><b>Applicability:</b> ' + mtcmsScopeText(p.applicability) + '</p>' +
    '<p><b>Settings:</b> ' + esc(JSON.stringify(p.settings || {})) + '</p>' +
    '<div class="tw"><table><thead><tr><th>Operation</th><th>Resource</th><th>MTCMS programme</th><th>Mandatory</th></tr></thead><tbody>' +
    (rules || '<tr><td colspan="4">No operation rules.</td></tr>') + '</tbody></table></div>' +
    '<div class="actions"><button class="btn secondary" onclick="closeModal()">Close</button>' +
    (p.status === 'draft' ? '<button class="btn" onclick="closeModal();mtcmsEditPolicy(' + Number(p.id) + ')">Edit draft</button>' : '') + '</div>');
}

function mtcmsBeginActivate(id) {
  const p = MTCMS_POLICIES.find(x => Number(x.id) === Number(id));
  if (!p || p.status !== 'draft') return;
  openModal('<h3>Activate policy #' + Number(id) + '</h3>' +
    '<div class="notice"><b>Confirm before activation.</b> Check that applicability, programme IDs and operation mappings have been approved by the responsible training owner and QA. Activation does not connect or enforce MTCMS by itself.</div>' +
    '<div class="field"><label>Activation reason (required)</label><input id="mtcmsActivationReason" maxlength="500"></div>' +
    '<div class="actions"><button class="btn" onclick="mtcmsActivate(' + Number(id) + ')">Activate policy</button><button class="btn secondary" onclick="closeModal()">Cancel</button></div>');
}

async function mtcmsActivate(id) {
  const reason = $('mtcmsActivationReason').value.trim();
  if (!reason) { alert('Activation reason is required.'); return; }
  try {
    await api('POST', '/api/mtcms/policies/' + id + '/activate', {reason});
    closeModal();
    await mtcmsReload();
  } catch (e) { alert(e.message); }
}
