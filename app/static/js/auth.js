import {post} from './http.js';

const form = document.querySelector('#auth-form');
const status = document.querySelector('#auth-status');
const googleBtn = document.querySelector('#google-login');
const formBtn = form?.querySelector('button');

let modules;
let formBusy = false;
let googleBusy = false;
let pendingGoogleToken = null;
let authAttempt = 0;
const recovery = document.querySelector('#account-recovery');
const linkForm = document.querySelector('#link-form');
function clearRecovery() {
  pendingGoogleToken = null;
  if (recovery) recovery.hidden = true;
  linkForm?.reset();
  if (status) status.textContent = '';
}
function showRecovery(error) {
  if (!recovery) return;
  recovery.hidden = false;
  document.querySelector('#link-message').textContent = error.message;
  linkForm.hidden = !error.linkRequired;
  if (status) status.textContent = '';
}
document.querySelector('#cancel-link')?.addEventListener('click', clearRecovery);
form?.addEventListener('input', () => { if (!formBusy && !googleBusy && status) status.textContent = ''; });
linkForm?.addEventListener('submit', async event => {
  event.preventDefault();
  if (formBusy || googleBusy || !pendingGoogleToken) return;
  setFormLoading('Verifying ownership and connecting Google…');
  const button = linkForm.querySelector('button'); button.disabled = true;
  try {
    const result = await post('/auth/session', {idToken: pendingGoogleToken, linkPassword: new FormData(linkForm).get('linkPassword')});
    pendingGoogleToken = null; linkForm.reset();
    location.assign(result.redirect);
  } catch (error) { showRecovery(error); }
  finally { button.disabled = false; setFormIdle(); }
});

function setFormLoading(message) {
  formBusy = true;
  if (status) status.textContent = message;
  if (formBtn) formBtn.disabled = true;
}

function setFormIdle() {
  formBusy = false;
  if (formBtn) formBtn.disabled = false;
}

function setGoogleLoading(message) {
  googleBusy = true;
  if (status) status.textContent = message;
  if (googleBtn) googleBtn.disabled = true;
}

function setGoogleIdle() {
  googleBusy = false;
  if (googleBtn) googleBtn.disabled = false;
}

function timeout(promise, ms = 20000) {
  return Promise.race([
    promise,
    new Promise((_, reject) =>
      setTimeout(() => reject(new Error('Authentication timed out. Check your connection and try again.')), ms)
    )
  ]);
}

async function sdk() {
  modules ??= Promise.all([
    import('./firebase.js'),
    import('https://www.gstatic.com/firebasejs/11.10.0/firebase-auth.js')
  ]);
  return timeout(modules, 15000);
}

async function completeGoogle(user, client, attempt = authAttempt) {
  const idToken = await user.getIdToken();
  if (attempt !== authAttempt) return;
  if (status) status.textContent = 'Verifying your account and opening your workspace…';
  sessionStorage.removeItem('unisync-google-pending');
  try {
    const result = await post('/auth/session', {idToken});
    if (attempt === authAttempt) location.assign(result.redirect);
  } catch (error) {
    if (attempt !== authAttempt) return;
    if (error.code === 'LINK_REQUIRED' || error.code === 'RECOVERY_REQUIRED' || error.code === 'IDENTITY_CONFLICT') {
      pendingGoogleToken = idToken;
      showRecovery(error);
    } else throw error;
  }
}

form?.addEventListener('submit', async event => {
  event.preventDefault();
  if (formBusy || googleBusy) return;
  const attempt = ++authAttempt; clearRecovery();
  setFormLoading('Connecting securely…');
  try {
    const data = new FormData(form);
    const email = data.get('email');
    const password = data.get('password');

    if (form.dataset.mode === 'signup') {
      const result = await post('/auth/register', Object.fromEntries(data));
      location.assign(result.redirect);
      return;
    }

    if (form.dataset.mode === 'forgot-password') {
      const result = await post('/auth/reset-request', {email});
      if (result.firebaseRequired) {
        const [client, firebase] = await sdk();
        await timeout(client.prepare());
        await timeout(firebase.sendPasswordResetEmail(client.auth, email));
      }
      if (status) status.textContent = 'If an account exists, a password reset email will arrive shortly.';
      return;
    }

    // Default: login
    const local = await post('/auth/password', {email, password});
    if (!local.firebaseRequired) {
      location.assign(local.redirect);
      return;
    }

    // Legacy Firebase account fallback
    const [client, firebase] = await sdk();
    await timeout(client.prepare());
    const result = await timeout(firebase.signInWithEmailAndPassword(client.auth, email, password));
    await completeGoogle(result.user, client, attempt);
  } catch (error) {
    if (status) {
      status.textContent = error.message || 'Sign-in failed. Check your details and try again.';
    }
  } finally {
    setFormIdle();
  }
});

googleBtn?.addEventListener('click', async () => {
  if (googleBusy || formBusy) return;
  authAttempt++; clearRecovery();
  setGoogleLoading('Opening Google sign-in…');
  try {
    const [client, firebase] = await sdk();
    await timeout(client.prepare());
    const provider = new firebase.GoogleAuthProvider();
    try {
      const result = await firebase.signInWithPopup(client.auth, provider);
      if (result && result.user) {
        await completeGoogle(result.user, client);
        return;
      }
    } catch (popupError) {
      if (
        popupError?.code === 'auth/popup-blocked' ||
        popupError?.code === 'auth/operation-not-supported-in-this-environment'
      ) {
        sessionStorage.setItem('unisync-google-pending', String(Date.now()));
        await timeout(firebase.signInWithRedirect(client.auth, provider), 20000);
        return;
      }
      throw popupError;
    }
  } catch (error) {
    sessionStorage.removeItem('unisync-google-pending');
    if (status) {
      status.textContent =
        error?.code === 'auth/popup-closed-by-user'
          ? 'Google sign-in was cancelled.'
          : error.message;
    }
  } finally {
    setGoogleIdle();
  }
});

async function resumeGoogle() {
  const pending = sessionStorage.getItem('unisync-google-pending');
  if (!pending) return;

  // Stale check: if older than 2 minutes, ignore and discard
  const elapsed = Date.now() - Number(pending);
  if (isNaN(elapsed) || elapsed > 120000 || elapsed < 0) {
    sessionStorage.removeItem('unisync-google-pending');
    return;
  }

  const attempt = authAttempt;
  // Resolve only this redirect attempt; a later password submission supersedes it.
  setGoogleLoading('Completing Google sign-in…');
  try {
    const [client, firebase] = await sdk();
    await timeout(client.prepare(), 10000);
    const result = await timeout(firebase.getRedirectResult(client.auth), 15000);
    if (!result || !result.user) {
      // No redirect result returned, quietly clear pending
      sessionStorage.removeItem('unisync-google-pending');
      if (status) status.textContent = '';
      return;
    }
    await completeGoogle(result.user, client, attempt);
  } catch (error) {
    sessionStorage.removeItem('unisync-google-pending');
    // If not user-initiated or failed iframe, log quietly and don't alarm user
    console.warn('Google redirect resolution ended:', error.message);
    if (status && status.textContent === 'Completing Google sign-in…') {
      status.textContent = '';
    }
  } finally {
    sessionStorage.removeItem('unisync-google-pending');
    setGoogleIdle();
  }
}

// Check redirect result safely
resumeGoogle();

// Non-blocking prefetch of SDK in the background; fails silently without locking UI
sdk().catch(() => {});
