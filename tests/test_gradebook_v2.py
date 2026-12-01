"""Comprehensive regression tests for the subject-based Grades module."""
import pytest
from app import create_app
from app.services.grading_service import (
    build_gradebook_overview,
    calculate_subject_gradebook,
    calculate_subject_target,
    duplicate_template,
    ensure_starter_templates,
    migrate_legacy_assessment,
    save_assessment,
    save_policy,
    save_template,
    set_default_template,
)
from app.services.schema_service import normalize


def make_state():
    s = normalize({})
    s['subjects']['sub1'] = {'id': 'sub1', 'subjectCode': 'ENGG 104', 'subjectName': 'Engineering Economics', 'units': '3', 'semester': '1st Sem'}
    s['subjects']['sub2'] = {'id': 'sub2', 'subjectCode': 'CPE 201', 'subjectName': 'Computer Architecture', 'units': '3', 'semester': '1st Sem'}
    return s


def test_templates_crud_directions_and_invalid_boundaries():
    s = make_state()
    starters = ensure_starter_templates(s)
    assert len(starters) >= 6

    # Lower is better (1.00 highest)
    res1 = save_template(s, {
        'name': 'Custom 1.00 Scale',
        'scaleType': 'numerical_lower_better',
        'direction': 'lower_better',
        'highestGrade': '1.00',
        'lowestGrade': '5.00',
        'passingThreshold': 75,
        'decimalPrecision': 2,
        'roundingRule': 'half_up',
        'bandsText': '96 = 1.00\n75 = 3.00\n0 = 5.00',
    })
    assert s['gradingTemplates'][res1['id']]['direction'] == 'lower_better'

    # Higher is better (4.00 highest)
    res2 = save_template(s, {
        'name': 'Custom 4.00 Scale',
        'scaleType': 'numerical_higher_better',
        'direction': 'higher_better',
        'highestGrade': '4.00',
        'lowestGrade': '0.00',
        'passingThreshold': 60,
        'bandsText': '90 = 4.00\n60 = 1.00\n0 = 0.00',
    })
    assert s['gradingTemplates'][res2['id']]['direction'] == 'higher_better'

    # Percentage & Letter
    res3 = save_template(s, {
        'name': 'Pct Scale', 'scaleType': 'percentage', 'direction': 'higher_better',
        'highestGrade': '100%', 'lowestGrade': '0%', 'passingThreshold': 75,
    })
    assert s['gradingTemplates'][res3['id']]['bands'] == []

    # Duplicate & set default
    dup = duplicate_template(s, res1['id'])
    assert '(Copy)' in s['gradingTemplates'][dup['id']]['name']
    set_default_template(s, dup['id'])
    assert s['gradingTemplates'][dup['id']]['isDefault'] is True

    # Invalid boundaries rejected
    with pytest.raises(ValueError):
        save_template(s, {'name': 'Bad', 'scaleType': 'letter', 'highestGrade': 'A', 'lowestGrade': 'F', 'bandsText': '80 = A'})
    with pytest.raises(ValueError):
        save_template(s, {'name': 'Bad2', 'scaleType': 'letter', 'highestGrade': 'A', 'lowestGrade': 'F', 'bandsText': '101 = A\n0 = F'})


