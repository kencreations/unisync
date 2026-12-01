const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const csrf = $('meta[name="csrf-token"]')?.content || '';

const rawEl = $('#finance-data');
const finData = rawEl ? JSON.parse(rawEl.textContent) : { accounts: [], transactions: [], categories: [], finance: { balances: {} } };

const peso = cents => `₱${(Number(cents || 0) / 100).toLocaleString('en-PH', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const genKey = () => crypto.randomUUID().replaceAll('-', '');

async function postApi(action, payload) {
  const res = await fetch(`/api/v2/${action}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || 'Request failed.');
  return data;
}

// ================= 1. INTERNAL FINANCE TABS =================
function switchFinTab(tabName) {
  $$('.fin-tab').forEach(btn => {
    const active = btn.dataset.finTab === tabName;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-selected', String(active));
  });
  $$('.fin-tab-panel').forEach(panel => {
    panel.classList.toggle('active', panel.id === `fin-panel-${tabName}`);
  });
}

$$('.fin-tab').forEach(btn => btn.addEventListener('click', () => switchFinTab(btn.dataset.finTab)));
$$('.js-switch-fin-tab').forEach(btn => btn.addEventListener('click', () => switchFinTab(btn.dataset.target)));

// ================= 2. BALANCE VISIBILITY TOGGLE =================
let hideBalances = localStorage.getItem('unisync-hide-balances') === 'true';
function applyBalanceVisibility() {
  $$('.js-sensitive-amount').forEach(el => {
    el.textContent = hideBalances ? '••••••' : el.dataset.raw;
  });
}
applyBalanceVisibility();
$('#toggle-balance-vis')?.addEventListener('click', () => {
  hideBalances = !hideBalances;
  localStorage.setItem('unisync-hide-balances', String(hideBalances));
  applyBalanceVisibility();
});

// ================= 3. DYNAMIC TRANSACTION MODAL =================
const txForm = $('#dynamic-tx-form');
const txTypeSel = $('#tx-type-select');
const txAcctSel = $('#tx-account-select');
const txDestSel = $('#tx-dest-select');
const txCatSel = $('#tx-category-select');
const txObligSel = $('#tx-obligation-select');
const txAmountInput = $('#tx-amount-input');

function updateTxFormFields(preserveValues = false) {
  if (!txTypeSel) return;
  const t = txTypeSel.value;
  const isTransfer = t === 'transfer';
  const isBorrowOrLend = t === 'loan_received' || t === 'loan_given';
  const isRepay = t === 'repayment_made' || t === 'repayment_received';
  const isCatType = t === 'expense' || t === 'income' || t === 'refund';

  // Labels
  const srcLabel = $('#tx-source-label span');
  if (srcLabel) {
    srcLabel.textContent =
      (t === 'income' || t === 'loan_received' || t === 'repayment_received') ? 'Receiving wallet'
        : isTransfer ? 'Source wallet'
          : (t === 'repayment_made') ? 'Payment wallet'
            : 'Wallet';
  }

  // Toggle visibility
  $('#tx-field-dest').style.display = isTransfer ? '' : 'none';
  txDestSel.required = isTransfer;

  $('#tx-field-category').style.display = isCatType ? '' : 'none';
  txCatSel.required = isCatType;

  $('#tx-field-loan').style.display = isBorrowOrLend ? '' : 'none';
  $('#tx-party-input').required = isBorrowOrLend;
  $('#tx-party-label span').textContent = t === 'loan_received' ? 'Lender' : 'Borrower';

  $('#tx-field-obligation').style.display = isRepay ? '' : 'none';
  txObligSel.required = isRepay;

  $('#tx-field-merchant-opt').style.display = isBorrowOrLend ? 'none' : '';

  if (!preserveValues) {
    // Clear irrelevant hidden values when switching types
    if (!isTransfer) txDestSel.value = '';
    if (!isCatType) txCatSel.value = '';
    if (!isBorrowOrLend) {
      $('#tx-party-input').value = '';
      $('#tx-due-input').value = '';
    }
    if (!isRepay) txObligSel.value = '';
    $('#tx-budget-override').checked = false;
    $('#tx-budget-override-wrap').style.display = 'none';
  }

  // Filter category options to match expense vs income
  if (isCatType) {
    const wantedCatType = t === 'expense' ? 'expense' : 'income';
    for (const opt of txCatSel.options) {
      if (!opt.value) continue;
      const match = opt.dataset.type === wantedCatType;
      opt.hidden = !match;
      opt.disabled = !match;
    }
    const currentOpt = txCatSel.selectedOptions[0];
    if (currentOpt && currentOpt.value && currentOpt.dataset.type !== wantedCatType) {
      txCatSel.value = '';
    }
  }

  // Filter obligations to match repayment direction
  if (isRepay) {
    const wantedDir = t === 'repayment_received' ? 'receivable' : 'payable';
    for (const opt of txObligSel.options) {
      if (!opt.value) continue;
      const match = opt.dataset.direction === wantedDir;
      opt.hidden = !match;
      opt.disabled = !match;
    }
  }

  updateTxBalancePreview();
}

