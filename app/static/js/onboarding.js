const $=selector=>document.querySelector(selector);
const csrf=$('meta[name="csrf-token"]').content;
async function request(url,data,method='POST') {
  const multipart=data instanceof FormData;
  const response=await fetch(url,{method,headers:{'X-CSRF-Token':csrf,...(multipart||method==='GET'?{}:{'Content-Type':'application/json'})},body:method==='GET'?undefined:multipart?data:JSON.stringify(data),signal:AbortSignal.timeout(90000)});
  const result=await response.json();
  if(!response.ok)throw new Error(Object.values(result.fields||{}).join(' ')||result.error||'Unable to save. Try again.');
  return result;
}
$('.logout').addEventListener('click',async event=>{
  event.target.disabled=true;
  try{await request('/auth/logout',{});location.assign('/login');}catch(error){event.target.disabled=false;alert(error.message);}
});
$('#onboarding-form').addEventListener('submit',()=>{if($('#continue'))$('#continue').disabled=true;$('#save-status').textContent='Saving your progress…';});
const school=$('#school-search'),results=$('#school-results'),campus=$('#campus');
let searchVersion=0,timer;
if(school){
  school.addEventListener('input',()=>{
    $('#school-id').value='';campus.replaceChildren(new Option('Select a school first',''));results.replaceChildren();
    clearTimeout(timer);const version=++searchVersion;
    timer=setTimeout(async()=>{
      if(school.value.trim().length<2)return;
      $('#directory-status').textContent='Searching official records…';
      try{
        const data=await request('/api/onboarding/schools?q='+encodeURIComponent(school.value),null,'GET');
        if(version!==searchVersion)return;
        results.replaceChildren();school.setAttribute('aria-expanded','true');
        $('#directory-status').textContent=data.items.length?'Select an institution below.':'No matching records. Submit a directory correction request.';
        for(const item of data.items){
          const button=document.createElement('button');button.type='button';button.role='option';button.textContent=item.display_name||item.official_name;
          button.addEventListener('click',async()=>{
            const selectedVersion=++searchVersion;
            school.value=item.official_name;$('#school-id').value=item.id;results.replaceChildren();school.setAttribute('aria-expanded','false');
            campus.replaceChildren(new Option('Loading campuses…',''));$('#directory-status').textContent='Loading verified campuses…';
            try{
              const data=await request('/api/onboarding/campuses?school_id='+encodeURIComponent(item.id),null,'GET');
              if(selectedVersion!==searchVersion)return;
              campus.replaceChildren(new Option('Select campus',''));
              for(const value of data.items)campus.add(new Option(value.official_name,value.id));
              if(item.campus_id){
                campus.value=item.campus_id;
                $('#directory-status').textContent=`Selected ${item.official_name} (${item.campus_name||''})`;
              }else if(data.items.length===1){
                campus.value=data.items[0].id;
                $('#directory-status').textContent='';
              }else{
                $('#directory-status').textContent=data.items.length?'Select a campus from the dropdown.':'No verified campus available. Please submit a correction.';
              }
            }catch(error){$('#directory-status').textContent=error.message;}
          });results.append(button);
        }
      }catch(error){$('#directory-status').textContent=error.message;}
    },250);
  });

  const resolveTypedSchool=async()=>{
    const val=(school.value||'').trim();
    if(!val)return;
    const lower=val.toLowerCase();
    if((lower.includes('batangas state')||lower.includes('batstateu')||lower.includes('bsu'))&&lower.includes('alangilan')){
      school.value='Batangas State University';
      $('#school-id').value='ched-04071';
      results.replaceChildren();school.setAttribute('aria-expanded','false');
      campus.replaceChildren(new Option('Loading campuses…',''));
      try{
        const data=await request('/api/onboarding/campuses?school_id=ched-04071',null,'GET');
        campus.replaceChildren(new Option('Select campus',''));
        for(const value of data.items)campus.add(new Option(value.official_name,value.id));
        campus.value='batstateu-alangilan';
        $('#directory-status').textContent='Selected Batangas State University (Alangilan Campus)';
      }catch(error){$('#directory-status').textContent=error.message;}
    }
  };
  school.addEventListener('blur',resolveTypedSchool);
  school.addEventListener('change',resolveTypedSchool);
  school.addEventListener('keydown',event=>{if(event.key==='ArrowDown'){event.preventDefault();results.querySelector('button')?.focus();}});
  results.addEventListener('keydown',event=>{
    if(event.key==='ArrowDown'){event.preventDefault();event.target.nextElementSibling?.focus();}
    if(event.key==='ArrowUp'){event.preventDefault();(event.target.previousElementSibling||school).focus();}
    if(event.key==='Escape'){results.replaceChildren();school.focus();school.setAttribute('aria-expanded','false');}
  });
  $('#directory-correction').addEventListener('click',async()=>{
    const details=prompt('Enter the official school/campus name and an official website link if available.');
    if(!details)return;
    try{await request('/api/onboarding/directory-request',{details});$('#directory-status').textContent='Correction request saved for review. No unverified directory record was created.';}catch(error){$('#directory-status').textContent=error.message;}
  });
}
$('#allowance-frequency')?.addEventListener('change',event=>{
  const none=event.target.value==='No regular allowance';$('#allowance-amount').readOnly=none;
  if(none)$('#allowance-amount').value='0.00';
});
const fileInput = $('#schedule-file');
const dialog = $('#schedule-review');
let uploadId = null;
let selectedFile = null;
let previewUrl = null;
let currentSubjects = {};
const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