def test_category_weight_validation_and_subject_independence():
    s = make_state()
    # Decimal weights totaling exact 100%
    save_policy(s, {
        'subjectId': 'sub1',
        'passingThreshold': 75,
        'categories': [
            {'id': 'c1', 'name': 'Activities', 'weight': '12.5', 'calculationMethod': 'total_points'},
            {'id': 'c2', 'name': 'Laboratory', 'weight': '12.5', 'calculationMethod': 'total_points'},
            {'id': 'c3', 'name': 'Quizzes', 'weight': '15', 'calculationMethod': 'total_points'},
            {'id': 'c4', 'name': 'Prelims', 'weight': '20', 'calculationMethod': 'total_points'},
            {'id': 'c5', 'name': 'Midterms', 'weight': '20', 'calculationMethod': 'total_points'},
            {'id': 'c6', 'name': 'Finals', 'weight': '20', 'calculationMethod': 'total_points'},
        ],
    })
    # Independent configuration for sub2
    save_policy(s, {
        'subjectId': 'sub2',
        'passingThreshold': 60,
        'categories': [
            {'id': 'd1', 'name': 'Laboratory', 'weight': '40', 'calculationMethod': 'total_points'},
            {'id': 'd2', 'name': 'Project', 'weight': '30', 'calculationMethod': 'equal_weight'},
            {'id': 'd3', 'name': 'Finals', 'weight': '30', 'calculationMethod': 'total_points'},
        ],
    })
    assert len(s['userSettings']['grading-sub1']['categories']) == 6
    assert len(s['userSettings']['grading-sub2']['categories']) == 3

    # 90% and 110% rejected
    with pytest.raises(ValueError, match='remaining'):
        save_policy(s, {'subjectId': 'sub1', 'categories': [{'name': 'A', 'weight': 90}]})
    with pytest.raises(ValueError, match='excess'):
        save_policy(s, {'subjectId': 'sub1', 'categories': [{'name': 'A', 'weight': 60}, {'name': 'B', 'weight': 50}]})
    # Duplicate category names rejected
    with pytest.raises(ValueError, match='Duplicate'):
        save_policy(s, {'subjectId': 'sub1', 'categories': [{'name': 'Quiz', 'weight': 50}, {'name': 'quiz', 'weight': 50}]})


def test_total_points_equal_weight_standing_final_and_zero_scores():
    s = make_state()
    save_policy(s, {
        'subjectId': 'sub1',
        'templateId': 'tpl-num-1-to-5',
        'mode': 'template',
        'passingThreshold': 75,
        'categories': [
            {'id': 'act', 'name': 'Activities', 'weight': 15, 'calculationMethod': 'total_points'},
            {'id': 'quiz', 'name': 'Quizzes', 'weight': 15, 'calculationMethod': 'total_points'},
            {'id': 'lab', 'name': 'Laboratory', 'weight': 10, 'calculationMethod': 'total_points'},
            {'id': 'pre', 'name': 'Prelims', 'weight': 20, 'calculationMethod': 'total_points'},
            {'id': 'mid', 'name': 'Midterms', 'weight': 20, 'calculationMethod': 'total_points'},
            {'id': 'fin', 'name': 'Finals', 'weight': 20, 'calculationMethod': 'total_points'},
        ],
    })

    # Activities: 45/50, 18/20, 24/30 -> 87/100 = 87% -> 13.05 pts
    a1 = save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'act', 'title': 'Activity 1', 'obtainedScore': 45, 'maxScore': 50})
    assert a1['score'] == 90.0
    save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'act', 'title': 'Activity 2', 'obtainedScore': 18, 'maxScore': 20})
    save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'act', 'title': 'Activity 3', 'obtainedScore': 24, 'maxScore': 30})
    # Quizzes: 12/15 -> 80% -> 12 pts
    save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'quiz', 'title': 'Quiz 1', 'obtainedScore': 80, 'maxScore': 100})
    # Lab: 90% -> 9 pts
    save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'lab', 'title': 'Lab 1', 'obtainedScore': 9, 'maxScore': 10})
    # Prelims: 90% -> 18 pts
    save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'pre', 'title': 'Prelim', 'obtainedScore': 90, 'maxScore': 100})

    gb = calculate_subject_gradebook(s, 'sub1')
    act_cat = next(c for c in gb['categories'] if c['id'] == 'act')
    assert act_cat['percentage'] == 87.0
    assert act_cat['weightedContribution'] == 13.05
    assert gb['earnedPoints'] == 52.05
    assert gb['coveragePct'] == 60.0
    assert gb['remainingWeight'] == 40.0
    assert gb['currentStanding'] == 86.75
    assert gb['isProvisional'] is True
    assert gb['finalGrade'] is None

    # Switch Activities to equal_weight: (90+90+80)/3 = 86.67%, contribution = 13.0
    save_policy(s, {
        'subjectId': 'sub1',
        'templateId': 'tpl-num-1-to-5',
        'mode': 'template',
        'passingThreshold': 75,
        'categories': [
            {'id': 'act', 'name': 'Activities', 'weight': 15, 'calculationMethod': 'equal_weight'},
            {'id': 'quiz', 'name': 'Quizzes', 'weight': 15, 'calculationMethod': 'total_points'},
            {'id': 'lab', 'name': 'Laboratory', 'weight': 10, 'calculationMethod': 'total_points'},
            {'id': 'pre', 'name': 'Prelims', 'weight': 20, 'calculationMethod': 'total_points'},
            {'id': 'mid', 'name': 'Midterms', 'weight': 20, 'calculationMethod': 'total_points'},
            {'id': 'fin', 'name': 'Finals', 'weight': 20, 'calculationMethod': 'total_points'},
        ],
    })
    gb2 = calculate_subject_gradebook(s, 'sub1')
    act_cat2 = next(c for c in gb2['categories'] if c['id'] == 'act')
    assert act_cat2['percentage'] == 86.67
    assert act_cat2['weightedContribution'] == 13.0

    # Genuinely recorded zero score counts as 0, while ungraded Finals remains ungraded
    save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'mid', 'title': 'Midterm', 'obtainedScore': 0, 'maxScore': 100})
    gb3 = calculate_subject_gradebook(s, 'sub1')
    mid_cat = next(c for c in gb3['categories'] if c['id'] == 'mid')
    fin_cat = next(c for c in gb3['categories'] if c['id'] == 'fin')
    assert mid_cat['isGraded'] is True and mid_cat['percentage'] == 0.0
    assert fin_cat['isGraded'] is False and fin_cat['percentage'] is None

    # Complete Finals and confirm final grade
    save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'fin', 'title': 'Finals', 'obtainedScore': 90, 'maxScore': 100})
    save_policy(s, {
        'subjectId': 'sub1',
        'templateId': 'tpl-num-1-to-5',
        'mode': 'template',
        'passingThreshold': 75,
        'finalConfirmed': True,
        'categories': s['userSettings']['grading-sub1']['categories'],
    })
    gb_final = calculate_subject_gradebook(s, 'sub1')
    assert gb_final['isFinal'] is True
    assert gb_final['finalGrade'] == gb_final['earnedPoints']

    # Invalid scores rejected
    with pytest.raises(ValueError):
        save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'act', 'title': 'Bad', 'obtainedScore': 10, 'maxScore': 0})
    with pytest.raises(ValueError):
        save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'act', 'title': 'Bad2', 'obtainedScore': 55, 'maxScore': 50})


