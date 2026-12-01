const $ = s => document.querySelector(s);
const csrf = $('meta[name="csrf-token"]')?.content || '';
const scEl = $('#smart-commute-data');
const scData = scEl ? JSON.parse(scEl.textContent) : {};

let watchId = null;
let lastRouteSentAt = 0;
let startingCommute = false;

function getLastValidLocation() {
  try {
    const raw = sessionStorage.getItem('unisync-last-loc');
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (Date.now() - parsed.ts > 30 * 60 * 1000) return null;
    return parsed;
  } catch {
    return null;
  }
}

function saveLastValidLocation(pos) {
  try {
    sessionStorage.setItem('unisync-last-loc', JSON.stringify({
      latitude: pos.coords.latitude,
      longitude: pos.coords.longitude,
      accuracy: pos.coords.accuracy,
      ts: Date.now(),
    }));
  } catch {}
}

async function postCommute(url, body) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'Commute request failed.');
  return data;
}

function setLocPill(text) {
  const locPill = $('#sc-loc-pill');
  if (locPill) locPill.textContent = `Location: ${text}`;
}

function applySmartCommuteUpdate(updated) {
  if (!updated || !updated.hasNextClass) return;
  const pill = $('#sc-status-pill');
  if (pill) pill.textContent = updated.statusLabel;
  if (updated.locationState) {
    setLocPill(updated.locationState.replaceAll('_', ' '));
  }
  const isActive = Boolean(updated.activeSession);
  if ($('#sc-m1-val')) $('#sc-m1-val').textContent = isActive ? updated.etaIfLeavingNowLabel : updated.recommendedDepartureLabel;
  if ($('#sc-m1-sub')) $('#sc-m1-sub').textContent = isActive ? updated.arrivalStatusLabel : `Includes ${updated.bufferMinutes}m buffer`;
  if ($('#sc-m2-val')) $('#sc-m2-val').textContent = isActive ? `${updated.arrivalMarginMinutes} min` : updated.etaIfLeavingNowLabel;
  if ($('#sc-travel-mins')) $('#sc-travel-mins').textContent = `${updated.travelMinutes} min`;
  if ($('#sc-m4-val')) {
    $('#sc-m4-val').textContent = isActive
      ? (updated.distanceKm !== null && updated.distanceKm !== undefined ? `${updated.distanceKm} km` : 'Unavailable')
      : `${updated.arrivalMarginMinutes} min`;
  }
}

async function sendLocationUpdate(pos, extra = {}) {
  const now = Date.now();
  if (!extra.forceRefresh && now - lastRouteSentAt < 60000) return;
  lastRouteSentAt = now;
  const endpoint = scData.activeSession ? '/api/v2/commute/update' : '/api/v2/commute/estimate';
  try {
    const res = await postCommute(endpoint, {
      latitude: pos.coords.latitude,
      longitude: pos.coords.longitude,
      accuracy: pos.coords.accuracy,
      ...extra,
    });
    applySmartCommuteUpdate(res.smart || res);
  } catch (err) {
    console.warn('Commute location update skipped:', err.message);
  }
}

function stopWatcher() {
  if (watchId !== null && 'geolocation' in navigator) {
    navigator.geolocation.clearWatch(watchId);
    watchId = null;
  }
}

function accuracyLabel(acc) {
  const m = Math.round(acc);
  if (acc <= 50) return `Precise (±${m}m)`;
  if (acc <= 150) return `Approximate (±${m}m)`;
  return `Low accuracy (±${m}m)`;
}

function startWatcher() {
  if (!('geolocation' in navigator) || watchId !== null) return;
  watchId = navigator.geolocation.watchPosition(
    p => {
      saveLastValidLocation(p);
      setLocPill(accuracyLabel(p.coords.accuracy));
      sendLocationUpdate(p);
    },
    err => {
      const last = getLastValidLocation();
      if (err.code === err.PERMISSION_DENIED) {
        localStorage.setItem('unisync-geo-denied', 'true');
        setLocPill('Permission denied');
        stopWatcher();
      } else if (last) {
        const minsAgo = Math.max(1, Math.round((Date.now() - last.ts) / 60000));
        setLocPill(`Last known (${minsAgo}m ago)`);
      } else {
        setLocPill(err.code === err.TIMEOUT ? 'Timed out' : 'Temporarily unavailable');
      }
    },
    { enableHighAccuracy: false, maximumAge: 60000, timeout: 15000 }
  );
}