function count() {
  const rows = [...document.querySelectorAll('#review-rows tr.review-row')];
  const codes = new Set();
  let unresolvedCount = 0;

  for (const row of rows) {
    const code = (row.querySelector('[name=subjectCode]')?.value || '').trim();
    if (!code || code.toLowerCase() === 'unresolved') {
      unresolvedCount++;
    } else {
      codes.add(code.toUpperCase());
    }
  }

  const countEl = $('#review-count');
  if (countEl) {
    countEl.textContent = `${codes.size} ${codes.size === 1 ? 'subject' : 'subjects'} · ${rows.length} class ${rows.length === 1 ? 'meeting' : 'meetings'}`;
  }

  const pill = $('#review-status-pill');
  if (pill) {
    if (unresolvedCount > 0) {
      pill.textContent = `TIMETABLE EXTRACTION · ${unresolvedCount} ACTION REQUIRED`;
      pill.style.background = '#fef3c7';
      pill.style.color = '#92400e';
    } else {
      pill.textContent = 'TIMETABLE EXTRACTION · VERIFIED';
      pill.style.background = '#D6FFF6';
      pill.style.color = '#231651';
    }
  }

  const warnEl = $('#review-warnings');
  if (warnEl) {
    if (unresolvedCount === 0) {
      warnEl.style.display = 'none';
      warnEl.textContent = '';
    } else {
      warnEl.style.display = 'block';
    }
  }
}