function updateTxBalancePreview() {
  const preview = $('#tx-balance-preview');
  const submitBtn = $('#tx-submit-btn');
  if (!preview || !txAcctSel) return;

  const acctId = txAcctSel.value;
  const t = txTypeSel.value;
  const rawAmt = Number(txAmountInput.value || 0);
  const cents = Math.round(rawAmt * 100);

  if (!acctId || Number.isNaN(rawAmt) || rawAmt <= 0) {
    preview.style.display = 'none';
    submitBtn.disabled = false;
    return;
  }

  const currentCents = Number(finData.finance.balances[acctId] || 0);
  const isOutgoing = ['expense', 'transfer', 'loan_given', 'repayment_made'].includes(t);
  const afterCents = isOutgoing ? currentCents - cents : currentCents + cents;

  preview.style.display = 'block';
  if (isOutgoing && afterCents < 0) {
    preview.style.background = '#fef2f2';
    preview.style.borderColor = '#fecaca';
    preview.style.color = '#991b1b';
    preview.textContent = `Insufficient funds: wallet balance is ${peso(currentCents)} (would become ${peso(afterCents)}).`;
    submitBtn.disabled = true;
    return;
  }

  if (t === 'transfer' && txDestSel.value === acctId) {
    preview.style.background = '#fef2f2';
    preview.style.borderColor = '#fecaca';
    preview.style.color = '#991b1b';
    preview.textContent = 'Source and destination wallets must be different.';
    submitBtn.disabled = true;
    return;
  }

  preview.style.background = '#f0fdfa';
  preview.style.borderColor = '#ccfbf1';
  preview.style.color = '#115e59';
  preview.textContent = `Wallet balance after transaction: ${peso(afterCents)}`;
  submitBtn.disabled = false;
}

txTypeSel?.addEventListener('change', () => updateTxFormFields(false));
txAcctSel?.addEventListener('change', updateTxBalancePreview);
txDestSel?.addEventListener('change', updateTxBalancePreview);
txAmountInput?.addEventListener('input', updateTxBalancePreview);

// Ensure external triggers (e.g. receipt scan or repay button in dashboard.js) sync dynamic fields
const txModalEl = $('#transaction-modal');
if (txModalEl) {
  new MutationObserver(() => {
    if (txModalEl.open) updateTxFormFields(true);
  }).observe(txModalEl, { attributes: true, attributeFilter: ['open'] });
}

function openDynamicTxModal(type = 'expense', prefill = {}) {
  if (!txForm) return;
  txForm.reset();
  txForm.elements.namedItem('id').value = prefill.id || '';
  txForm.elements.namedItem('idempotencyKey').value = prefill.idempotencyKey || genKey();
  txForm.elements.namedItem('expectedUpdatedAt').value = prefill.expectedUpdatedAt || '';
  txForm.elements.namedItem('receiptId').value = prefill.receiptId || '';
  txTypeSel.value = type;
  if (prefill.accountId) txAcctSel.value = prefill.accountId;
  if (prefill.amount) txAmountInput.value = prefill.amount;
  if (prefill.date) $('#tx-date-input').value = prefill.date;
  if (prefill.categoryId) txCatSel.value = prefill.categoryId;
  if (prefill.obligationId) txObligSel.value = prefill.obligationId;
  if (prefill.merchant) {
    $('#tx-party-input').value = prefill.merchant;
    $('#tx-merchant-opt').value = prefill.merchant;
  }
  if (prefill.description) $('#tx-desc-input').value = prefill.description;
  $('#tx-form-status').textContent = '';
  $('#tx-modal-title').textContent = prefill.id ? 'Edit Transaction' : 'Record Transaction';
  updateTxFormFields(true);
  $('#transaction-modal').showModal();
}