function requestBrowserLocation(manualTrigger = false, shouldWatch = false) {
  return new Promise(resolve => {
    if (!('geolocation' in navigator)) {
      setLocPill('Unavailable on this browser');
      resolve(getLastValidLocation());
      return;
    }
    if (localStorage.getItem('unisync-geo-denied') === 'true' && !manualTrigger) {
      setLocPill('Permission denied');
      resolve(null);
      return;
    }
    setLocPill('Retrieving location…');
    navigator.geolocation.getCurrentPosition(
      pos => {
        localStorage.removeItem('unisync-geo-denied');
        saveLastValidLocation(pos);
        setLocPill(accuracyLabel(pos.coords.accuracy));
        sendLocationUpdate(pos, { forceRefresh: manualTrigger });
        if (shouldWatch) startWatcher();
        resolve({ latitude: pos.coords.latitude, longitude: pos.coords.longitude, accuracy: pos.coords.accuracy });
      },
      err => {
        const last = getLastValidLocation();
        if (err.code === err.PERMISSION_DENIED) {
          localStorage.setItem('unisync-geo-denied', 'true');
          setLocPill('Permission denied');
          resolve(null);
          return;
        }
        if (last) {
          const minsAgo = Math.max(1, Math.round((Date.now() - last.ts) / 60000));
          setLocPill(`Last known (${minsAgo}m ago)`);
          resolve(last);
        } else {
          setLocPill(err.code === err.TIMEOUT ? 'Timed out' : 'Temporarily unavailable');
          resolve(null);
        }
      },
      { enableHighAccuracy: false, maximumAge: 60000, timeout: 10000 }
    );
  });
}

// Auto-acquire ONLY if pre-commute location is enabled or an active commute is running (stop when already arrived!)
if (scData.hasNextClass && !scData.isOnline && !scData.arrivedSession && (scData.activeSession || scData.prefs?.locationEnabled)) {
  requestBrowserLocation(false, Boolean(scData.activeSession));
}

$('#sc-undo-arrival')?.addEventListener('click', async e => {
  if (!confirm('Reset arrival confirmation for this commute?')) return;
  const btn = e.currentTarget;
  btn.disabled = true;
  try {
    await postCommute('/api/v2/commute/undo-arrival', { sessionId: btn.dataset.sessionId });
    location.reload();
  } catch (err) {
    alert(err.message);
    btn.disabled = false;
  }
});

$('#sc-enable-loc-btn')?.addEventListener('click', async () => {
  localStorage.removeItem('unisync-geo-denied');
  await postCommute('/api/v2/commute/prefs', { locationEnabled: true }).catch(() => {});
  await requestBrowserLocation(true, Boolean(scData.activeSession));
});

// "I'm on my way" -> creates persistent SQLite commute session
$('#sc-start-trip')?.addEventListener('click', async e => {
  if (startingCommute) return;
  const btn = e.currentTarget;
  const occ = btn.dataset.occ;
  const feedback = $('#sc-feedback');
  startingCommute = true;
  btn.disabled = true;
  btn.textContent = 'Starting commute…';
  if (feedback) feedback.textContent = '';

  try {
    let loc = getLastValidLocation();
    if (!loc && localStorage.getItem('unisync-geo-denied') !== 'true') {
      loc = await requestBrowserLocation(true, false);
    }
    const payload = { occurrenceKey: occ, forceRefresh: true };
    if (loc && loc.latitude !== undefined) {
      payload.latitude = loc.latitude;
      payload.longitude = loc.longitude;
      payload.accuracy = loc.accuracy;
    }
    await postCommute('/api/v2/commute/start', payload);
    location.reload();
  } catch (err) {
    if (feedback) feedback.textContent = err.message;
    btn.disabled = false;
    btn.textContent = "I'm on my way";
    startingCommute = false;
  }
});