function renderSubjects() {
  const container = $('#review-subjects');
  if (!container) return;

  const rows = [...document.querySelectorAll('#review-rows tr.review-row')];
  const codeStats = {};

  for (const row of rows) {
    const code = (row.querySelector('[name=subjectCode]')?.value || '').trim().toUpperCase();
    if (!code || code === 'UNRESOLVED') continue;
    if (!codeStats[code]) {
      codeStats[code] = { count: 0 };
    }
    codeStats[code].count++;
  }

  for (const code of Object.keys(codeStats)) {
    if (!(code in currentSubjects)) {
      currentSubjects[code] = '';
    }
  }

  container.replaceChildren();

  const codes = Object.keys(codeStats).sort();
  if (codes.length === 0) {
    const p = document.createElement('p');
    p.style.gridColumn = '1 / -1';
    p.style.fontSize = '13px';
    p.style.color = '#777';
    p.style.margin = '4px 0';
    p.textContent = 'No course codes detected yet. Assign codes to meetings below to set titles.';
    container.append(p);
    return;
  }

  for (const code of codes) {
    const card = document.createElement('div');
    card.className = 'subject-card';
    card.style.background = '#fff';
    card.style.border = '1px solid #dcd7e6';
    card.style.borderRadius = '8px';
    card.style.padding = '10px 12px';
    card.style.display = 'flex';
    card.style.flexDirection = 'column';
    card.style.gap = '6px';

    const header = document.createElement('div');
    header.style.display = 'flex';
    header.style.justifyContent = 'space-between';
    header.style.alignItems = 'center';

    const codeSpan = document.createElement('strong');
    codeSpan.style.fontFamily = 'monospace';
    codeSpan.style.fontSize = '13px';
    codeSpan.style.color = '#231651';
    codeSpan.textContent = code;

    const countSpan = document.createElement('span');
    countSpan.style.fontSize = '11px';
    countSpan.style.color = '#666';
    countSpan.textContent = `${codeStats[code].count} ${codeStats[code].count === 1 ? 'class' : 'classes'}`;

    header.append(codeSpan, countSpan);

    const input = document.createElement('input');
    input.type = 'text';
    input.className = 'subject-title-input';
    input.placeholder = 'e.g. Official Course Name';
    input.value = currentSubjects[code] || '';
    input.style.height = '32px';
    input.style.padding = '4px 8px';
    input.style.fontSize = '12px';
    input.style.border = '1px solid #ccc';
    input.style.borderRadius = '6px';
    input.style.width = '100%';
    input.style.boxSizing = 'border-box';

    input.addEventListener('input', e => {
      currentSubjects[code] = e.target.value.trim();
    });

    card.append(header, input);
    container.append(card);
  }
}

