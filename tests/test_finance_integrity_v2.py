"""Comprehensive regression tests for strict wallet balance, funded budgets, savings, loans, and UI routes."""
from datetime import date
import pytest
from app import create_app
from app.services.finance_service import (
    available_unallocated_cents,
    balances,
    contribute_savings_goal,
    overview,
    post_transaction,
    receive_allowance,
    revise_transaction,
    save_account,
    save_budget,
    save_savings_goal,
    withdraw_savings_goal,
)
from app.services.schema_service import normalize


def make_fin_state():
    s = normalize({})
    save_account(s, {'id': 'cash', 'name': 'Cash', 'type': 'cash', 'openingBalance': '1000'})
    save_account(s, {'id': 'gcash', 'name': 'GCash', 'type': 'ewallet', 'openingBalance': '500'})
    return s


def test_no_negative_wallet_policy():
    s = make_fin_state()
    with pytest.raises(ValueError, match='valid amount|within range'):
        save_account(s, {'id': 'bad', 'name': 'Bad', 'type': 'cash', 'openingBalance': '-10'})

    # Expense exceeding wallet balance rejected
    with pytest.raises(ValueError, match='Insufficient funds'):
        post_transaction(s, {
            'idempotencyKey': 'tx1', 'type': 'expense', 'accountId': 'gcash',
            'categoryId': 'expense-food', 'amount': '500.01', 'date': '2026-12-01',
        })

    # Transfer exceeding source balance rejected
    with pytest.raises(ValueError, match='Insufficient funds'):
        post_transaction(s, {
            'idempotencyKey': 'tx2', 'type': 'transfer', 'accountId': 'gcash',
            'destinationAccountId': 'cash', 'amount': '600', 'date': '2026-12-01',
        })

    # Transfer to same wallet rejected
    with pytest.raises(ValueError, match='different accounts'):
        post_transaction(s, {
            'idempotencyKey': 'tx3', 'type': 'transfer', 'accountId': 'cash',
            'destinationAccountId': 'cash', 'amount': '100', 'date': '2026-12-01',
        })

    # Valid transfer leaves total liquid balance unchanged and is not income/expense
    post_transaction(s, {
        'idempotencyKey': 'tx4', 'type': 'transfer', 'accountId': 'cash',
        'destinationAccountId': 'gcash', 'amount': '200', 'date': '2026-12-01',
    })
    bals = balances(s)
    assert bals['cash'] == 80000 and bals['gcash'] == 70000
    ov = overview(s, date(2026, 12, 1))
    assert ov['totalCents'] == 150000
    assert ov['incomeCents'] == 0 and ov['expenseCents'] == 0


def test_funded_budget_allocation_editing_archiving_and_overspending():
    s = normalize({})
    save_account(s, {'id': 'cash', 'name': 'Cash', 'type': 'cash', 'openingBalance': '1000'})

    # Food budget PHP 800 succeeds; unallocated becomes PHP 200
    save_budget(s, {
        'id': 'b-food', 'name': 'Food', 'categoryId': 'expense-food',
        'accountId': 'cash', 'limit': '800', 'startDate': '2026-12-01', 'endDate': '2026-12-31',
    })
    assert available_unallocated_cents(s, ['cash'], today=date(2026, 12, 1)) == 20000

    # PHP 300 Transportation budget exceeds PHP 200 available
    with pytest.raises(ValueError, match='200.00 is currently available'):
        save_budget(s, {
            'id': 'b-trans', 'name': 'Transport', 'categoryId': 'expense-transportation',
            'accountId': 'cash', 'limit': '300', 'startDate': '2026-12-01', 'endDate': '2026-12-31',
        })

    # Budget editing excludes its own existing allocation (800 -> 900 allowed since total is 1000)
    save_budget(s, {
        'id': 'b-food', 'name': 'Food', 'categoryId': 'expense-food',
        'accountId': 'cash', 'limit': '900', 'startDate': '2026-12-01', 'endDate': '2026-12-31',
    })
    assert available_unallocated_cents(s, ['cash'], today=date(2026, 12, 1)) == 10000

    # Spending PHP 100 on Food reduces wallet to 900, remaining budget to 800, unallocated stays 100
    post_transaction(s, {
        'idempotencyKey': 'exp1', 'type': 'expense', 'accountId': 'cash',
        'categoryId': 'expense-food', 'amount': '100', 'date': '2026-12-01',
    })
    ov = overview(s, date(2026, 12, 1))
    assert ov['balances']['cash'] == 90000
    assert ov['budgets'][0]['remainingCents'] == 80000
    assert ov['unallocatedCents'] == 10000

    # Overspending budget triggers BUDGET_WARNING unless confirmBudgetOverride=True
    with pytest.raises(ValueError, match='BUDGET_WARNING'):
        post_transaction(s, {
            'idempotencyKey': 'exp2', 'type': 'expense', 'accountId': 'cash',
            'categoryId': 'expense-food', 'amount': '850', 'date': '2026-12-01',
            'enforceBudgetWarning': True,
        })
    post_transaction(s, {
        'idempotencyKey': 'exp2', 'type': 'expense', 'accountId': 'cash',
        'categoryId': 'expense-food', 'amount': '850', 'date': '2026-12-01',
        'enforceBudgetWarning': True, 'confirmBudgetOverride': True,
    })
    ov2 = overview(s, date(2026, 12, 1))
    assert ov2['budgets'][0]['status'] == 'Overspent'
    assert ov2['budgets'][0]['remainingCents'] == -5000

    # Archiving budget releases reservation
    s['budgets']['b-food']['archivedAt'] = '2026-12-01T00:00:00Z'
    assert available_unallocated_cents(s, ['cash'], today=date(2026, 12, 1)) == 5000


