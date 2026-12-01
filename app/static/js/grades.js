const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const csrf = $('meta[name="csrf-token"]')?.content || '';

const gradebookEl = $('#gradebook-data');
const gradebook = gradebookEl ? JSON.parse(gradebookEl.textContent) : { subjects: [], templates: [] };

async function v2Action(action, payload) {
  const response = await fetch(`/api/v2/${action}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Request failed.');
  return data;
}

async function postJson(url, body) {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Request failed.');
  return data;
}

function getSubject(subjectId) {
  return gradebook.subjects.find(s => s.subjectId === subjectId);
}

function showModal(id) {
  const dlg = document.getElementById(id);
  if (dlg) {
    dlg.dataset.dirty = 'false';
    dlg.showModal();
  }
}

// ================= 1. SEARCH & FILTERS =================
let activeConfigFilter = 'all';

function applyCardFilters() {
  const query = ($('#grade-subject-search')?.value || '').trim().toLowerCase();
  const term = $('#grade-term-filter')?.value || '';
  $$('#gradebook-grid .gradebook-card').forEach(card => {
    const isConf = card.dataset.configured === 'true';
    const cardTerm = card.dataset.term || '';
    const hay = card.dataset.search || '';
    const matchFilter =
      activeConfigFilter === 'all' ||
      (activeConfigFilter === 'configured' && isConf) ||
      (activeConfigFilter === 'unconfigured' && !isConf);
    const matchTerm = !term || cardTerm === term;
    const matchSearch = !query || hay.includes(query);
    card.style.display = matchFilter && matchTerm && matchSearch ? '' : 'none';
  });
}

$$('[data-grade-filter]').forEach(btn => {
  btn.addEventListener('click', () => {
    $$('[data-grade-filter]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    activeConfigFilter = btn.dataset.gradeFilter;
    applyCardFilters();
  });
});

$('#grade-term-filter')?.addEventListener('change', applyCardFilters);
$('#grade-subject-search')?.addEventListener('input', applyCardFilters);

// ================= 2. GLOBAL GRADING TEMPLATES =================
let selectedTemplateId = null;

function renderTemplatesList() {
  const listEl = $('#templates-list');
  if (!listEl) return;
  listEl.replaceChildren();
  for (const tpl of gradebook.templates) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `template-list-btn ${tpl.id === selectedTemplateId ? 'active' : ''}`;
    const title = document.createElement('span');
    title.textContent = tpl.name;
    const meta = document.createElement('small');
    meta.style.color = '#6b647b';
    meta.textContent = `${tpl.highestGrade} to ${tpl.lowestGrade} · Pass ${tpl.passingThreshold}%${tpl.isDefault ? ' · Default' : ''}`;
    btn.append(title, meta);
    btn.addEventListener('click', () => loadTemplateIntoEditor(tpl));
    listEl.append(btn);
  }
}

function loadTemplateIntoEditor(tpl) {
  selectedTemplateId = tpl?.id || null;
  $('#tpl-id').value = tpl?.id || '';
  $('#tpl-name').value = tpl?.name || '';
  $('#tpl-scale-type').value = tpl?.scaleType || 'custom';
  $('#tpl-direction').value = tpl?.direction || 'higher_better';
  $('#tpl-highest').value = tpl?.highestGrade || '';
  $('#tpl-lowest').value = tpl?.lowestGrade || '';
  $('#tpl-passing').value = tpl?.passingThreshold ?? 75;
  $('#tpl-precision').value = String(tpl?.decimalPrecision ?? 2);
  $('#tpl-rounding').value = tpl?.roundingRule || 'half_up';
  $('#tpl-bands-text').value = tpl?.bandsText || '';
  $('#tpl-default').checked = Boolean(tpl?.isDefault);
  $('#tpl-bands-wrap').style.display = $('#tpl-scale-type').value === 'percentage' ? 'none' : '';
  $('#tpl-status').textContent = '';
  $('#btn-duplicate-template').disabled = !selectedTemplateId;
  $('#btn-archive-template').disabled = !selectedTemplateId;
  renderTemplatesList();
}

$('#tpl-scale-type')?.addEventListener('change', e => {
  $('#tpl-bands-wrap').style.display = e.target.value === 'percentage' ? 'none' : '';
  if (e.target.value === 'numerical_lower_better') $('#tpl-direction').value = 'lower_better';
});

$('#btn-new-template')?.addEventListener('click', () => {
  loadTemplateIntoEditor({
    id: '',
    name: '',
    scaleType: 'custom',
    direction: 'higher_better',
    highestGrade: '100',
    lowestGrade: '0',
    passingThreshold: 75,
    decimalPrecision: 2,
    roundingRule: 'half_up',
    bandsText: '90 = A\n75 = B\n0 = F',
    isDefault: false,
  });
});

$('#btn-grading-settings')?.addEventListener('click', () => {
  const first = gradebook.templates.find(t => t.isDefault) || gradebook.templates[0];
  loadTemplateIntoEditor(first);
});

$('#template-editor-form')?.addEventListener('submit', async e => {
  e.preventDefault();
  const statusEl = $('#tpl-status');
  statusEl.textContent = 'Saving template…';
  try {
    const fd = new FormData(e.target);
    const payload = Object.fromEntries(fd);
    payload.isDefault = $('#tpl-default').checked;
    if (!payload.id) delete payload.id;
    await v2Action('grading-template', payload);
    location.reload();
  } catch (err) {
    statusEl.textContent = err.message;
  }
});

$('#btn-duplicate-template')?.addEventListener('click', async () => {
  if (!selectedTemplateId) return;
  try {
    await v2Action('grading-template-duplicate', { id: selectedTemplateId });
    location.reload();
  } catch (err) {
    $('#tpl-status').textContent = err.message;
  }
});

$('#btn-archive-template')?.addEventListener('click', async () => {
  if (!selectedTemplateId || !confirm('Archive this grading template? Existing subjects keep their saved snapshot.')) return;
  try {
    await v2Action('archive', { kind: 'gradingTemplates', id: selectedTemplateId });
    location.reload();
  } catch (err) {
    $('#tpl-status').textContent = err.message;
  }
});

// ================= 3. SUBJECT GRADING SETTINGS =================
let policyCategories = [];
let policySubjectOriginalCategories = [];

function updatePolicyWeightSummary() {
  let basisPoints = 0;
  for (const cat of policyCategories) {
    const val = Number(cat.weight);
    if (!Number.isNaN(val) && val > 0) {
      basisPoints += Math.round(val * 100);
    }
  }
  const totalPct = basisPoints / 100;
  const diff = (10000 - basisPoints) / 100;
  $('#policy-total-weight').textContent = `${totalPct}%`;
  const bar = $('#policy-weight-bar');
  const feedback = $('#policy-weight-feedback');
  const saveBtn = $('#btn-save-policy');

  bar.style.width = `${Math.min(100, Math.max(0, totalPct))}%`;
  if (basisPoints === 10000) {
    bar.style.background = '#318573';
    feedback.style.color = '#17685b';
    feedback.textContent = 'Exact 100% — ready to save';
    saveBtn.disabled = false;
  } else if (basisPoints < 10000) {
    bar.style.background = '#6654a4';
    feedback.style.color = '#5a3f96';
    feedback.textContent = `${diff}% remaining`;
    saveBtn.disabled = true;
  } else {
    bar.style.background = '#c93b3b';
    feedback.style.color = '#991b1b';
    feedback.textContent = `${Math.abs(diff)}% excess (must equal 100%)`;
    saveBtn.disabled = true;
  }

  // Check if any removed original category has assessments
  const currentIds = new Set(policyCategories.map(c => c.id).filter(Boolean));
  const removedWithAssessments = policySubjectOriginalCategories.filter(
    c => !currentIds.has(c.id) && c.assessmentCount > 0
  );
  const guard = $('#policy-removal-guard');
  if (removedWithAssessments.length > 0) {
    guard.style.display = 'block';
    const sel = $('#policy-reassign-cat');
    sel.replaceChildren(new Option('Select target category', ''));
    for (const c of policyCategories) {
      if (c.id && c.name.trim()) sel.add(new Option(c.name, c.id));
    }
  } else {
    guard.style.display = 'none';
  }
}

function renderPolicyCategories() {
  const listEl = $('#policy-categories-list');
  listEl.replaceChildren();
  policyCategories.forEach((cat, idx) => {
    const row = document.createElement('div');
    row.className = 'policy-cat-row';

    const nameInput = document.createElement('input');
    nameInput.type = 'text';
    nameInput.placeholder = 'Category name';
    nameInput.value = cat.name || '';
    nameInput.required = true;
    nameInput.addEventListener('input', () => {
      cat.name = nameInput.value;
    });

    const weightInput = document.createElement('input');
    weightInput.type = 'number';
    weightInput.step = '0.01';
    weightInput.min = '0.01';
    weightInput.max = '100';
    weightInput.placeholder = '%';
    weightInput.value = cat.weight ?? '';
    weightInput.required = true;
    weightInput.addEventListener('input', () => {
      cat.weight = weightInput.value;
      updatePolicyWeightSummary();
    });

    const methodSelect = document.createElement('select');
    methodSelect.add(new Option('Total points (default)', 'total_points'));
    methodSelect.add(new Option('Equal assessment weight', 'equal_weight'));
    methodSelect.add(new Option('Custom weighted', 'custom_weighted'));
    methodSelect.value = cat.calculationMethod || 'total_points';
    methodSelect.addEventListener('change', () => {
      cat.calculationMethod = methodSelect.value;
    });

    const controls = document.createElement('div');
    controls.className = 'policy-cat-controls';

    const upBtn = document.createElement('button');
    upBtn.type = 'button';
    upBtn.className = 'text-button';
    upBtn.textContent = '↑';
    upBtn.disabled = idx === 0;
    upBtn.addEventListener('click', () => {
      [policyCategories[idx - 1], policyCategories[idx]] = [policyCategories[idx], policyCategories[idx - 1]];
      renderPolicyCategories();
    });

    const downBtn = document.createElement('button');
    downBtn.type = 'button';
    downBtn.className = 'text-button';
    downBtn.textContent = '↓';
    downBtn.disabled = idx === policyCategories.length - 1;
    downBtn.addEventListener('click', () => {
      [policyCategories[idx + 1], policyCategories[idx]] = [policyCategories[idx], policyCategories[idx + 1]];
      renderPolicyCategories();
    });

    const delBtn = document.createElement('button');
    delBtn.type = 'button';
    delBtn.className = 'text-button';
    delBtn.style.color = '#991b1b';
    delBtn.textContent = '✕';
    delBtn.addEventListener('click', () => {
      policyCategories.splice(idx, 1);
      renderPolicyCategories();
    });

    controls.append(upBtn, downBtn, delBtn);
    row.append(nameInput, weightInput, methodSelect, controls);
    listEl.append(row);
  });
  updatePolicyWeightSummary();
}

function openSubjectPolicyModal(subjectId) {
  const subj = getSubject(subjectId);
  if (!subj) return;
  const policy = subj.policy || {};
  $('#policy-subject-id').value = subjectId;
  $('#subject-policy-title').textContent = `Grading Settings — ${subj.subjectCode || subj.subjectName}`;
  $('#subject-policy-subtitle').textContent = `${subj.subjectName} · Configure grading scale and categories totaling 100%.`;

  const tplSel = $('#policy-template-id');
  tplSel.replaceChildren(new Option('Custom / Percentage (0–100%)', ''));
  for (const tpl of gradebook.templates) {
    tplSel.add(new Option(tpl.name, tpl.id));
  }
  const defaultTpl = gradebook.templates.find(t => t.isDefault);
  tplSel.value = policy.templateId || (subj.configured ? '' : (defaultTpl?.id || ''));

  $('#policy-passing').value = policy.passingThreshold ?? defaultTpl?.passingThreshold ?? 75;
  $('#policy-target').value = policy.targetGrade || '';
  $('#policy-rounding').value = policy.roundingRule || defaultTpl?.roundingRule || 'half_up';
  $('#policy-precision').value = String(policy.decimalPrecision ?? defaultTpl?.decimalPrecision ?? 2);
  $('#policy-final-confirmed').checked = Boolean(policy.finalConfirmed);
  $('#policy-archive-removed').checked = false;
  $('#policy-status').textContent = '';

  policySubjectOriginalCategories = subj.categories || [];
  policyCategories = policySubjectOriginalCategories.map(c => ({
    id: c.id,
    name: c.name,
    weight: c.weight,
    calculationMethod: c.calculationMethod || 'total_points',
  }));
  renderPolicyCategories();
  showModal('subject-policy-modal');
}

$('#policy-template-id')?.addEventListener('change', e => {
  const tpl = gradebook.templates.find(t => t.id === e.target.value);
  if (tpl) {
    $('#policy-passing').value = tpl.passingThreshold;
    $('#policy-rounding').value = tpl.roundingRule || 'half_up';
    $('#policy-precision').value = String(tpl.decimalPrecision ?? 2);
  }
});

$('#btn-add-policy-category')?.addEventListener('click', () => {
  policyCategories.push({ id: '', name: '', weight: '', calculationMethod: 'total_points' });
  renderPolicyCategories();
});

$$('.js-suggest-cat').forEach(btn => {
  btn.addEventListener('click', () => {
    const name = btn.dataset.name;
    if (policyCategories.some(c => c.name.trim().toLowerCase() === name.toLowerCase())) return;
    policyCategories.push({ id: '', name, weight: '', calculationMethod: 'total_points' });
    renderPolicyCategories();
  });
});

$('#subject-policy-form')?.addEventListener('submit', async e => {
  e.preventDefault();
  const statusEl = $('#policy-status');
  statusEl.textContent = 'Validating and saving…';
  try {
    const payload = {
      subjectId: $('#policy-subject-id').value,
      templateId: $('#policy-template-id').value,
      mode: $('#policy-template-id').value ? 'template' : 'percentage',
      passingThreshold: $('#policy-passing').value,
      targetGrade: $('#policy-target').value,
      roundingRule: $('#policy-rounding').value,
      decimalPrecision: $('#policy-precision').value,
      finalConfirmed: $('#policy-final-confirmed').checked,
      categories: policyCategories.map(c => ({
        id: c.id || undefined,
        name: c.name.trim(),
        weight: c.weight,
        calculationMethod: c.calculationMethod || 'total_points',
      })),
      reassignToCategoryId: $('#policy-reassign-cat')?.value || undefined,
      archiveCategoryAssessments: $('#policy-archive-removed')?.checked || false,
    };
    await v2Action('grading-policy', payload);
    location.reload();
  } catch (err) {
    statusEl.textContent = err.message;
  }
});

// ================= 4. ADD / EDIT ASSESSMENT =================
function updateAssessmentPreview() {
  const obt = Number($('#ass-obtained').value);
  const max = Number($('#ass-max').value);
  const preview = $('#ass-pct-preview');
  if ($('#ass-obtained').value === '' || $('#ass-max').value === '' || Number.isNaN(obt) || Number.isNaN(max)) {
    preview.textContent = '—';
    return;
  }
  if (max <= 0) {
    preview.textContent = 'Max score must be > 0';
    return;
  }
  if (obt < 0 || obt > max) {
    preview.textContent = 'Obtained score must be 0 to max';
    return;
  }
  preview.textContent = `${((obt / max) * 100).toFixed(2)}%`;
}

function toggleCustomWeightField(subjectId) {
  const subj = getSubject(subjectId);
  const catId = $('#ass-category-id').value;
  const cat = subj?.categories?.find(c => c.id === catId);
  const show = cat?.calculationMethod === 'custom_weighted';
  $('#ass-custom-weight-wrap').style.display = show ? 'block' : 'none';
  $('#ass-weight').required = Boolean(show);
}

function openAssessmentModal(subjectId, assessmentId = null) {
  const subj = getSubject(subjectId);
  if (!subj || !subj.configured) {
    openSubjectPolicyModal(subjectId);
    return;
  }
  $('#ass-id').value = assessmentId || '';
  $('#ass-subject-id').value = subjectId;
  $('#assessment-modal-title').textContent = assessmentId ? 'Edit Assessment' : 'Add Assessment';
  $('#assessment-modal-subtitle').textContent = `${subj.subjectCode ? subj.subjectCode + ' — ' : ''}${subj.subjectName}`;

  const catSel = $('#ass-category-id');
  catSel.replaceChildren();
  for (const cat of subj.categories) {
    catSel.add(new Option(`${cat.name} (${cat.weight}%)`, cat.id));
  }

  if (assessmentId) {
    const item = subj.records.find(r => r.id === assessmentId);
    if (item) {
      $('#ass-title').value = item.title || '';
      catSel.value = item.categoryId || subj.categories[0]?.id || '';
      $('#ass-obtained').value = item.obtainedScore ?? item.score ?? '';
      $('#ass-max').value = item.maxScore ?? 100;
      $('#ass-weight').value = item.weight || '';
      $('#ass-date').value = item.assessmentDate || '';
      $('#ass-period').value = item.gradingPeriod || '';
      $('#ass-task-id').value = item.taskId || '';
      $('#ass-notes').value = item.notes || '';
    }
  } else {
    $('#assessment-form').reset();
    $('#ass-id').value = '';
    $('#ass-subject-id').value = subjectId;
    catSel.value = subj.categories[0]?.id || '';
  }

  $('#ass-status').textContent = '';
  updateAssessmentPreview();
  toggleCustomWeightField(subjectId);
  showModal('assessment-modal');
}

$('#ass-obtained')?.addEventListener('input', updateAssessmentPreview);
$('#ass-max')?.addEventListener('input', updateAssessmentPreview);
$('#ass-category-id')?.addEventListener('change', () => toggleCustomWeightField($('#ass-subject-id').value));

$('#assessment-form')?.addEventListener('submit', async e => {
  e.preventDefault();
  const statusEl = $('#ass-status');
  statusEl.textContent = 'Saving assessment…';
  try {
    const payload = Object.fromEntries(new FormData(e.target));
    if (!payload.id) delete payload.id;
    await v2Action('grades', payload);
    location.reload();
  } catch (err) {
    statusEl.textContent = err.message;
  }
});

// ================= 5. TARGET CALCULATOR =================
function updateTargetSnapshot(subjectId) {
  const snap = $('#target-subject-snapshot');
  const subj = getSubject(subjectId);
  if (!subj || !subj.configured) {
    snap.style.display = 'none';
    return;
  }
  snap.style.display = 'block';
  snap.innerHTML = `
    <div style="display:grid;grid-template-columns:repeat(2,1fr);gap:8px;font-size:12px;">
      <div>Earned weighted points: <strong>${subj.earnedPoints} / 100</strong></div>
      <div>Remaining weight: <strong>${subj.remainingWeight}%</strong></div>
      <div>Current standing: <strong>${subj.currentStanding !== null ? subj.currentStanding + '%' : 'Not graded'}</strong></div>
      <div>Passing threshold: <strong>${subj.passingThreshold}%</strong> (${subj.scaleName})</div>
    </div>
  `;
}

function openTargetModal(subjectId = '') {
  const sel = $('#target-subject-id');
  if (subjectId) sel.value = subjectId;
  const subj = getSubject(sel.value);
  $('#target-value').value = subj?.policy?.targetGrade || '';
  $('#target-result-status').textContent = '';
  updateTargetSnapshot(sel.value);
  showModal('target-calculator-modal');
}

$('#target-subject-id')?.addEventListener('change', e => updateTargetSnapshot(e.target.value));

$('#target-form')?.addEventListener('submit', async e => {
  e.preventDefault();
  const statusEl = $('#target-result-status');
  statusEl.textContent = 'Calculating…';
  try {
    const res = await postJson('/api/v2/grade-target', {
      subjectId: $('#target-subject-id').value,
      target: $('#target-value').value,
    });
    statusEl.textContent = `${res.message} (${res.assumption})`;
  } catch (err) {
    statusEl.textContent = err.message;
  }
});

// ================= 6. DETAILED SUBJECT GRADEBOOK =================
let activeGradebookSubjectId = null;

function openGradebookModal(subjectId) {
  const subj = getSubject(subjectId);
  if (!subj) return;
  activeGradebookSubjectId = subjectId;
  $('#gb-modal-title').textContent = `${subj.subjectCode ? subj.subjectCode + ' — ' : ''}${subj.subjectName}`;
  $('#gb-modal-subtitle').textContent = `Scale: ${subj.scaleName} · Passing: ${subj.passingThreshold ?? 'Not set'}% · ${subj.isFinal ? 'Final Grade' : 'Provisional Standing'}`;

  const body = $('#gb-modal-body');
  const standingText = subj.isFinal
    ? `${subj.finalGrade}%`
    : (subj.currentStanding !== null ? `${subj.currentStanding}%` : 'Not graded');

  let html = `
    <div class="stats-grid" style="grid-template-columns:repeat(4,1fr);">
      <div class="stat-card"><span>${subj.isFinal ? 'Final Grade' : 'Current Standing'}</span><strong>${standingText}</strong><small>${subj.gradeLabel}</small></div>
      <div class="stat-card"><span>Earned Points</span><strong>${subj.earnedPoints} / 100</strong><small>${subj.passingStatus}</small></div>
      <div class="stat-card"><span>Category Coverage</span><strong>${subj.coveragePct}%</strong><small>${subj.remainingWeight}% ungraded</small></div>
      <div class="stat-card"><span>Target Grade</span><strong>${subj.policy?.targetGrade || '—'}</strong><small>${subj.assessmentCount} assessments</small></div>
    </div>
  `;

  if (subj.categories?.length) {
    html += '<h4 style="margin:12px 0 6px;">Category Breakdown</h4><div class="gradebook-categories-list">';
    for (const cat of subj.categories) {
      html += `
        <div class="gradebook-cat-item">
          <div class="gradebook-cat-top">
            <div><strong>${cat.name}</strong> <span class="muted">(${cat.weight}% weight)</span></div>
            <div>${cat.isGraded ? `<strong>${cat.percentage}%</strong> · ${cat.weightedContribution} / ${cat.weight} pts` : `<span class="muted">Not graded</span>`}</div>
          </div>
          <div class="cat-progress-track"><div class="cat-progress-fill" style="width:${Math.min(100, cat.percentage || 0)}%;background:#6654a4;"></div></div>
        </div>
      `;
    }
    html += '</div>';
  }

  if (subj.records?.length) {
    html += '<h4 style="margin:12px 0 6px;">Assessment History</h4><div class="cat-assessments-body" style="border:0;padding:0;">';
    for (const item of subj.records) {
      const cat = subj.categories?.find(c => c.id === item.categoryId);
      const scoreText = item.maxScore ? `${item.obtainedScore} / ${item.maxScore} (${item.calculatedPercentage}%)` : `${item.calculatedPercentage}%`;
      html += `
        <div class="cat-assessment-row">
          <div>
            <strong>${item.title}</strong> <span class="pill">${cat ? cat.name : 'Assessment'}</span>
            <div class="muted" style="font-size:11.5px;">${scoreText}${item.assessmentDate ? ' · ' + item.assessmentDate : ''}${item.notes ? ' · ' + item.notes : ''}</div>
          </div>
          <div style="display:flex;gap:6px;">
            <button type="button" class="button small outline js-gb-edit" data-id="${item.id}">Edit</button>
            <button type="button" class="button small outline js-gb-archive" data-id="${item.id}" style="color:#991b1b;">Archive</button>
          </div>
        </div>
      `;
    }
    html += '</div>';
  }

  if (subj.legacyRecords?.length) {
    html += '<h4 style="margin:12px 0 6px;">Legacy Assessments (Requires Category Migration)</h4>';
    for (const item of subj.legacyRecords) {
      html += `
        <div class="cat-assessment-row">
          <div><strong>${item.title}</strong> · ${item.score}% (${item.weight || 0}% legacy weight)</div>
          <button type="button" class="button small outline js-migrate-legacy" data-id="${item.id}">Migrate to Category</button>
        </div>
      `;
    }
  }

  body.innerHTML = html;

  body.querySelectorAll('.js-gb-edit').forEach(btn => {
    btn.addEventListener('click', () => {
      $('#gradebook-modal').close();
      openAssessmentModal(subjectId, btn.dataset.id);
    });
  });
  body.querySelectorAll('.js-gb-archive').forEach(btn => {
    btn.addEventListener('click', () => archiveAssessment(btn.dataset.id));
  });
  body.querySelectorAll('.js-migrate-legacy').forEach(btn => {
    btn.addEventListener('click', () => openLegacyMigrateModal(subjectId, btn.dataset.id));
  });

  showModal('gradebook-modal');
}

$('#gb-btn-settings')?.addEventListener('click', () => {
  $('#gradebook-modal').close();
  openSubjectPolicyModal(activeGradebookSubjectId);
});
$('#gb-btn-target')?.addEventListener('click', () => {
  $('#gradebook-modal').close();
  openTargetModal(activeGradebookSubjectId);
});
$('#gb-btn-add')?.addEventListener('click', () => {
  $('#gradebook-modal').close();
  openAssessmentModal(activeGradebookSubjectId);
});

// ================= 7. LEGACY MIGRATION & ARCHIVE =================
function openLegacyMigrateModal(subjectId, assessmentId) {
  const subj = getSubject(subjectId);
  const item = subj?.legacyRecords?.find(r => r.id === assessmentId);
  if (!subj || !item) return;
  if (!subj.configured) {
    alert('Configure subject grading categories first before migrating legacy assessments.');
    return;
  }
  $('#gradebook-modal')?.close();
  $('#mig-id').value = assessmentId;
  $('#mig-subject-id').value = subjectId;
  $('#mig-desc').textContent = `Migrating "${item.title}" (previously ${item.score}%, ${item.weight || 0}% weight).`;
  const sel = $('#mig-category-id');
  sel.replaceChildren();
  for (const c of subj.categories) sel.add(new Option(c.name, c.id));
  $('#mig-obtained').value = item.score ?? 0;
  $('#mig-max').value = 100;
  $('#mig-confirm').checked = false;
  $('#mig-status').textContent = '';
  showModal('legacy-migrate-modal');
}

$('#legacy-migrate-form')?.addEventListener('submit', async e => {
  e.preventDefault();
  try {
    const payload = Object.fromEntries(new FormData(e.target));
    payload.confirm = $('#mig-confirm').checked;
    await v2Action('grades-migrate-legacy', payload);
    location.reload();
  } catch (err) {
    $('#mig-status').textContent = err.message;
  }
});

async function archiveAssessment(id) {
  if (!confirm('Archive this assessment? Your subject grade will be recalculated.')) return;
  try {
    await v2Action('archive', { kind: 'grades', id });
    location.reload();
  } catch (err) {
    alert(err.message);
  }
}

// ================= 8. CARD BUTTON DELEGATION =================
document.addEventListener('click', e => {
  const settingsBtn = e.target.closest('.js-subject-settings');
  if (settingsBtn) return openSubjectPolicyModal(settingsBtn.dataset.subjectId);

  const addBtn = e.target.closest('.js-add-assessment');
  if (addBtn) return openAssessmentModal(addBtn.dataset.subjectId);

  const editBtn = e.target.closest('.js-edit-assessment');
  if (editBtn) return openAssessmentModal(editBtn.dataset.subjectId, editBtn.dataset.assessmentId);

  const archiveBtn = e.target.closest('.js-archive-assessment');
  if (archiveBtn) return archiveAssessment(archiveBtn.dataset.id);

  const targetBtn = e.target.closest('.js-subject-target');
  if (targetBtn) return openTargetModal(targetBtn.dataset.subjectId);

  const gbBtn = e.target.closest('.js-open-gradebook');
  if (gbBtn) return openGradebookModal(gbBtn.dataset.subjectId);

  const toggleCats = e.target.closest('.js-toggle-card-cats');
  if (toggleCats) {
    const card = toggleCats.closest('.gradebook-card');
    if (card) {
      const expanded = card.classList.toggle('is-expanded');
      toggleCats.textContent = expanded ? 'Categories ▴' : 'Categories ▾';
    }
  }
});