$$('.js-quick-tx').forEach(btn => btn.addEventListener('click', () => openDynamicTxModal(btn.dataset.txType || 'expense')));

txForm?.addEventListener('submit', async e => {
  e.preventDefault();
  const status = $('#tx-form-status');
  status.textContent = 'Saving…';
  try {
    const t = txTypeSel.value;
    const payload = {
      id: txForm.elements.namedItem('id').value || undefined,
      idempotencyKey: txForm.elements.namedItem('idempotencyKey').value || genKey(),
      expectedUpdatedAt: txForm.elements.namedItem('expectedUpdatedAt').value || undefined,
      receiptId: txForm.elements.namedItem('receiptId').value || undefined,
      type: t,
      amount: txAmountInput.value,
      accountId: txAcctSel.value,
      date: $('#tx-date-input').value,
      description: $('#tx-desc-input').value.trim(),
      enforceBudgetWarning: t === 'expense',
      confirmBudgetOverride: $('#tx-budget-override').checked,
    };
    if (t === 'transfer') payload.destinationAccountId = txDestSel.value;
    if (['expense', 'income', 'refund'].includes(t)) {
      payload.categoryId = txCatSel.value;
      payload.merchant = $('#tx-merchant-opt').value.trim();
    }
    if (t === 'loan_received' || t === 'loan_given') {
      payload.merchant = $('#tx-party-input').value.trim();
      payload.dueDate = $('#tx-due-input').value;
    }
    if (t === 'repayment_made' || t === 'repayment_received') {
      payload.obligationId = txObligSel.value;
    }

    const action = payload.id ? 'transaction-revise' : 'transactions';
    await postApi(action, payload);
    location.reload();
  } catch (err) {
    if (err.message.startsWith('BUDGET_WARNING:')) {
      $('#tx-budget-override-wrap').style.display = 'flex';
      status.textContent = err.message.replace('BUDGET_WARNING:', '').trim() + ' Check the box above to override.';
    } else {
      status.textContent = err.message;
    }
  }
});

// ================= 4. WALLET DETAIL VIEW =================
let activeWalletId = null;
function openWalletDetail(walletId) {
  const acct = finData.accounts.find(a => a.id === walletId);
  if (!acct) return;
  activeWalletId = walletId;
  const bal = finData.finance.balances[walletId] || 0;
  $('#wd-title').textContent = `${acct.icon || '💳'} ${acct.name}`;
  $('#wd-subtitle').textContent = `${acct.type.toUpperCase()} · Current balance: ${peso(bal)}`;

  const txs = finData.transactions.filter(t => !t.voidedAt && (t.accountId === walletId || t.destinationAccountId === walletId));
  const totalIn = txs.filter(t => ['income', 'refund', 'loan_received', 'repayment_received'].includes(t.type) || (t.type === 'transfer' && t.destinationAccountId === walletId)).reduce((s, t) => s + t.amountCents, 0);
  const totalOut = txs.filter(t => ['expense', 'loan_given', 'repayment_made'].includes(t.type) || (t.type === 'transfer' && t.accountId === walletId)).reduce((s, t) => s + t.amountCents, 0);

  let html = `
    <div class="stats-grid" style="grid-template-columns:repeat(3,1fr);">
      <div class="stat-card"><span>Current Balance</span><strong>${peso(bal)}</strong></div>
      <div class="stat-card"><span>Total Inflow</span><strong>${peso(totalIn)}</strong></div>
      <div class="stat-card"><span>Total Outflow</span><strong>${peso(totalOut)}</strong></div>
    </div>
    <h4 style="margin:10px 0 4px;">Recent Wallet Activity</h4>
  `;
  const sorted = txs.sort((a, b) => b.date.localeCompare(a.date)).slice(0, 12);
  if (!sorted.length) {
    html += '<p class="muted">No transactions in this wallet yet.</p>';
  } else {
    html += '<div style="display:flex;flex-direction:column;gap:6px;">';
    for (const tx of sorted) {
      const isCredit = ['income', 'refund', 'loan_received', 'repayment_received'].includes(tx.type) || (tx.type === 'transfer' && tx.destinationAccountId === walletId);
      html += `
        <div class="tx-compact-row">
          <div><strong>${tx.description || tx.merchant || tx.type.replace('_', ' ')}</strong><div class="muted" style="font-size:11px;">${tx.date} · ${tx.type.replace('_', ' ')}</div></div>
          <strong class="tx-amt ${isCredit ? 'is-in' : 'is-out'}">${isCredit ? '+' : '−'}${peso(tx.amountCents)}</strong>
        </div>
      `;
    }
    html += '</div>';
  }
  $('#wd-body').innerHTML = html;
  $('#wallet-detail-modal').showModal();
}