def test_savings_loans_allowance_and_transaction_reversal():
    s = make_fin_state()
    # Reserved savings goal inside Cash (PHP 1000)
    save_savings_goal(s, {'id': 'g1', 'name': 'Laptop', 'mode': 'reserved', 'accountId': 'cash', 'target': '2000'})
    contribute_savings_goal(s, {'goalId': 'g1', 'accountId': 'cash', 'amount': '400'})
    assert available_unallocated_cents(s, ['cash']) == 60000
    with pytest.raises(ValueError, match='cannot exceed|Cannot withdraw|more than reserved'):
        withdraw_savings_goal(s, {'goalId': 'g1', 'amount': '500'})
    withdraw_savings_goal(s, {'goalId': 'g1', 'amount': '100'})
    assert available_unallocated_cents(s, ['cash']) == 70000

    # Borrowed money does not count as ordinary income
    post_transaction(s, {
        'idempotencyKey': 'bor1', 'type': 'loan_received', 'accountId': 'cash',
        'merchant': 'Friend', 'amount': '300', 'date': '2026-12-01',
    })
    ov = overview(s, date(2026, 12, 1))
    assert ov['incomeCents'] == 0
    assert ov['payableCents'] == 30000

    # Loan repayment exceeding wallet balance rejected
    with pytest.raises(ValueError, match='Insufficient funds|exceeds'):
        post_transaction(s, {
            'idempotencyKey': 'rep1', 'type': 'repayment_made', 'accountId': 'gcash',
            'obligationId': 'bor1', 'amount': '600', 'date': '2026-12-01',
        })

    # Allowance duplicate prevention
    prof = {'allowance_cents': 100000, 'allowance_frequency': 'Weekly'}
    receive_allowance(s, {'accountId': 'cash', 'date': '2026-12-01'}, prof)
    with pytest.raises(ValueError, match='already received'):
        receive_allowance(s, {'accountId': 'cash', 'date': '2026-12-02'}, prof)

    # Deleting income that would drive wallet negative is rejected
    post_transaction(s, {
        'idempotencyKey': 'inc-temp', 'type': 'income', 'accountId': 'gcash',
        'categoryId': 'income-salary', 'amount': '200', 'date': '2026-12-01',
    })
    post_transaction(s, {
        'idempotencyKey': 'exp-big', 'type': 'expense', 'accountId': 'gcash',
        'categoryId': 'expense-food', 'amount': '650', 'date': '2026-12-01',
    })
    with pytest.raises(ValueError, match='negative'):
        revise_transaction(s, {'id': 'inc-temp', 'delete': True})


def test_sqlite_rollback_account_isolation_and_ui_routes(tmp_path):
    cfg = {'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': str(tmp_path / 'fin.sqlite'), 'PRODUCTION': False}
    app = create_app(cfg)
    store = app.extensions['store']
    store.save_profile('alice', {'onboarding_complete': True, 'email': 'alice@example.com'})
    store.save_profile('bob', {'onboarding_complete': True, 'email': 'bob@example.com'})

    client = app.test_client()
    with client.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a')

    assert client.post('/api/v2/accounts', json={'id': 'w1', 'name': 'GCash', 'type': 'ewallet', 'openingBalance': '500'}, headers={'X-CSRF-Token': 'csrf-a'}).status_code == 200
    # Insufficient funds rejected by backend even when bypassing frontend
    r_bad = client.post('/api/v2/transactions', json={
        'idempotencyKey': 'overdraw', 'type': 'expense', 'accountId': 'w1',
        'categoryId': 'expense-food', 'amount': '600', 'date': '2026-12-01',
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r_bad.status_code == 400

    # Account isolation: Bob cannot spend from Alice's wallet
    with client.session_transaction() as sess:
        sess.update(uid='bob', csrf='csrf-b')
    r_bob = client.post('/api/v2/transactions', json={
        'idempotencyKey': 'steal', 'type': 'expense', 'accountId': 'w1',
        'categoryId': 'expense-food', 'amount': '50', 'date': '2026-12-01',
    }, headers={'X-CSRF-Token': 'csrf-b'})
    assert r_bob.status_code == 400

    with client.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a')
    for path, marker in [
        ('/app/finances', 'TOTAL LIQUID WALLET BALANCE'),
        ('/app/tasks', 'Pending tasks'),
        ('/app/grades', 'Enrolled subjects'),
    ]:
        res = client.get(path)
        assert res.status_code == 200
        html = res.data.decode('utf-8')
        assert marker in html
        assert 'mobile-bottom-nav' in html
