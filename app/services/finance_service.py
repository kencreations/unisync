"""Manual ledger. All money is integer centavos; no bank credentials or connections."""
from copy import deepcopy
from decimal import Decimal, InvalidOperation
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import json
import re
from app.services.v2_store import identifier, stamp, get_active, digest, now
from app.services.subject_service import string, iso
from app.services.calendar_service import format_time_ampm

MANILA_TZ = ZoneInfo('Asia/Manila')

TYPES = [
    'income', 'expense', 'transfer', 'loan_given', 'loan_received',
    'repayment_received', 'repayment_made', 'refund', 'adjustment',
]

ACCOUNT_DEFAULTS = {
    'cash': {'color': '#318573', 'icon': '💵'},
    'ewallet': {'color': '#6654a4', 'icon': '📱'},
    'bank': {'color': '#2b598a', 'icon': '🏦'},
    'savings': {'color': '#b77838', 'icon': '🐷'},
    'other': {'color': '#6d6480', 'icon': '💳'},
}

OUTGOING_TYPES = {'expense', 'transfer', 'loan_given', 'repayment_made'}


def money(value, signed=False) -> int:
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValueError('Enter a valid amount.')
    if not amount.is_finite() or abs(amount) > Decimal('100000000') or (not signed and amount < 0) or amount * 100 != (amount * 100).to_integral_value():
        raise ValueError('Amounts must have at most two decimals and be within range.')
    return int(amount * 100)