function addRow(values = {}) {
  const tbody = $('#review-rows');
  if (!tbody) return;

  const tr = document.createElement('tr');
  const rawCode = (values.subjectCode || '').trim();
  const isUnresolved = values.unresolved || !rawCode || rawCode.toLowerCase() === 'unresolved';

  tr.className = `review-row ${isUnresolved ? 'unresolved-row' : ''}`;

  // 1. Subject Code cell
  const tdCode = document.createElement('td');
  if (isUnresolved) {
    const badge = document.createElement('span');
    badge.className = 'unresolved-badge';
    badge.style.display = 'inline-block';
    badge.style.background = '#fef3c7';
    badge.style.color = '#92400e';
    badge.style.fontSize = '10px';
    badge.style.fontWeight = '700';
    badge.style.padding = '2px 6px';
    badge.style.borderRadius = '4px';
    badge.style.marginBottom = '4px';
    badge.textContent = '⚠️ Action Required';
    tdCode.append(badge);
    tdCode.append(document.createElement('br'));
  }

  const codeInput = document.createElement('input');
  codeInput.type = 'text';
  codeInput.name = 'subjectCode';
  codeInput.required = true;
  codeInput.placeholder = isUnresolved ? 'Enter code' : 'Code';
  codeInput.value = isUnresolved ? '' : rawCode;
  codeInput.style.fontWeight = '600';
  codeInput.style.fontFamily = 'monospace';
  codeInput.style.textTransform = 'uppercase';
  if (isUnresolved) {
    codeInput.style.borderColor = '#d97706';
    codeInput.style.background = '#fffdfa';
  }

  codeInput.addEventListener('input', () => {
    const val = codeInput.value.trim();
    if (val && val.toLowerCase() !== 'unresolved') {
      tr.classList.remove('unresolved-row');
      codeInput.style.borderColor = '#ccc';
      codeInput.style.background = '#fff';
      const b = tdCode.querySelector('.unresolved-badge');
      if (b) b.remove();
    }
    renderSubjects();
    count();
  });
  tdCode.append(codeInput);

  // 2. Day cell
  const tdDay = document.createElement('td');
  const daySelect = document.createElement('select');
  daySelect.name = 'dayOfWeek';
  daySelect.required = true;
  daySelect.add(new Option('Select day', ''));
  for (const d of days) {
    const opt = new Option(d, d);
    if (values.dayOfWeek === d) opt.selected = true;
    daySelect.add(opt);
  }
  daySelect.addEventListener('change', count);
  tdDay.append(daySelect);

  // 3. Start time cell
  const tdStart = document.createElement('td');
  const startInput = document.createElement('input');
  startInput.type = 'time';
  startInput.name = 'startTime';
  startInput.required = true;
  startInput.value = values.startTime || '';
  startInput.addEventListener('input', count);
  tdStart.append(startInput);

  // 4. End time cell
  const tdEnd = document.createElement('td');
  const endInput = document.createElement('input');
  endInput.type = 'time';
  endInput.name = 'endTime';
  endInput.required = true;
  endInput.value = values.endTime || '';
  endInput.addEventListener('input', count);
  tdEnd.append(endInput);

  // 5. Room cell
  const tdRoom = document.createElement('td');
  const roomInput = document.createElement('input');
  roomInput.type = 'text';
  roomInput.name = 'room';
  roomInput.placeholder = 'Room';
  roomInput.value = values.room || '';
  tdRoom.append(roomInput);

  // 6. Details cell
  const tdDetails = document.createElement('td');
  const details = document.createElement('details');
  const summary = document.createElement('summary');
  summary.style.cursor = 'pointer';
  summary.style.color = '#555';
  summary.style.fontSize = '11px';
  summary.style.userSelect = 'none';
  summary.textContent = 'Details';
  details.append(summary);

  const pop = document.createElement('div');
  pop.style.display = 'flex';
  pop.style.flexDirection = 'column';
  pop.style.gap = '4px';
  pop.style.paddingTop = '6px';
  pop.style.minWidth = '130px';

  const secInput = document.createElement('input');
  secInput.type = 'text';
  secInput.name = 'section';
  secInput.placeholder = 'Section';
  secInput.value = values.section || '';
  secInput.style.height = '28px';
  secInput.style.fontSize = '11px';

  const instInput = document.createElement('input');
  instInput.type = 'text';
  instInput.name = 'instructor';
  instInput.placeholder = 'Instructor';
  instInput.value = values.instructor || '';
  instInput.style.height = '28px';
  instInput.style.fontSize = '11px';

  const typeSelect = document.createElement('select');
  typeSelect.name = 'sessionType';
  typeSelect.style.height = '28px';
  typeSelect.style.fontSize = '11px';
  for (const t of ['Lecture', 'Laboratory', 'Studio', 'Clinical', 'Fieldwork', 'Other']) {
    const opt = new Option(t, t);
    if ((values.sessionType || 'Lecture').toLowerCase() === t.toLowerCase()) opt.selected = true;
    typeSelect.add(opt);
  }

  pop.append(secInput, instInput, typeSelect);
  details.append(pop);
  tdDetails.append(details);

  // 7. Action cell
  const tdAction = document.createElement('td');
  tdAction.style.textAlign = 'center';
  const delBtn = document.createElement('button');
  delBtn.type = 'button';
  delBtn.className = 'text-button delete-row';
  delBtn.style.color = '#b44646';
  delBtn.style.fontSize = '16px';
  delBtn.style.padding = '4px 8px';
  delBtn.style.lineHeight = '1';
  delBtn.title = 'Delete class meeting';
  delBtn.textContent = '✕';
  delBtn.addEventListener('click', () => {
    tr.remove();
    renderSubjects();
    count();
  });
  tdAction.append(delBtn);

  tr.append(tdCode, tdDay, tdStart, tdEnd, tdRoom, tdDetails, tdAction);
  tbody.append(tr);
}