// "I've arrived" -> completes session & stops tracking
$('#sc-ive-arrived')?.addEventListener('click', async e => {
  const btn = e.currentTarget;
  btn.disabled = true;
  btn.textContent = 'Completing…';
  try {
    stopWatcher();
    await postCommute('/api/v2/commute/arrive', { sessionId: btn.dataset.sessionId });
    location.reload();
  } catch (err) {
    alert(err.message);
    btn.disabled = false;
    btn.textContent = "✓ I've arrived";
  }
});

// "End commute" -> cancels session & stops tracking
$('#sc-end-commute')?.addEventListener('click', async e => {
  if (!confirm('End this active commute session?')) return;
  const btn = e.currentTarget;
  btn.disabled = true;
  try {
    stopWatcher();
    await postCommute('/api/v2/commute/cancel', { sessionId: btn.dataset.sessionId });
    location.reload();
  } catch (err) {
    alert(err.message);
    btn.disabled = false;
  }
});

$('#sc-mode-select')?.addEventListener('change', async e => {
  try {
    const url = scData.activeSession ? '/api/v2/commute/update' : '/api/v2/commute/estimate';
    const last = getLastValidLocation();
    const payload = { travelMode: e.target.value, forceRefresh: true };
    if (last) {
      payload.latitude = last.latitude;
      payload.longitude = last.longitude;
      payload.accuracy = last.accuracy;
    }
    const res = await postCommute(url, payload);
    applySmartCommuteUpdate(res.smart || res);
  } catch (err) {
    alert(err.message);
  }
});

$('#sc-not-at-campus')?.addEventListener('click', async () => {
  const last = getLastValidLocation();
  const payload = { manualOffCampus: true };
  if (last) {
    payload.latitude = last.latitude;
    payload.longitude = last.longitude;
    payload.accuracy = last.accuracy;
  }
  const url = scData.activeSession ? '/api/v2/commute/update' : '/api/v2/commute/estimate';
  const res = await postCommute(url, payload);
  applySmartCommuteUpdate(res.smart || res);
});

// Optional post-commute transportation expense logging
document.querySelectorAll('[data-open="commute-expense-modal"]').forEach(btn => {
  btn.addEventListener('click', () => {
    const hid = $('#ce-session-id');
    if (hid && btn.dataset.sessionId) hid.value = btn.dataset.sessionId;
  });
});

$('#ce-link-existing-btn')?.addEventListener('click', async () => {
  const txId = $('#ce-existing-tx')?.value;
  const sid = $('#ce-session-id')?.value;
  const st = $('#ce-status');
  if (!txId) { if (st) st.textContent = 'Select an existing transportation expense first.'; return; }
  if (st) st.textContent = 'Linking existing fare…';
  try {
    await postCommute('/api/v2/commute/link-expense', { sessionId: sid, transactionId: txId });
    $('#commute-expense-modal')?.close();
    location.reload();
  } catch (err) {
    if (st) st.textContent = err.message;
  }
});

let submittingExpense = false;
$('#commute-expense-form')?.addEventListener('submit', async e => {
  e.preventDefault();
  if (submittingExpense) return;
  const st = $('#ce-status');
  const submitBtn = $('#ce-submit-btn');
  submittingExpense = true;
  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.textContent = 'Saving…';
  }
  st.textContent = 'Posting expense…';
  try {
    const fd = Object.fromEntries(new FormData(e.target));
    await postCommute('/api/v2/transactions', {
      idempotencyKey: crypto.randomUUID().replaceAll('-', ''),
      type: 'expense',
      categoryId: 'expense-transportation',
      accountId: fd.accountId,
      amount: fd.amount,
      date: fd.date,
      description: fd.description,
      commuteSessionId: fd.commuteSessionId || '',
    });
    $('#commute-expense-modal')?.close();
    location.reload();
  } catch (err) {
    st.textContent = err.message;
    submittingExpense = false;
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Confirm & Post Expense';
    }
  }
});

document.querySelector('.js-mark-all-read')?.addEventListener('click', async () => {
  await postCommute('/api/v2/commute/notifications/read', {});
  location.reload();
});

document.querySelectorAll('.logout').forEach(btn => {
  btn.addEventListener('click', stopWatcher);
});
