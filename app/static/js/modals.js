let dialogOrigin;
export function closeDialog(dialog) {
  if (!dialog) return;
  if (dialog.dataset.dirty === 'true' && !confirm('Discard unsaved changes?')) return;
  dialog.close();
  dialog.dataset.dirty = 'false';
  dialogOrigin?.focus();
}

document.addEventListener('click', e => {
  const opener = e.target.closest('[data-open]');
  if (opener) {
    const dialog = document.getElementById(opener.dataset.open);
    if (dialog) {
      dialogOrigin = opener;
      dialog.dataset.dirty = 'false';
      dialog.showModal();
      const firstInput = dialog.querySelector('input:not([type="hidden"]), select, textarea, button:not([data-close])');
      if (firstInput) firstInput.focus();
    }
  }

  const closer = e.target.closest('[data-close]');
  if (closer) {
    e.preventDefault();
    closeDialog(closer.closest('dialog'));
  }
});

// Track dirty state on user input
document.addEventListener('input', e => {
  const dialog = e.target.closest('dialog');
  if (dialog) dialog.dataset.dirty = 'true';
});

// Escape key handling
document.addEventListener('cancel', e => {
  const dialog = e.target.tagName === 'DIALOG' ? e.target : e.target.closest('dialog');
  if (dialog) {
    e.preventDefault();
    closeDialog(dialog);
  }
}, true);

// Backdrop click closes dialog
document.addEventListener('click', e => {
  if (e.target && e.target.tagName === 'DIALOG') {
    const dialog = e.target;
    const box = dialog.getBoundingClientRect();
    if (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom) {
      closeDialog(dialog);
    }
  }
});