def test_category_rename_deletion_protection_target_and_legacy_migration():
    s = make_state()
    save_policy(s, {
        'subjectId': 'sub1',
        'templateId': 'tpl-num-1-to-5',
        'mode': 'template',
        'passingThreshold': 75,
        'categories': [
            {'id': 'act', 'name': 'Activities', 'weight': 60, 'calculationMethod': 'total_points'},
            {'id': 'fin', 'name': 'Finals', 'weight': 40, 'calculationMethod': 'total_points'},
        ],
    })
    res = save_assessment(s, {'subjectId': 'sub1', 'categoryId': 'act', 'title': 'Act 1', 'obtainedScore': 86.75, 'maxScore': 100})

    # Target calculator: earned = 52.05, remaining = 40 -> target 85 needs 82.38%
    t_ach = calculate_subject_target(s, {'subjectId': 'sub1', 'target': '85'})
    assert t_ach['status'] == 'achievable'
    assert t_ach['needed'] == 82.38

    t_unach = calculate_subject_target(s, {'subjectId': 'sub1', 'target': '99'})
    assert t_unach['status'] == 'unachievable'

    t_sec = calculate_subject_target(s, {'subjectId': 'sub1', 'target': '40'})
    assert t_sec['status'] == 'secured'

    # Rename preserves categoryId & assessment relationship
    save_policy(s, {
        'subjectId': 'sub1',
        'categories': [
            {'id': 'act', 'name': 'Classwork', 'weight': 60, 'calculationMethod': 'total_points'},
            {'id': 'fin', 'name': 'Finals', 'weight': 40, 'calculationMethod': 'total_points'},
        ],
    })
    assert calculate_subject_gradebook(s, 'sub1')['assessmentCount'] == 1

    # Deletion protection: removing 'act' without reassignment/archive fails
    with pytest.raises(ValueError, match='Cannot remove category'):
        save_policy(s, {
            'subjectId': 'sub1',
            'categories': [{'id': 'fin', 'name': 'Finals', 'weight': 100, 'calculationMethod': 'total_points'}],
        })

    # Explicit reassignment succeeds
    save_policy(s, {
        'subjectId': 'sub1',
        'categories': [{'id': 'fin', 'name': 'Finals', 'weight': 100, 'calculationMethod': 'total_points'}],
        'reassignToCategoryId': 'fin',
    })
    assert s['grades'][res['id']]['categoryId'] == 'fin'

    # Legacy migration requires explicit confirmation & preserves backup
    s['grades']['leg1'] = {'id': 'leg1', 'subjectId': 'sub1', 'title': 'Old Exam', 'score': 88, 'weight': 20, 'isLegacy': True}
    with pytest.raises(ValueError):
        migrate_legacy_assessment(s, {'id': 'leg1', 'categoryId': 'fin', 'confirm': False})
    migrate_legacy_assessment(s, {'id': 'leg1', 'categoryId': 'fin', 'obtainedScore': 88, 'maxScore': 100, 'confirm': True})
    assert s['grades']['leg1']['legacyBackup']['score'] == 88
    assert s['grades']['leg1']['categoryId'] == 'fin'