function review(result) {
  uploadId = result.upload_id;
  const docEl = $('#review-document');
  if (docEl) docEl.textContent = result.filename || '';

  const warnEl = $('#review-warnings');
  if (warnEl) {
    const warnings = result.warnings || [];
    if (warnings.length > 0) {
      warnEl.style.display = 'block';
      warnEl.textContent = warnings.join(' ') + ' Please verify and correct unresolved fields against your official schedule.';
    } else {
      warnEl.style.display = 'none';
      warnEl.textContent = '';
    }
  }

  currentSubjects = {};
  if (Array.isArray(result.subjects)) {
    for (const s of result.subjects) {
      if (s && s.code) currentSubjects[s.code] = s.name || '';
    }
  }

  const tbody = $('#review-rows');
  if (tbody) tbody.replaceChildren();

  const rows = result.rows || [];
  for (const row of rows) {
    if (row.subjectCode && !row.unresolved && !(row.subjectCode in currentSubjects)) {
      currentSubjects[row.subjectCode] = row.subjectName || '';
    }
    addRow(row);
  }

  if (!rows.length) {
    addRow({ sessionType: 'Lecture' });
  }

  renderSubjects();
  count();

  const statusEl = $('#review-status');
  if (statusEl) statusEl.textContent = '';

  if (dialog && !dialog.open) {
    dialog.showModal();
  }
}

function select(file) {
  selectedFile = file;
  const uploadBtn = $('#upload-schedule');
  const summaryCard = $('#file-summary-card');
  const summaryText = $('#file-summary');
  const previewImg = $('#file-preview');

  if (!file) {
    if (uploadBtn) uploadBtn.disabled = true;
    if (summaryCard) summaryCard.style.display = 'none';
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
      previewUrl = null;
    }
    if (previewImg) previewImg.hidden = true;
    return;
  }

  if (summaryText) {
    summaryText.textContent = `${file.name} · ${(file.size / 1024 / 1024).toFixed(2)} MB`;
  }
  if (summaryCard) summaryCard.style.display = 'block';
  if (uploadBtn) uploadBtn.disabled = false;

  if (previewUrl) URL.revokeObjectURL(previewUrl);
  if (previewImg) {
    previewImg.hidden = true;
    if (['image/png', 'image/jpeg'].includes(file.type)) {
      previewUrl = URL.createObjectURL(file);
      previewImg.src = previewUrl;
      previewImg.hidden = false;
    }
  }
}

if (fileInput) {
  fileInput.addEventListener('change', () => select(fileInput.files[0]));

  const drop = $('#drop-zone');
  if (drop) {
    for (const evt of ['dragenter', 'dragover']) {
      drop.addEventListener(evt, e => {
        e.preventDefault();
        drop.classList.add('drag');
      });
    }
    drop.addEventListener('dragleave', () => drop.classList.remove('drag'));
    drop.addEventListener('drop', e => {
      e.preventDefault();
      drop.classList.remove('drag');
      if (e.dataTransfer?.files?.length) {
        select(e.dataTransfer.files[0]);
      }
    });
  }

  $('#remove-file')?.addEventListener('click', () => {
    fileInput.value = '';
    select(null);
    const st = $('#upload-status');
    if (st) st.textContent = '';
  });

  $('#upload-schedule')?.addEventListener('click', async event => {
    if (!selectedFile) {
      $('#upload-status').textContent = 'Please choose a schedule document first.';
      return;
    }
    const maxMb = Number($('#schedule-file').dataset.maxMb || 10);
    if (selectedFile.size > maxMb * 1024 * 1024) {
      $('#upload-status').textContent = `Maximum file size is ${maxMb} MB.`;
      return;
    }

    event.target.disabled = true;
    $('#upload-status').textContent = 'Validating your document and extracting classes locally…';

    try {
      const data = new FormData();
      data.append('file', selectedFile);
      const res = await request('/api/onboarding/extract', data);
      review(res);
      $('#upload-status').textContent = 'Extraction complete. Please review and confirm your schedule.';
    } catch (error) {
      $('#upload-status').textContent = error.name === 'TimeoutError'
        ? 'Extraction timed out. Retry or upload a smaller document.'
        : error.message;
    } finally {
      event.target.disabled = false;
    }
  });

  const resumeButtons = document.querySelectorAll('#resume-review, .resume-review-btn');
  for (const btn of resumeButtons) {
    btn.addEventListener('click', async () => {
      try {
        const data = await request('/api/onboarding/draft', null, 'GET');
        if (data && data.upload_id) {
          review(data);
        } else {
          $('#upload-status').textContent = 'Upload a document to start a review.';
        }
      } catch (error) {
        $('#upload-status').textContent = error.message;
      }
    });
  }

  request('/api/onboarding/draft', null, 'GET').then(data => {
    if (data && data.upload_id) {
      for (const btn of resumeButtons) {
        if (btn.style.display === 'none') {
          btn.style.display = 'inline-block';
        }
      }
    }
  }).catch(() => {});
}