$$('.js-open-wallet').forEach(card => card.addEventListener('click', e => {
  if (e.target.closest('.wallet-card-actions, [data-edit], [data-archive]')) return;
  openWalletDetail(card.dataset.walletId);
}));
$('#wd-btn-expense')?.addEventListener('click', () => { $('#wallet-detail-modal').close(); openDynamicTxModal('expense', { accountId: activeWalletId }); });
$('#wd-btn-income')?.addEventListener('click', () => { $('#wallet-detail-modal').close(); openDynamicTxModal('income', { accountId: activeWalletId }); });
$('#wd-btn-transfer')?.addEventListener('click', () => { $('#wallet-detail-modal').close(); openDynamicTxModal('transfer', { accountId: activeWalletId }); });
$('#wd-btn-edit')?.addEventListener('click', () => {
  const acct = finData.accounts.find(a => a.id === activeWalletId);
  $('#wallet-detail-modal').close();
  if (!acct) return;
  const dialog = $('#account-modal');
  const form = dialog?.querySelector('form');
  if (!form) return;
  form.reset();
  form.dataset.editKind = 'accounts';
  form.dataset.recordId = acct.id;
  form.dataset.operationKey = acct.id;
  form.elements.namedItem('id').value = acct.id;
  form.elements.namedItem('name').value = acct.name || '';
  form.elements.namedItem('type').value = acct.type || 'cash';
  form.elements.namedItem('openingBalance').value = ((acct.openingBalanceCents || 0) / 100).toFixed(2);
  if (form.elements.namedItem('color')) form.elements.namedItem('color').value = acct.color || '#6654a4';
  if (form.elements.namedItem('icon')) form.elements.namedItem('icon').value = acct.icon || '💳';
  const statusEl = form.querySelector('.form-status');
  if (statusEl) statusEl.textContent = '';
  dialog.dataset.dirty = 'false';
  dialog.showModal();
});