def test_gradebook_persistence_ownership_and_dashboard_integration(tmp_path):
    cfg = {'TESTING': True, 'SECRET_KEY': 'test', 'DATABASE': str(tmp_path / 'gb.sqlite'), 'PRODUCTION': False}
    app = create_app(cfg)
    store = app.extensions['store']
    store.save_profile('alice', {'onboarding_complete': True, 'email': 'alice@example.com'})
    store.save_profile('bob', {'onboarding_complete': True, 'email': 'bob@example.com'})
    sub_id = store.add('alice', 'subjects', {'subjectCode': 'CS 101', 'subjectName': 'Intro to CS', 'schemaVersion': 2})

    client = app.test_client()
    with client.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a')

    # Configure policy + add assessment via /api/v2/<action>
    r1 = client.post('/api/v2/grading-policy', json={
        'subjectId': sub_id, 'passingThreshold': 75, 'categories': [{'id': 'c1', 'name': 'Quizzes', 'weight': 100}],
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r1.status_code == 200, r1.json

    r2 = client.post('/api/v2/grades', json={
        'subjectId': sub_id, 'categoryId': 'c1', 'title': 'Quiz 1', 'obtainedScore': 45, 'maxScore': 50,
    }, headers={'X-CSRF-Token': 'csrf-a'})
    assert r2.status_code == 200 and r2.json['score'] == 90.0

    # Account isolation: Bob cannot modify Alice's subject
    with client.session_transaction() as sess:
        sess.update(uid='bob', csrf='csrf-b')
    r_bob = client.post('/api/v2/grading-policy', json={
        'subjectId': sub_id, 'passingThreshold': 75, 'categories': [{'name': 'All', 'weight': 100}],
    }, headers={'X-CSRF-Token': 'csrf-b'})
    assert r_bob.status_code == 400

    # Restart app & verify SQLite persistence + /app & /app/grades rendering
    restarted = create_app(cfg).test_client()
    with restarted.session_transaction() as sess:
        sess.update(uid='alice', csrf='csrf-a2')
    grades_html = restarted.get('/app/grades').data.decode('utf-8')
    assert 'CS 101' in grades_html
    assert '90.0%' in grades_html
    assert 'Quizzes' in grades_html
    assert 'Grading Settings' in grades_html

    overview_html = restarted.get('/app').data.decode('utf-8')
    assert '90.0%' in overview_html