$('#add-class')?.addEventListener('click', () => {
  addRow({ sessionType: 'Lecture' });
  renderSubjects();
  count();
});

$('#close-review')?.addEventListener('click', () => dialog?.close());

$('#reupload')?.addEventListener('click', () => {
  dialog?.close();
  fileInput?.click();
});

$('#confirm-schedule')?.addEventListener('click', async event => {
  if (!dialog) return;

  const inputs = [...dialog.querySelectorAll('#review-rows input, #review-rows select')];
  for (const input of inputs) {
    if (!input.reportValidity()) return;
  }

  const rows = [...document.querySelectorAll('#review-rows tr.review-row')];
  if (!rows.length) {
    $('#review-status').textContent = 'Add at least one class meeting before confirming.';
    return;
  }

  for (const row of rows) {
    const code = (row.querySelector('[name=subjectCode]')?.value || '').trim();
    if (!code || code.toLowerCase() === 'unresolved') {
      $('#review-status').textContent = 'Please assign a valid subject code to all meetings (resolve any highlighted rows).';
      row.querySelector('[name=subjectCode]')?.focus();
      return;
    }
  }

  const subjectsMap = {};
  for (const [code, name] of Object.entries(currentSubjects)) {
    if (code && code.toLowerCase() !== 'unresolved') {
      subjectsMap[code] = name.trim() || code;
    }
  }

  const rowsData = rows.map(row => {
    const code = row.querySelector('[name=subjectCode]').value.trim().toUpperCase();
    const name = (currentSubjects[code] || '').trim() || code;
    if (!subjectsMap[code]) subjectsMap[code] = name;
    return {
      subjectCode: code,
      subjectName: name,
      dayOfWeek: row.querySelector('[name=dayOfWeek]').value,
      startTime: row.querySelector('[name=startTime]').value,
      endTime: row.querySelector('[name=endTime]').value,
      room: row.querySelector('[name=room]')?.value.trim() || '',
      section: row.querySelector('[name=section]')?.value.trim() || '',
      instructor: row.querySelector('[name=instructor]')?.value.trim() || '',
      sessionType: row.querySelector('[name=sessionType]')?.value || 'Lecture'
    };
  });

  event.target.disabled = true;
  $('#review-status').textContent = 'Validating and saving all classes…';

  try {
    await request('/api/onboarding/confirm', {
      upload_id: uploadId,
      rows: rowsData,
      subjects: subjectsMap
    });
    location.assign('/onboarding?step=4');
  } catch (error) {
    $('#review-status').textContent = error.message;
  } finally {
    event.target.disabled = false;
  }
});

// Step 5 Weekly Calendar vs List View Toggle
const btnShowCal = $('#btn-show-cal');
const btnShowList = $('#btn-show-list');
const calView = $('#step5-calendar-view');
const listView = $('#step5-list-view');

if (btnShowCal && btnShowList && calView && listView) {
  btnShowCal.addEventListener('click', () => {
    btnShowCal.classList.add('active');
    btnShowList.classList.remove('active');
    calView.style.display = 'block';
    listView.style.display = 'none';
  });

  btnShowList.addEventListener('click', () => {
    btnShowList.classList.add('active');
    btnShowCal.classList.remove('active');
    calView.style.display = 'none';
    listView.style.display = 'block';
  });
}