// ================= 5. TRANSACTION HISTORY RENDERING & FILTERS =================
function renderTransactions() {
  const listEl = $('#tx-history-list');
  if (!listEl) return;
  const q = ($('#tx-search')?.value || '').trim().toLowerCase();
  const typeF = $('#tx-filter-type')?.value || '';
  const walletF = $('#tx-filter-wallet')?.value || '';
  const catF = $('#tx-filter-cat')?.value || '';

  const filtered = finData.transactions
    .filter(t => !t.voidedAt)
    .filter(t => !typeF || t.type === typeF)
    .filter(t => !walletF || t.accountId === walletF || t.destinationAccountId === walletF)
    .filter(t => !catF || t.categoryId === catF)
    .filter(t => !q || (t.description || '').toLowerCase().includes(q) || (t.merchant || '').toLowerCase().includes(q))
    .sort((a, b) =>
      (b.date || '').localeCompare(a.date || '')
      || (b.occurredAt || '').localeCompare(a.occurredAt || '')
      || (b.createdAt || '').localeCompare(a.createdAt || '')
      || (b.id || '').localeCompare(a.id || '')
    );

  if (!filtered.length) {
    listEl.innerHTML = '<div class="card empty"><h4>No matching transactions</h4><p>Adjust your filters or record a new transaction.</p></div>';
    return;
  }

  const acctMap = Object.fromEntries(finData.accounts.map(a => [a.id, a.name]));
  const catMap = Object.fromEntries(finData.categories.map(c => [c.id, c.name]));

  function formatDateHeading(isoDate) {
    try {
      const nowD = new Date();
      const todayIso = new Date(nowD.getTime() - nowD.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
      const yestIso = new Date(nowD.getTime() - 86400000 - nowD.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
      const d = new Date(`${isoDate}T00:00:00`);
      const formatted = d.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' });
      if (isoDate === todayIso) return `Today, ${d.toLocaleDateString('en-US', { month: 'long', day: 'numeric' })}`;
      if (isoDate === yestIso) return `Yesterday, ${d.toLocaleDateString('en-US', { month: 'long', day: 'numeric' })}`;
      return formatted;
    } catch { return isoDate; }
  }

  function formatTxTime(tx) {
    const src = tx.occurredAt || ((tx.createdAt || '').slice(0, 10) === tx.date ? tx.createdAt : '');
    const hasTime = tx.hasExplicitTime ?? (Boolean(tx.occurredAt) || (tx.createdAt || '').slice(0, 10) === tx.date);
    if (!src || !hasTime) return '';
    try {
      const d = new Date(src);
      if (Number.isNaN(d.getTime())) return '';
      return d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true });
    } catch { return ''; }
  }

  // Group by date (preserving newest-first order)
  const grouped = {};
  for (const t of filtered) {
    (grouped[t.date] ||= []).push(t);
  }

  listEl.innerHTML = Object.entries(grouped).map(([dt, rows]) => `
    <div class="card" style="padding:14px 18px;margin-bottom:12px;">
      <div style="font-size:11.5px;font-weight:700;color:var(--muted);margin-bottom:8px;">${formatDateHeading(dt)}</div>
      ${rows.map(tx => {
        const isIn = ['income', 'refund', 'loan_received', 'repayment_received'].includes(tx.type);
        const isXfer = tx.type === 'transfer';
        const walletText = isXfer ? `${acctMap[tx.accountId] || 'Wallet'} → ${acctMap[tx.destinationAccountId] || 'Wallet'}` : (acctMap[tx.accountId] || 'Wallet');
        const title = tx.description || tx.merchant || (catMap[tx.categoryId] ? `${catMap[tx.categoryId]} ${tx.type.replace('_', ' ')}` : tx.type.replace('_', ' '));
        const timeStr = formatTxTime(tx);
        return `
          <div class="tx-compact-row" id="tx-${tx.id}">
            <div style="min-width:0;">
              <strong style="font-size:13px;">${title}</strong>
              <div class="muted" style="font-size:11px;">${walletText}${timeStr ? ` · ${timeStr}` : ''}</div>
            </div>
            <div style="display:flex;align-items:center;gap:10px;flex-shrink:0;">
              <strong class="tx-amt ${isIn ? 'is-in' : (isXfer ? 'is-xfer' : 'is-out')}">${isIn ? '+' : (isXfer ? '⇄ ' : '−')}${peso(tx.amountCents)}</strong>
              <button type="button" class="text-button js-tx-edit" data-tx-id="${tx.id}" style="font-size:11px;">Edit</button>
              <button type="button" class="text-button" data-void="${tx.id}" style="font-size:11px;color:#991b1b;">Delete</button>
            </div>
          </div>
        `;
      }).join('')}
    </div>
  `).join('');

  listEl.querySelectorAll('.js-tx-edit').forEach(btn => {
    btn.addEventListener('click', () => {
      const tx = finData.transactions.find(x => x.id === btn.dataset.txId);
      if (!tx) return;
      openDynamicTxModal(tx.type, {
        id: tx.id,
        expectedUpdatedAt: tx.updatedAt,
        accountId: tx.accountId,
        amount: (tx.amountCents / 100).toFixed(2),
        date: tx.date,
        categoryId: tx.categoryId,
        obligationId: tx.obligationId,
        merchant: tx.merchant,
        description: tx.description,
      });
    });
  });
}

['#tx-search', '#tx-filter-type', '#tx-filter-wallet', '#tx-filter-cat'].forEach(sel => {
  $(sel)?.addEventListener('input', renderTransactions);
  $(sel)?.addEventListener('change', renderTransactions);
});
renderTransactions();

// ================= 6. SAVINGS CONTRIBUTE / WITHDRAW =================
$$('.js-goal-action').forEach(btn => {
  btn.addEventListener('click', () => {
    const op = btn.dataset.goalOp;
    $('#sav-goal-id').value = btn.dataset.goalId;
    $('#sav-goal-op').value = op;
    $('#sav-move-title').textContent = op === 'withdraw' ? 'Withdraw from Savings Goal' : 'Contribute to Savings Goal';
    $('#sav-move-status').textContent = '';
    $('#savings-move-modal').showModal();
  });
});

$('#savings-move-form')?.addEventListener('submit', async e => {
  e.preventDefault();
  const op = $('#sav-goal-op').value;
  try {
    const payload = Object.fromEntries(new FormData(e.target));
    await postApi(op === 'withdraw' ? 'savings-withdraw' : 'savings-contribute', payload);
    location.reload();
  } catch (err) {
    $('#sav-move-status').textContent = err.message;
  }
});