def _color(value, fallback='#6654a4'):
    if not value:
        return fallback
    if not isinstance(value, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', value.strip()):
        raise ValueError('Choose a valid hex color.')
    return value.strip()


def save_account(state, data):
    key = identifier(data.get('id'))
    old = state['accounts'].get(key)
    kind = data.get('type', 'cash')
    if kind not in ACCOUNT_DEFAULTS:
        raise ValueError('Choose an account type.')
    if data.get('currency', 'PHP') != 'PHP':
        raise ValueError('V2 currently supports PHP accounts only; mixed currencies cannot be totaled.')

    # Strict no-negative-wallet policy: opening balance cannot be negative
    opening = money(data.get('openingBalance', 0), signed=False)
    defaults = ACCOUNT_DEFAULTS[kind]
    color = _color(data.get('color'), defaults['color'])
    icon = str(data.get('icon') or defaults['icon']).strip()[:16] or defaults['icon']

    candidate = dict(stamp(dict(
        name=string(data, 'name', True),
        type=kind,
        openingBalanceCents=opening,
        currency='PHP',
        color=color,
        icon=icon,
    ), old), id=key)

    if old:
        # Ensure editing opening balance does not drive the wallet negative
        test_state = dict(state, accounts=dict(state['accounts'], **{key: candidate}))
        new_bal = balances(test_state).get(key, 0)
        if new_bal < 0:
            raise ValueError(
                f'Cannot set opening balance that makes "{candidate["name"]}" negative '
                f'(would be ₱{new_bal / 100:,.2f}).'
            )

    state['accounts'][key] = candidate
    return {'id': key}


def balances(state):
    result = {k: x['openingBalanceCents'] for k, x in state['accounts'].items()}
    for item in state['transactions'].values():
        if item.get('voidedAt'):
            continue
        value = item['amountCents']
        source = item['accountId']
        kind = item['type']
        if source not in result:
            continue
        result[source] += value if kind in ['income', 'refund', 'loan_received', 'repayment_received', 'adjustment'] else -value
        if kind == 'transfer':
            dest = item.get('destinationAccountId')
            if dest in result:
                result[dest] += value
    return result


def _budget_spent_cents(state, budget_item, ledger=None):
    if ledger is None:
        ledger = [x for x in state['transactions'].values() if not x.get('voidedAt')]
    pool = set(budget_item.get('accountIds') or [])
    if not pool and budget_item.get('accountId'):
        pool = {budget_item['accountId']}
    cat_ids = set(budget_item.get('categoryIds') or [])
    if not cat_ids and budget_item.get('categoryId'):
        cat_ids = {budget_item['categoryId']}
    return sum(
        x['amountCents'] for x in ledger
        if x['type'] == 'expense'
        and budget_item['startDate'] <= x['date'] <= budget_item['endDate']
        and (not cat_ids or x.get('categoryId') in cat_ids)
        and (not pool or x.get('accountId') in pool)
    )


def _reserved_savings_by_wallet(state):
    """Total money reserved inside existing wallets (does not include separate savings wallets)."""
    reserved = {}
    for g in state.get('savingsGoals', {}).values():
        if g.get('archivedAt'):
            continue
        if g.get('mode', 'wallet') == 'reserved':
            wid = g.get('fundingAccountId') or g.get('accountId')
            if wid:
                reserved[wid] = reserved.get(wid, 0) + max(0, int(g.get('reservedCents', 0)))
    return reserved


def available_unallocated_cents(state, pool_ids=None, exclude_budget_id=None, today=None):
    """Calculate eligible liquid balance minus active unspent budgets and reserved savings."""
    today_iso = (today or date.today()).isoformat()
    acct_bals = balances(state)
    active_accounts = {
        k: v for k, v in state['accounts'].items()
        if not v.get('archivedAt')
    }
    if pool_ids is None:
        selected_ids = set(active_accounts.keys())
    else:
        selected_ids = set(pool_ids)

    eligible_balance = sum(acct_bals.get(aid, 0) for aid in selected_ids)
    ledger = [x for x in state['transactions'].values() if not x.get('voidedAt')]

    reserved_budgets = 0
    for bid, b in state.get('budgets', {}).items():
        if bid == exclude_budget_id or b.get('archivedAt') or b.get('isForecast'):
            continue
        if b.get('endDate', '') < today_iso:
            continue
        b_pool = set(b.get('accountIds') or ([b['accountId']] if b.get('accountId') else active_accounts.keys()))
        if b_pool & selected_ids:
            spent = _budget_spent_cents(state, b, ledger)
            reserved_budgets += max(0, b['limitCents'] - spent)

    reserved_savings_map = _reserved_savings_by_wallet(state)
    reserved_savings = sum(reserved_savings_map.get(aid, 0) for aid in selected_ids)
    return eligible_balance - reserved_budgets - reserved_savings


def post_transaction(state, data):
    key = identifier(data.get('idempotencyKey'))
    kind = data.get('type')
    if kind not in TYPES:
        raise ValueError('Choose a supported transaction type.')
    amount = money(data.get('amount'), kind == 'adjustment')
    if amount == 0:
        raise ValueError('Transaction amount cannot be zero.')
    source = identifier(data.get('accountId'))
    source_acct = get_active(state, 'accounts', source)

    destination = data.get('destinationAccountId', '')
    if kind == 'transfer':
        get_active(state, 'accounts', destination)
        if source == destination:
            raise ValueError('Choose two different accounts.')
    else:
        destination = ''

    category = data.get('categoryId', '')
    if kind in ['income', 'expense', 'refund']:
        chosen = get_active(state, 'transactionCategories', category)
        if chosen['type'] != ('expense' if kind == 'expense' else 'income'):
            raise ValueError('Category does not match transaction type.')
    else:
        category = ''

    linked_task = data.get('taskId', '')
    if linked_task:
        get_active(state, 'tasks', linked_task)
    linked_project = data.get('projectId', '')
    if linked_project:
        get_active(state, 'projects', linked_project)
    commute = data.get('commuteId', '')
    if commute:
        get_active(state, 'commuteRecords', commute)
    commute_session_id = data.get('commuteSessionId', '')
    if commute_session_id:
        session_doc = get_active(state, 'commuteSessions', commute_session_id)
        if session_doc.get('status') == 'cancelled':
            raise ValueError('Cannot log a transportation expense for a cancelled commute session.')
        if kind != 'expense':
            raise ValueError('Commute-linked transactions must be recorded as expenses.')
    if (commute or commute_session_id) and kind == 'expense':
        category = 'expense-transportation'
    receipt = data.get('receiptId', '')
    if receipt:
        get_active(state, 'receipts', receipt)

    obligation_id = data.get('obligationId', '')
    tx_date = iso(data.get('date'), False)
    item = dict(
        type=kind,
        amountCents=amount,
        date=tx_date,
        accountId=source,
        destinationAccountId=destination,
        categoryId=category,
        merchant=string(data, 'merchant'),
        description=string(data, 'description', limit=1000),
        taskId=linked_task,
        projectId=linked_project,
        commuteId=commute,
        commuteSessionId=commute_session_id,
        receiptId=receipt,
        obligationId=obligation_id,
    )
    fingerprint = digest(json.dumps(item, sort_keys=True))
    if key in state['transactions']:
        if state['transactions'][key].get('requestFingerprint') != fingerprint:
            raise ValueError('This operation key was already used for different transaction details.')
        return {'id': key, 'duplicate': True}

    if commute_session_id:
        linked_commute = [x for x in state['transactions'].values() if x.get('commuteSessionId') == commute_session_id and not x.get('voidedAt')]
        if linked_commute:
            raise ValueError('A transportation expense has already been logged for this commute session.')

    if receipt:
        linked = [x for x in state['transactions'].values() if x.get('receiptId') == receipt and not x.get('voidedAt')]
        if linked:
            raise ValueError('This document is already linked to a transaction. Open that record instead.')

    # Strict no-negative-wallet check (authoritative backend guard)
    current_bals = balances(state)
    source_bal = current_bals.get(source, 0)
    if kind in OUTGOING_TYPES and amount > source_bal:
        raise ValueError(
            f'Insufficient funds in {source_acct["name"]} '
            f'(available: ₱{source_bal / 100:,.2f}, required: ₱{amount / 100:,.2f}).'
        )
    if kind == 'adjustment' and amount < 0 and (source_bal + amount) < 0 and not data.get('allowLegacyReconcile'):
        raise ValueError(
            f'Adjustment cannot make {source_acct["name"]} negative '
            f'(available: ₱{source_bal / 100:,.2f}).'
        )

    # Budget overspending check for expenses (requires explicit override if exceeding funded budget)
    budget_warnings = []
    if kind == 'expense':
        ledger = [x for x in state['transactions'].values() if not x.get('voidedAt')]
        for b in state.get('budgets', {}).values():
            if b.get('archivedAt') or b.get('isForecast'):
                continue
            if not (b['startDate'] <= tx_date <= b['endDate']):
                continue
            b_cats = set(b.get('categoryIds') or ([b['categoryId']] if b.get('categoryId') else []))
            if b_cats and category not in b_cats:
                continue
            b_pool = set(b.get('accountIds') or ([b['accountId']] if b.get('accountId') else []))
            if b_pool and source not in b_pool:
                continue
            spent = _budget_spent_cents(state, b, ledger)
            if spent + amount > b['limitCents']:
                over = (spent + amount) - b['limitCents']
                budget_warnings.append(f'Exceeds "{b["name"]}" budget by ₱{over / 100:,.2f}.')
        if budget_warnings and data.get('enforceBudgetWarning') and not data.get('confirmBudgetOverride'):
            raise ValueError('BUDGET_WARNING: ' + ' '.join(budget_warnings))

    if kind in ['loan_given', 'loan_received']:
        obligation_id = key
        state['obligations'][key] = dict(stamp(dict(
            direction='receivable' if kind == 'loan_given' else 'payable',
            party=string(data, 'merchant', True),
            principalCents=amount,
            dueDate=iso(data.get('dueDate', '')),
            date=item['date'],
            accountId=source,
            interestNote=string(data, 'interestNote', limit=200),
            reminder=True,
        )), id=key)
    elif kind in ['repayment_received', 'repayment_made']:
        obligation = get_active(state, 'obligations', obligation_id)
        if obligation['direction'] != ('receivable' if kind == 'repayment_received' else 'payable'):
            raise ValueError('Repayment direction does not match this loan.')
        repaid = sum(x['amountCents'] for x in state['repayments'].values() if x['obligationId'] == obligation_id)
        if amount > obligation['principalCents'] - repaid:
            raise ValueError('Repayment exceeds the outstanding principal.')
        state['repayments'][key] = dict(stamp(dict(
            obligationId=obligation_id,
            amountCents=amount,
            date=item['date'],
            transactionId=key,
        )), id=key)
    else:
        obligation_id = ''

    item['obligationId'] = obligation_id
    now_dt = datetime.now(MANILA_TZ)
    explicit_occ = data.get('occurredAt', '')
    if explicit_occ:
        try:
            datetime.fromisoformat(explicit_occ)
            occurred_at = explicit_occ
            has_explicit_time = True
        except ValueError:
            raise ValueError('Invalid transaction timestamp.')
    elif tx_date == now_dt.date().isoformat():
        occurred_at = now_dt.isoformat()
        has_explicit_time = True
    else:
        occurred_at = ''
        has_explicit_time = False

    state['transactions'][key] = dict(
        stamp(item),
        id=key,
        requestFingerprint=fingerprint,
        occurredAt=occurred_at,
        hasExplicitTime=has_explicit_time,
    )
    if commute_session_id:
        state['commuteSessions'][commute_session_id].update(
            expenseTransactionId=key,
            expenseLoggedAt=now(),
            updatedAt=now(),
        )
    if receipt:
        state['receipts'][receipt].update(transactionId=key, status='confirmed', updatedAt=now())
    return {'id': key, 'duplicate': False, 'budgetWarnings': budget_warnings}


def save_budget(state, data):
    key = identifier(data.get('id'))
    start = iso(data.get('startDate'), False)
    end = iso(data.get('endDate'), False)
    if start > end:
        raise ValueError('Budget end must follow start.')

    category = data.get('categoryId', '')
    if category:
        get_active(state, 'transactionCategories', category)
    category_ids = data.get('categoryIds') or ([category] if category else [])
    for cid in category_ids:
        get_active(state, 'transactionCategories', cid)

    limit_cents = money(data.get('limit'))
    if limit_cents <= 0:
        raise ValueError('Budget limit must be greater than zero.')

    is_forecast = bool(data.get('isForecast', False))
    recurrence = data.get('recurrence', 'once')
    if recurrence not in ('once', 'weekly', 'monthly'):
        raise ValueError('Choose a valid budget recurrence.')

    account_id = str(data.get('accountId') or '').strip()
    account_ids = data.get('accountIds') or ([account_id] if account_id else [])
    for aid in account_ids:
        get_active(state, 'accounts', aid)

    if not is_forecast:
        pool_for_check = account_ids if account_ids else None
        avail = available_unallocated_cents(state, pool_ids=pool_for_check, exclude_budget_id=key)
        if limit_cents > avail:
            raise ValueError(
                f'Only ₱{max(0, avail) / 100:,.2f} is currently available for additional budget allocations '
                '(after existing unspent budgets and reserved savings).'
            )

    state['budgets'][key] = dict(stamp(dict(
        name=string(data, 'name', True),
        startDate=start,
        endDate=end,
        limitCents=limit_cents,
        categoryId=category_ids[0] if len(category_ids) == 1 else category,
        categoryIds=category_ids,
        accountId=account_ids[0] if len(account_ids) == 1 else '',
        accountIds=account_ids,
        recurrence=recurrence,
        isForecast=is_forecast,
    ), state['budgets'].get(key)), id=key)
    return {'id': key}


def save_savings_goal(state, data):
    key = identifier(data.get('id'))
    old = state['savingsGoals'].get(key)
    mode = data.get('mode', 'wallet')
    if mode not in ('wallet', 'reserved'):
        raise ValueError('Choose a valid savings goal mode.')

    account_id = str(data.get('accountId') or '').strip()
    if account_id:
        get_active(state, 'accounts', account_id)
    elif not old:
        raise ValueError('Select a wallet for this savings goal.')
    else:
        account_id = old.get('accountId', '')

    target_cents = money(data.get('target'))
    if target_cents <= 0:
        raise ValueError('Target amount must be greater than zero.')

    monthly = money(data.get('monthlyContribution', 0))
    reserved_cents = (old or {}).get('reservedCents', 0)

    state['savingsGoals'][key] = dict(stamp(dict(
        name=string(data, 'name', True),
        accountId=account_id,
        fundingAccountId=str(data.get('fundingAccountId') or account_id),
        mode=mode,
        targetCents=target_cents,
        monthlyContributionCents=monthly,
        reservedCents=reserved_cents,
        targetDate=iso(data.get('targetDate', '')),
    ), old), id=key)
    return {'id': key}


def contribute_savings_goal(state, data):
    goal = get_active(state, 'savingsGoals', data.get('goalId'))
    amount = money(data.get('amount'))
    if amount <= 0:
        raise ValueError('Contribution amount must be greater than zero.')
    funding_id = identifier(data.get('accountId') or goal.get('fundingAccountId') or goal.get('accountId'))
    funding_acct = get_active(state, 'accounts', funding_id)

    avail = available_unallocated_cents(state, pool_ids=[funding_id])
    bal = balances(state).get(funding_id, 0)
    if amount > bal:
        raise ValueError(f'Insufficient funds in {funding_acct["name"]} (available: ₱{bal / 100:,.2f}).')
    if amount > avail:
        raise ValueError(f'Only ₱{max(0, avail) / 100:,.2f} unallocated funds available in {funding_acct["name"]}.')

    if goal.get('mode', 'wallet') == 'reserved' or funding_id == goal.get('accountId'):
        goal['reservedCents'] = int(goal.get('reservedCents', 0)) + amount
        goal['updatedAt'] = now()
        return {'id': goal['id'], 'reservedCents': goal['reservedCents']}

    # Transfer into dedicated savings wallet
    dest_id = goal['accountId']
    get_active(state, 'accounts', dest_id)
    tx_res = post_transaction(state, {
        'idempotencyKey': data.get('idempotencyKey') or identifier(),
        'type': 'transfer',
        'accountId': funding_id,
        'destinationAccountId': dest_id,
        'amount': f'{amount // 100}.{amount % 100:02d}',
        'date': iso(data.get('date') or date.today().isoformat(), False),
        'description': f'Savings contribution: {goal["name"]}',
    })
    return {'id': goal['id'], 'transactionId': tx_res['id']}


def withdraw_savings_goal(state, data):
    goal = get_active(state, 'savingsGoals', data.get('goalId'))
    amount = money(data.get('amount'))
    if amount <= 0:
        raise ValueError('Withdrawal amount must be greater than zero.')

    if goal.get('mode', 'wallet') == 'reserved':
        current_res = int(goal.get('reservedCents', 0))
        if amount > current_res:
            raise ValueError(f'Cannot withdraw more than reserved savings (₱{current_res / 100:,.2f}).')
        goal['reservedCents'] = current_res - amount
        goal['updatedAt'] = now()
        return {'id': goal['id'], 'reservedCents': goal['reservedCents']}

    dest_id = identifier(data.get('accountId') or goal.get('fundingAccountId'))
    get_active(state, 'accounts', dest_id)
    src_id = goal['accountId']
    if src_id == dest_id:
        current_res = int(goal.get('reservedCents', 0))
        if amount > current_res:
            raise ValueError('Cannot withdraw more than saved amount.')
        goal['reservedCents'] = current_res - amount
        goal['updatedAt'] = now()
        return {'id': goal['id'], 'reservedCents': goal['reservedCents']}

    tx_res = post_transaction(state, {
        'idempotencyKey': data.get('idempotencyKey') or identifier(),
        'type': 'transfer',
        'accountId': src_id,
        'destinationAccountId': dest_id,
        'amount': f'{amount // 100}.{amount % 100:02d}',
        'date': iso(data.get('date') or date.today().isoformat(), False),
        'description': f'Savings withdrawal: {goal["name"]}',
    })
    return {'id': goal['id'], 'transactionId': tx_res['id']}


def _allowance_period(today: date, frequency: str, custom_days: int = 7):
    freq = (frequency or 'Weekly').lower()
    if freq == 'daily':
        return today, today
    if freq == 'monthly':
        start = today.replace(day=1)
        if today.month == 12:
            next_m = date(today.year + 1, 1, 1)
        else:
            next_m = date(today.year, today.month + 1, 1)
        return start, next_m - timedelta(days=1)
    if freq == 'custom':
        span = max(1, min(365, int(custom_days or 7)))
        start = today - timedelta(days=span - 1)
        return start, today
    # Default: Weekly (Monday to Sunday)
    start = today - timedelta(days=today.weekday())
    return start, start + timedelta(days=6)


def receive_allowance(state, data, profile):
    expected = int(profile.get('allowance_cents', 0))
    amount = money(data.get('amount')) if data.get('amount') not in (None, '') else expected
    if amount <= 0:
        raise ValueError('Allowance amount must be greater than zero.')
    today_d = date.fromisoformat(iso(data.get('date') or date.today().isoformat(), False))
    freq = profile.get('allowance_frequency', 'Weekly')
    p_start, p_end = _allowance_period(today_d, freq)
    idem = data.get('idempotencyKey') or f'allowance-{p_start.isoformat()}-{p_end.isoformat()}'

    # Prevent duplicate allowance posting for the same period unless explicitly overridden
    existing = [
        t for t in state['transactions'].values()
        if not t.get('voidedAt') and t.get('type') == 'income' and t.get('categoryId') == 'income-allowance'
        and p_start.isoformat() <= t['date'] <= p_end.isoformat()
    ]
    if existing and not data.get('allowDuplicate'):
        raise ValueError(f'Allowance for {p_start.isoformat()} to {p_end.isoformat()} was already received.')

    return post_transaction(state, {
        'idempotencyKey': idem,
        'type': 'income',
        'accountId': data.get('accountId'),
        'categoryId': 'income-allowance',
        'amount': f'{amount // 100}.{amount % 100:02d}',
        'date': today_d.isoformat(),
        'description': data.get('description') or f'{freq} allowance ({p_start.isoformat()} – {p_end.isoformat()})',
    })


def sort_transactions_newest_first(ledger):
    """Deterministic newest-first sort: effective date, effective timestamp, createdAt, id."""
    return sorted(
        ledger,
        key=lambda x: (
            x.get('date', ''),
            x.get('occurredAt', '') or '',
            x.get('createdAt', '') or '',
            x.get('id', ''),
        ),
        reverse=True,
    )


def format_transaction_entry(tx, state, today_d, use_24h=False):
    cats = state.get('transactionCategories', {})
    accts = state.get('accounts', {})
    kind = tx.get('type', 'expense')
    cat_name = cats.get(tx.get('categoryId', ''), {}).get('name', '')
    src_name = accts.get(tx.get('accountId', ''), {}).get('name', 'Wallet')
    dst_name = accts.get(tx.get('destinationAccountId', ''), {}).get('name', 'Wallet')
    wallet_text = f"{src_name} → {dst_name}" if kind == 'transfer' else src_name
    type_labels = {
        'expense': 'Expense', 'income': 'Income', 'transfer': 'Transfer',
        'loan_given': 'Loan given', 'loan_received': 'Loan received',
        'repayment_received': 'Repayment received', 'repayment_made': 'Loan repayment',
        'refund': 'Refund', 'adjustment': 'Adjustment',
    }
    display_title = tx.get('description') or tx.get('merchant') or (f"{cat_name} {type_labels.get(kind, '').lower()}".strip() if cat_name else type_labels.get(kind, 'Record'))

    tx_date = tx.get('date', '')
    date_label = tx_date
    try:
        d_obj = date.fromisoformat(tx_date)
        if d_obj == today_d:
            date_label = f"Today, {d_obj.strftime('%B %d')}"
        elif d_obj == today_d - timedelta(days=1):
            date_label = f"Yesterday, {d_obj.strftime('%B %d')}"
        else:
            date_label = d_obj.strftime('%B %d, %Y')
    except ValueError:
        pass

    time_label = ''
    ts_src = tx.get('occurredAt') or (tx.get('createdAt') if (tx.get('createdAt') or '')[:10] == tx_date else '')
    if ts_src and tx.get('hasExplicitTime', bool(tx.get('occurredAt')) or (tx.get('createdAt') or '')[:10] == tx_date):
        try:
            dt = datetime.fromisoformat(ts_src).astimezone(MANILA_TZ)
            time_label = format_time_ampm(dt.strftime('%H:%M'), use_24h)
        except ValueError:
            pass

    return dict(
        tx,
        displayTitle=display_title,
        categoryName=cat_name or type_labels.get(kind, ''),
        walletName=wallet_text,
        dateGroupLabel=date_label,
        timeLabel=time_label,
    )


def overview(state, today=None, profile=None):
    today = today or date.today()
    start = today.replace(day=1).isoformat()
    end = today.isoformat()
    ledger = [x for x in state['transactions'].values() if not x.get('voidedAt')]
    expenses = [x for x in ledger if x['type'] == 'expense' and start <= x['date'] <= end]
    income = sum(x['amountCents'] for x in ledger if x['type'] == 'income' and start <= x['date'] <= end)
    refunds = sum(x['amountCents'] for x in ledger if x['type'] == 'refund' and start <= x['date'] <= end)
    expense = sum(x['amountCents'] for x in expenses)
    account_balances = balances(state)
    total = sum(account_balances.values())
    average = expense // today.day

    budgets = []
    for item in state['budgets'].values():
        if item.get('archivedAt'):
            continue
        spent = _budget_spent_cents(state, item, ledger)
        limit_c = max(1, item['limitCents'])
        raw_pct = round(100 * spent / limit_c)
        if item['endDate'] < end:
            b_status = 'Expired'
        elif spent > item['limitCents']:
            b_status = 'Overspent'
        elif spent == item['limitCents']:
            b_status = 'Fully used'
        elif raw_pct >= 80:
            b_status = 'Near limit'
        else:
            b_status = 'On track'
        budgets.append(dict(
            item,
            spentCents=spent,
            remainingCents=item['limitCents'] - spent,
            rawPercent=raw_pct,
            percent=min(100, raw_pct),
            status=b_status,
            active=item['startDate'] <= end <= item['endDate'],
        ))

    obligations = []
    for item in state['obligations'].values():
        paid = sum(x['amountCents'] for x in state['repayments'].values() if x['obligationId'] == item['id'])
        obligations.append(dict(
            item,
            paidCents=paid,
            remainingCents=item['principalCents'] - paid,
            percent=min(100, round(100 * paid / max(1, item['principalCents']))),
            status='paid' if paid >= item['principalCents'] else 'partial' if paid else 'open',
        ))

    daily = []
    for offset in range(6, -1, -1):
        day = (today - timedelta(days=offset)).isoformat()
        daily.append({'date': day, 'amountCents': sum(x['amountCents'] for x in ledger if x['type'] == 'expense' and x['date'] == day)})
    maximum = max([x['amountCents'] for x in daily] + [1])
    for item in daily:
        item['percent'] = round(item['amountCents'] / maximum * 100)

    groups = {kind: sum(account_balances[k] for k, x in state['accounts'].items() if x['type'] == kind) for kind in ['cash', 'bank', 'ewallet', 'savings', 'other']}

    goals = []
    for item in state['savingsGoals'].values():
        if item.get('archivedAt'):
            continue
        if item.get('mode', 'wallet') == 'reserved':
            saved = int(item.get('reservedCents', 0))
        else:
            saved = max(0, account_balances.get(item.get('accountId'), 0))
        left = max(0, item['targetCents'] - saved)
        monthly = item.get('monthlyContributionCents', 0)
        goals.append(dict(
            item,
            savedCents=saved,
            remainingCents=left,
            percent=min(100, round(100 * saved / max(1, item['targetCents']))),
            months=(left + monthly - 1) // monthly if monthly else None,
        ))

    receivable_cents = sum(x['remainingCents'] for x in obligations if x['direction'] == 'receivable')
    payable_cents = sum(x['remainingCents'] for x in obligations if x['direction'] == 'payable')
    unallocated_cents = available_unallocated_cents(state, today=today)

    # Spending by category and wallet for Analytics
    cat_names = {c['id']: c['name'] for c in state.get('transactionCategories', {}).values()}
    by_cat = {}
    by_wallet = {}
    for x in expenses:
        cname = cat_names.get(x.get('categoryId'), 'Other')
        by_cat[cname] = by_cat.get(cname, 0) + x['amountCents']
        wname = state['accounts'].get(x.get('accountId'), {}).get('name', 'Other')
        by_wallet[wname] = by_wallet.get(wname, 0) + x['amountCents']

    spending_by_category = sorted(
        [{'name': k, 'amountCents': v, 'percent': round(100 * v / max(1, expense))} for k, v in by_cat.items()],
        key=lambda x: x['amountCents'], reverse=True
    )
    spending_by_wallet = sorted(
        [{'name': k, 'amountCents': v, 'percent': round(100 * v / max(1, expense))} for k, v in by_wallet.items()],
        key=lambda x: x['amountCents'], reverse=True
    )

    # Allowance period metrics
    prof = profile or {}
    freq = prof.get('allowance_frequency', 'Weekly')
    expected_allowance = int(prof.get('allowance_cents', 0))
    p_start, p_end = _allowance_period(today, freq)
    p_start_s, p_end_s = p_start.isoformat(), p_end.isoformat()
    received_allowance = sum(
        x['amountCents'] for x in ledger
        if x['type'] == 'income' and x.get('categoryId') == 'income-allowance' and p_start_s <= x['date'] <= p_end_s
    )
    period_spent = sum(x['amountCents'] for x in ledger if x['type'] == 'expense' and p_start_s <= x['date'] <= p_end_s)
    days_elapsed = max(1, (today - p_start).days + 1)
    days_remaining = max(1, (p_end - today).days + 1)
    remaining_allowance = max(0, (received_allowance or expected_allowance) - period_spent)
    allowance_info = {
        'frequency': freq,
        'periodStart': p_start_s,
        'periodEnd': p_end_s,
        'expectedCents': expected_allowance,
        'receivedCents': received_allowance,
        'spentCents': period_spent,
        'remainingCents': remaining_allowance,
        'daysRemaining': days_remaining,
        'avgDailySpentCents': period_spent // days_elapsed,
        'suggestedDailyCents': remaining_allowance // days_remaining,
    }

    has_legacy_negative = any(v < 0 for v in account_balances.values())
    use_24h = (profile or {}).get('time_format') == '24h' or state.get('userSettings', {}).get('commute-prefs', {}).get('timeFormat') == '24h'
    recent_transactions = [format_transaction_entry(tx, state, today, use_24h) for tx in sort_transactions_newest_first(ledger)]

    return dict(
        balances=account_balances,
        totalCents=total,
        unallocatedCents=unallocated_cents,
        netPositionCents=total + receivable_cents - payable_cents,
        incomeCents=income,
        expenseCents=expense,
        refundCents=refunds,
        recentTransactions=recent_transactions,
        averageDailyCents=average,
        runwayDays=max(0, total) // average if average > 0 else None,
        budgets=budgets,
        obligations=obligations,
        payables=[x for x in obligations if x['direction'] == 'payable'],
        receivables=[x for x in obligations if x['direction'] == 'receivable'],
        daily=daily,
        groups=groups,
        goals=goals,
        receivableCents=receivable_cents,
        payableCents=payable_cents,
        spendingByCategory=spending_by_category,
        spendingByWallet=spending_by_wallet,
        allowance=allowance_info,
        hasLegacyNegative=has_legacy_negative,
    )


def revise_transaction(state, data):
    """Correct a ledger entry atomically; keep its ID, enforce non-negative wallets, and preserve audit history."""
    key = identifier(data.get('id'))
    old = get_active(state, 'transactions', key)
    if old.get('voidedAt'):
        raise ValueError('A deleted transaction cannot be edited.')
    if data.get('expectedUpdatedAt') and data['expectedUpdatedAt'] != old.get('updatedAt'):
        raise ValueError('This transaction changed. Refresh before editing.')
    original = deepcopy(old)
    state['transactions'].pop(key)
    state['repayments'].pop(key, None)
    if data.get('delete'):
        if key in state['obligations']:
            if any(row['obligationId'] == key for row in state['repayments'].values()):
                raise ValueError('Remove repayments before deleting the original loan.')
            state['obligations'].pop(key)
        original['voidedAt'] = now()
        original['updatedAt'] = now()
        state['transactions'][key] = original
        # Verify voiding an income/loan_received does not leave a wallet negative
        new_bals = balances(state)
        if new_bals.get(original['accountId'], 0) < 0:
            raise ValueError('Cannot delete this transaction because it would make the wallet balance negative.')
        if original.get('receiptId'):
            state['receipts'][original['receiptId']].update(status='review', transactionId='')
        cs_id = original.get('commuteSessionId')
        if cs_id and cs_id in state.get('commuteSessions', {}):
            if state['commuteSessions'][cs_id].get('expenseTransactionId') == key:
                state['commuteSessions'][cs_id].update(expenseTransactionId='', expenseLoggedAt='', updatedAt=now())
        return {'id': key, 'voided': True}

    amount = original['amountCents']
    payload = dict(original, amount=str(Decimal(amount) / 100), idempotencyKey=key)
    payload.update({k: v for k, v in data.items() if k not in ('id', 'expectedUpdatedAt', 'delete')})
    # An edit form's retry token must never replace the existing ledger ID.
    payload['idempotencyKey'] = key
    if key in state['obligations'] and 'dueDate' not in data:
        payload['dueDate'] = state['obligations'][key].get('dueDate', '')
    # Changing a loan/repayment kind would invalidate linked obligation history.
    if payload['type'] != original['type'] and original['type'] in ('loan_given', 'loan_received', 'repayment_made', 'repayment_received'):
        raise ValueError('Keep the original loan/repayment type, or delete its dependent entries first.')
    if key in state['obligations']:
        paid = sum(row['amountCents'] for row in state['repayments'].values() if row['obligationId'] == key)
        if money(payload['amount']) < paid:
            raise ValueError('Loan principal cannot be lower than recorded repayments.')
    result = post_transaction(state, payload)
    updated = state['transactions'][key]
    updated['createdAt'] = original.get('createdAt', updated['createdAt'])
    if 'occurredAt' not in data:
        if payload['date'] == original.get('date'):
            updated['occurredAt'] = original.get('occurredAt', '')
            updated['hasExplicitTime'] = original.get('hasExplicitTime', bool(original.get('occurredAt')))
        else:
            updated['occurredAt'] = ''
            updated['hasExplicitTime'] = False
    updated['history'] = (original.get('history', []) + [{k: v for k, v in original.items() if k != 'history'}])[-30:]
    return result
