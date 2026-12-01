"""User-defined grading templates, subject policies, and category-based gradebook calculations.
No institutional policy is assumed unless explicitly verified; all calculations use exact Decimal math.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, ROUND_HALF_UP
from uuid import uuid4
from app.algorithms.core import number, weighted_grade
from app.services.v2_store import get_active, identifier, now, stamp

SUGGESTED_CATEGORIES = [
    'Activities', 'Laboratory', 'Quizzes', 'Assignments', 'Attendance',
    'Recitation', 'Projects', 'Prelims', 'Midterms', 'Finals',
    'Practical Examinations', 'Performance Tasks',
]

SCALE_TYPES = (
    'numerical_lower_better',
    'numerical_higher_better',
    'percentage',
    'letter',
    'pass_fail',
    'custom',
)

ROUNDING_RULES = {
    'half_up': ROUND_HALF_UP,
    'half_even': ROUND_HALF_EVEN,
    'none': None,
}

CALCULATION_METHODS = ('total_points', 'equal_weight', 'custom_weighted')

STARTER_TEMPLATES = [
    {
        'id': 'tpl-num-1-to-5',
        'name': 'Numerical (1.00 Highest – 5.00 Lowest)',
        'scaleType': 'numerical_lower_better',
        'direction': 'lower_better',
        'highestGrade': '1.00',
        'lowestGrade': '5.00',
        'passingThreshold': 75.0,
        'decimalPrecision': 2,
        'roundingRule': 'half_up',
        'isDefault': False,
        'bandsText': '97 = 1.00\n94 = 1.25\n91 = 1.50\n88 = 1.75\n85 = 2.00\n82 = 2.25\n79 = 2.50\n76 = 2.75\n75 = 3.00\n0 = 5.00',
    },
    {
        'id': 'tpl-num-4-higher',
        'name': 'Numerical (4.00 Highest – 0.00 Lowest)',
        'scaleType': 'numerical_higher_better',
        'direction': 'higher_better',
        'highestGrade': '4.00',
        'lowestGrade': '0.00',
        'passingThreshold': 60.0,
        'decimalPrecision': 2,
        'roundingRule': 'half_up',
        'isDefault': False,
        'bandsText': '92 = 4.00\n86 = 3.50\n80 = 3.00\n74 = 2.50\n68 = 2.00\n64 = 1.50\n60 = 1.00\n0 = 0.00',
    },
    {
        'id': 'tpl-percentage',
        'name': 'Percentage (0% – 100%)',
        'scaleType': 'percentage',
        'direction': 'higher_better',
        'highestGrade': '100%',
        'lowestGrade': '0%',
        'passingThreshold': 75.0,
        'decimalPrecision': 2,
        'roundingRule': 'half_up',
        'isDefault': True,
        'bandsText': '',
    },
    {
        'id': 'tpl-letter',
        'name': 'Letter Grading (A – F)',
        'scaleType': 'letter',
        'direction': 'higher_better',
        'highestGrade': 'A',
        'lowestGrade': 'F',
        'passingThreshold': 60.0,
        'decimalPrecision': 2,
        'roundingRule': 'half_up',
        'isDefault': False,
        'bandsText': '93 = A\n90 = A-\n87 = B+\n83 = B\n80 = B-\n77 = C+\n73 = C\n70 = C-\n60 = D\n0 = F',
    },
    {
        'id': 'tpl-pass-fail',
        'name': 'Pass / Fail',
        'scaleType': 'pass_fail',
        'direction': 'higher_better',
        'highestGrade': 'Pass',
        'lowestGrade': 'Fail',
        'passingThreshold': 75.0,
        'decimalPrecision': 2,
        'roundingRule': 'half_up',
        'isDefault': False,
        'bandsText': '75 = Pass\n0 = Fail',
    },
    {
        'id': 'tpl-custom',
        'name': 'Custom Scale (Editable)',
        'scaleType': 'custom',
        'direction': 'higher_better',
        'highestGrade': '10.00',
        'lowestGrade': '1.00',
        'passingThreshold': 60.0,
        'decimalPrecision': 2,
        'roundingRule': 'half_up',
        'isDefault': False,
        'bandsText': '90 = 10.00\n80 = 8.00\n70 = 7.00\n60 = 6.00\n0 = 1.00',
    },
]


def _dec(value, label='number') -> Decimal:
    """Convert a value to a finite Decimal or raise ValueError."""
    if isinstance(value, bool) or value is None or str(value).strip() == '':
        raise ValueError(f'Enter a valid {label}.')
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError(f'Enter a valid {label}.')
    if not d.is_finite():
        raise ValueError(f'Enter a finite {label}.')
    return d


def _round_dec(value: Decimal, precision: int = 2, rounding_rule: str = 'half_up') -> Decimal:
    """Round a Decimal using the configured precision and rounding mode."""
    precision = max(0, min(4, int(precision)))
    mode = ROUNDING_RULES.get(rounding_rule, ROUND_HALF_UP)
    if mode is None:
        return value.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
    q = Decimal('1') if precision == 0 else Decimal('0.' + '0' * precision)
    return value.quantize(q, rounding=mode)


def _parse_bands(text: str, passing_threshold: float, allow_empty: bool = False) -> list:
    """Parse and validate minimum-percentage-to-grade-label bands."""
    if not isinstance(text, str) or len(text) > 4000:
        raise ValueError('Enter a grading scale of at most 4000 characters.')
    bands = []
    for line in text.splitlines():
        if not line.strip():
            continue
        minimum, separator, label = line.partition('=')
        if not separator or not label.strip() or len(label.strip()) > 40:
            raise ValueError('Use minimum percentage = equivalent, one per line.')
        min_val = number(minimum.strip(), 0, 100)
        bands.append({
            'minimum': min_val,
            'label': label.strip(),
            'passing': min_val >= passing_threshold,
        })
    if not bands:
        if allow_empty:
            return []
        raise ValueError('Use distinct thresholds and include a 0% band, with at most 30 bands.')
    if len(bands) > 30 or len({x['minimum'] for x in bands}) != len(bands) or min(x['minimum'] for x in bands) != 0:
        raise ValueError('Use distinct thresholds and include a 0% band, with at most 30 bands.')
    bands.sort(key=lambda x: x['minimum'], reverse=True)
    return bands


def ensure_starter_templates(state: dict) -> list:
    """Populate editable starter templates if the user has none yet."""
    templates = state.setdefault('gradingTemplates', {})
    if not templates:
        for tpl in STARTER_TEMPLATES:
            passing = tpl['passingThreshold']
            bands = _parse_bands(tpl['bandsText'], passing, allow_empty=(tpl['scaleType'] == 'percentage'))
            templates[tpl['id']] = dict(stamp({
                'name': tpl['name'],
                'scaleType': tpl['scaleType'],
                'direction': tpl['direction'],
                'highestGrade': tpl['highestGrade'],
                'lowestGrade': tpl['lowestGrade'],
                'passingThreshold': passing,
                'decimalPrecision': tpl['decimalPrecision'],
                'roundingRule': tpl['roundingRule'],
                'isDefault': tpl['isDefault'],
                'version': 1,
                'bands': bands,
                'bandsText': '\n'.join(f"{x['minimum']:g} = {x['label']}" for x in bands),
                'isUserConfigured': True,
            }), id=tpl['id'])
    return [x for x in templates.values() if not x.get('archivedAt')]


def save_template(state: dict, data: dict) -> dict:
    """Create or update a reusable user-configured grading template."""
    ensure_starter_templates(state)
    key = identifier(data.get('id'))
    old = state['gradingTemplates'].get(key)
    name = str(data.get('name', '')).strip()
    if not name or len(name) > 120:
        raise ValueError('Enter a template name (1-120 characters).')

    scale_type = data.get('scaleType', 'custom')
    if scale_type not in SCALE_TYPES:
        raise ValueError('Choose a valid grading scale type.')

    direction = data.get('direction', 'higher_better')
    if direction not in ('higher_better', 'lower_better'):
        raise ValueError('Choose a valid grading direction.')

    highest_grade = str(data.get('highestGrade', '')).strip()[:40]
    lowest_grade = str(data.get('lowestGrade', '')).strip()[:40]
    if not highest_grade or not lowest_grade:
        raise ValueError('Enter both highest and lowest grade labels.')

    passing = number(data.get('passingThreshold', 75), 0, 100)
    precision = int(number(data.get('decimalPrecision', 2), 0, 4))
    rounding = data.get('roundingRule', 'half_up')
    if rounding not in ROUNDING_RULES:
        raise ValueError('Choose a valid rounding rule.')

    bands_input = data.get('bands')
    if isinstance(bands_input, list) and scale_type != 'percentage':
        lines = [f"{b.get('minimum')} = {b.get('label', '').strip()}" for b in bands_input if str(b.get('label', '')).strip()]
        bands_text = '\n'.join(lines)
    else:
        bands_text = str(data.get('bandsText', '') or '')

    bands = _parse_bands(bands_text, passing, allow_empty=(scale_type == 'percentage'))
    is_default = bool(data.get('isDefault', False))
    if is_default:
        for existing in state['gradingTemplates'].values():
            existing['isDefault'] = False

    version = (old.get('version', 1) + 1) if old else 1
    payload = {
        'name': name,
        'scaleType': scale_type,
        'direction': direction,
        'highestGrade': highest_grade,
        'lowestGrade': lowest_grade,
        'passingThreshold': passing,
        'decimalPrecision': precision,
        'roundingRule': rounding,
        'isDefault': is_default,
        'version': version,
        'bands': bands,
        'bandsText': '\n'.join(f"{x['minimum']:g} = {x['label']}" for x in bands),
        'isUserConfigured': True,
    }
    state['gradingTemplates'][key] = dict(stamp(payload, old), id=key)
    return {'id': key, 'version': version}


def duplicate_template(state: dict, template_id: str) -> dict:
    """Duplicate an existing grading template for customization."""
    ensure_starter_templates(state)
    source = get_active(state, 'gradingTemplates', template_id)
    new_id = 'tpl-' + uuid4().hex[:10]
    copy_data = {
        'name': f"{source['name']} (Copy)"[:120],
        'scaleType': source.get('scaleType', 'custom'),
        'direction': source.get('direction', 'higher_better'),
        'highestGrade': source.get('highestGrade', '100%'),
        'lowestGrade': source.get('lowestGrade', '0%'),
        'passingThreshold': source.get('passingThreshold', 75),
        'decimalPrecision': source.get('decimalPrecision', 2),
        'roundingRule': source.get('roundingRule', 'half_up'),
        'isDefault': False,
        'version': 1,
        'bands': list(source.get('bands', [])),
        'bandsText': source.get('bandsText', ''),
        'isUserConfigured': True,
    }
    state['gradingTemplates'][new_id] = dict(stamp(copy_data), id=new_id)
    return {'id': new_id}


def set_default_template(state: dict, template_id: str) -> dict:
    """Mark a grading template as the user's default."""
    ensure_starter_templates(state)
    get_active(state, 'gradingTemplates', template_id)
    for k, tpl in state['gradingTemplates'].items():
        tpl['isDefault'] = (k == template_id)
        tpl['updatedAt'] = now()
    return {'id': template_id}


def _validate_categories(categories_raw, state, subject_id, old_policy, data):
    """Validate subject categories with exact Decimal arithmetic and deletion protection."""
    if not isinstance(categories_raw, list) or not categories_raw:
        raise ValueError('Add at least one assessment category totaling 100%.')
    if len(categories_raw) > 25:
        raise ValueError('Use at most 25 assessment categories per subject.')

    validated = []
    seen_names = set()
    total_weight = Decimal('0')

    for idx, raw in enumerate(categories_raw):
        if not isinstance(raw, dict):
            raise ValueError('Invalid category entry.')
        name = str(raw.get('name', '')).strip()
        if not name or len(name) > 80:
            raise ValueError('Every category must have a non-empty name (at most 80 characters).')
        norm_name = name.casefold()
        if norm_name in seen_names:
            raise ValueError(f'Duplicate category name "{name}". Category names must be unique within a subject.')
        seen_names.add(norm_name)

        weight_dec = _dec(raw.get('weight'), f'weight for {name}')
        if weight_dec <= Decimal('0') or weight_dec > Decimal('100'):
            raise ValueError(f'Category "{name}" weight must be greater than 0% and at most 100%.')
        total_weight += weight_dec

        method = raw.get('calculationMethod', 'total_points')
        if method not in CALCULATION_METHODS:
            raise ValueError(f'Choose a valid calculation method for "{name}".')

        cat_id = str(raw.get('id') or '').strip()
        if not cat_id:
            cat_id = 'cat_' + uuid4().hex[:10]
        else:
            cat_id = identifier(cat_id)

        validated.append({
            'id': cat_id,
            'name': name,
            'weight': float(weight_dec),
            'weightStr': str(weight_dec.normalize()),
            'calculationMethod': method,
            'order': idx,
        })

    if total_weight != Decimal('100'):
        diff = Decimal('100') - total_weight
        if diff > 0:
            raise ValueError(f'Category weights must total exactly 100% (currently {total_weight:g}%, {diff:g}% remaining).')
        raise ValueError(f'Category weights must total exactly 100% (currently {total_weight:g}%, {-diff:g}% excess).')

    # Protect existing assessments if a category is being removed
    new_ids = {c['id'] for c in validated}
    old_cats = {c['id']: c for c in (old_policy or {}).get('categories', []) if c.get('id')}
    removed_ids = set(old_cats.keys()) - new_ids

    if removed_ids:
        linked = [
            a for a in state['grades'].values()
            if not a.get('archivedAt') and a.get('subjectId') == subject_id and a.get('categoryId') in removed_ids
        ]
        if linked:
            reassign_id = data.get('reassignToCategoryId')
            archive_flag = bool(data.get('archiveCategoryAssessments'))
            if reassign_id and reassign_id in new_ids:
                ts = now()
                for a in linked:
                    a['categoryId'] = reassign_id
                    a['updatedAt'] = ts
            elif archive_flag:
                ts = now()
                for a in linked:
                    a['archivedAt'] = ts
                    a['updatedAt'] = ts
            else:
                names = ', '.join(old_cats[cid]['name'] for cid in removed_ids if any(a.get('categoryId') == cid for a in linked))
                raise ValueError(
                    f'Cannot remove category ({names}) because it has {len(linked)} recorded assessment(s). '
                    'Reassign or archive those assessments first.'
                )

    return validated


def save_policy(state: dict, data: dict) -> dict:
    """Save subject-specific grading policy, scale template snapshot, and category weights."""
    subject = data.get('subjectId')
    get_active(state, 'subjects', subject)
    key = 'grading-' + subject
    old = state['userSettings'].get(key)

    template_id = str(data.get('templateId') or '').strip()
    template_snapshot = None
    template_version = None

    if template_id:
        ensure_starter_templates(state)
        tpl = get_active(state, 'gradingTemplates', template_id)
        template_version = tpl.get('version', 1)
        template_snapshot = {
            'id': tpl['id'],
            'name': tpl['name'],
            'scaleType': tpl.get('scaleType', 'custom'),
            'direction': tpl.get('direction', 'higher_better'),
            'highestGrade': tpl.get('highestGrade', ''),
            'lowestGrade': tpl.get('lowestGrade', ''),
            'passingThreshold': tpl.get('passingThreshold', 75),
            'decimalPrecision': tpl.get('decimalPrecision', 2),
            'roundingRule': tpl.get('roundingRule', 'half_up'),
            'bands': list(tpl.get('bands', [])),
            'bandsText': tpl.get('bandsText', ''),
            'version': template_version,
        }

    default_passing = template_snapshot['passingThreshold'] if template_snapshot else 75
    passing = number(data.get('passingThreshold', default_passing), 0, 100)

    mode = data.get('mode')
    if not mode:
        mode = 'template' if template_snapshot else 'percentage'
    if mode not in ('percentage', 'equivalents', 'template'):
        raise ValueError('Choose percentage, custom equivalents, or a grading template.')

    if mode == 'template' and template_snapshot:
        bands = list(template_snapshot.get('bands', []))
        bands_text = template_snapshot.get('bandsText', '')
    elif mode == 'equivalents':
        text = data.get('bandsText', '')
        bands = _parse_bands(text, passing, allow_empty=False)
        bands_text = '\n'.join(f"{x['minimum']:g} = {x['label']}" for x in bands)
    else:
        bands = []
        bands_text = ''

    precision = int(number(data.get('decimalPrecision', template_snapshot['decimalPrecision'] if template_snapshot else 2), 0, 4))
    rounding = data.get('roundingRule', template_snapshot['roundingRule'] if template_snapshot else 'half_up')
    if rounding not in ROUNDING_RULES:
        raise ValueError('Choose a valid rounding rule.')

    target_grade = str(data.get('targetGrade', '') or '').strip()[:40]
    if target_grade:
        try:
            t_num = float(target_grade)
            if t_num < 0 or t_num > 100:
                pass  # May be a scale equivalent like 1.25 or 4.00
        except ValueError:
            pass

    categories = old.get('categories', []) if old else []
    if 'categories' in data and data['categories'] is not None:
        categories = _validate_categories(data['categories'], state, subject, old, data)

    final_confirmed = bool(data.get('finalConfirmed', (old or {}).get('finalConfirmed', False)))

    payload = {
        'subjectId': subject,
        'templateId': template_id,
        'templateVersion': template_version,
        'templateSnapshot': template_snapshot,
        'passingThreshold': passing,
        'mode': mode,
        'bands': bands,
        'bandsText': bands_text,
        'decimalPrecision': precision,
        'roundingRule': rounding,
        'targetGrade': target_grade,
        'finalConfirmed': final_confirmed,
        'categories': categories,
    }
    state['userSettings'][key] = dict(stamp(payload, old), id=key)
    return {'id': key, 'categories': categories}


def save_assessment(state: dict, data: dict) -> dict:
    """Create or update an assessment. Backend is authoritative for percentage calculation."""
    key = identifier(data.get('id'))
    old = state['grades'].get(key)
    subject_id = str(data.get('subjectId') or '').strip()
    if subject_id:
        get_active(state, 'subjects', subject_id)

    title = str(data.get('title', '')).strip()
    if not title or len(title) > 160:
        raise ValueError('Enter an assessment name (1-160 characters).')

    policy = state['userSettings'].get('grading-' + subject_id) if subject_id else None
    has_categories = bool(policy and policy.get('categories'))
    is_raw_entry = ('obtainedScore' in data or 'maxScore' in data) and data.get('maxScore') not in (None, '')

    if is_raw_entry or (has_categories and data.get('categoryId')):
        if not subject_id:
            raise ValueError('Select a subject for this assessment.')
        category_id = str(data.get('categoryId') or '').strip()
        if has_categories:
            cat = next((c for c in policy['categories'] if c['id'] == category_id), None)
            if not cat:
                raise ValueError('Select a valid grading category configured for this subject.')
        else:
            cat = None

        obtained_dec = _dec(data.get('obtainedScore'), 'obtained score')
        max_dec = _dec(data.get('maxScore'), 'maximum score')
        if max_dec <= Decimal('0'):
            raise ValueError('Maximum possible score must be greater than 0.')
        if obtained_dec < Decimal('0'):
            raise ValueError('Obtained score cannot be negative.')
        if obtained_dec > max_dec:
            raise ValueError('Obtained score cannot exceed the maximum possible score.')

        pct_dec = (obtained_dec / max_dec) * Decimal('100')
        pct_rounded = float(_round_dec(pct_dec, 4, 'half_up'))

        assessment_weight = 0.0
        if cat and cat.get('calculationMethod') == 'custom_weighted':
            w_dec = _dec(data.get('weight'), 'assessment weight')
            if w_dec <= Decimal('0') or w_dec > Decimal('100'):
                raise ValueError('Assessment weight must be greater than 0 and at most 100.')
            assessment_weight = float(w_dec)

        assessment_date = str(data.get('assessmentDate', '') or '').strip()[:20]
        notes = str(data.get('notes', '') or '').strip()[:500]
        task_id = str(data.get('taskId', '') or '').strip()[:100]
        if task_id:
            get_active(state, 'tasks', task_id)
        grading_period = str(data.get('gradingPeriod', '') or '').strip()[:60]

        payload = {
            'title': title,
            'subjectId': subject_id,
            'categoryId': category_id,
            'obtainedScore': float(obtained_dec),
            'maxScore': float(max_dec),
            'score': pct_rounded,
            'weight': assessment_weight,
            'assessmentDate': assessment_date,
            'notes': notes,
            'taskId': task_id,
            'gradingPeriod': grading_period,
            'isLegacy': False,
        }
        state['grades'][key] = dict(stamp(payload, old), id=key)
        return {'id': key, 'score': pct_rounded}

    # Legacy weighted-percentage assessment path (for backward compatibility & tests)
    weight = number(data.get('weight'), 0, 100)
    score = number(data.get('score'), 0, 100)
    existing_weight = sum(
        row.get('weight', 0) for record_id, row in state['grades'].items()
        if record_id != key and row.get('subjectId', '') == subject_id and not row.get('archivedAt') and not row.get('categoryId')
    )
    if existing_weight + weight > 100:
        raise ValueError('Assessment weights for this subject exceed 100%.')

    payload = {
        'title': title,
        'subjectId': subject_id,
        'score': score,
        'weight': weight,
        'isLegacy': True,
    }
    state['grades'][key] = dict(stamp(payload, old), id=key)
    return {'id': key, 'score': score}


def migrate_legacy_assessment(state: dict, data: dict) -> dict:
    """Convert a legacy assessment to a category-based assessment after explicit user confirmation."""
    if not data.get('confirm'):
        raise ValueError('Explicit confirmation is required to migrate a legacy assessment.')
    assessment_id = data.get('id')
    record = get_active(state, 'grades', assessment_id)
    subject_id = record.get('subjectId') or data.get('subjectId')
    get_active(state, 'subjects', subject_id)
    policy = state['userSettings'].get('grading-' + subject_id)
    if not policy or not policy.get('categories'):
        raise ValueError('Configure subject grading categories before migrating assessments.')

    category_id = data.get('categoryId')
    if not any(c['id'] == category_id for c in policy['categories']):
        raise ValueError('Choose a valid target category.')

    obtained = data.get('obtainedScore', record.get('score', 0))
    maximum = data.get('maxScore', 100)
    obtained_dec = _dec(obtained, 'obtained score')
    max_dec = _dec(maximum, 'maximum score')
    if max_dec <= Decimal('0') or obtained_dec < Decimal('0') or obtained_dec > max_dec:
        raise ValueError('Enter valid obtained and maximum scores.')

    # Preserve original legacy snapshot for auditability
    if 'legacyBackup' not in record:
        record['legacyBackup'] = {
            'score': record.get('score'),
            'weight': record.get('weight'),
            'migratedAt': now(),
        }
    record['subjectId'] = subject_id
    record['categoryId'] = category_id
    record['obtainedScore'] = float(obtained_dec)
    record['maxScore'] = float(max_dec)
    record['score'] = float(_round_dec((obtained_dec / max_dec) * Decimal('100'), 4, 'half_up'))
    record['isLegacy'] = False
    record['updatedAt'] = now()
    return {'id': assessment_id, 'score': record['score']}


def _resolve_scale(policy: dict) -> dict:
    """Return effective scale metadata (template snapshot or direct policy)."""
    if not policy:
        return {}
    snap = policy.get('templateSnapshot')
    if snap and policy.get('mode') == 'template':
        return snap
    return policy


def interpretation(state: dict, subject: str, score) -> dict:
    """Convert a percentage score to its configured grade label and passing status."""
    policy = state['userSettings'].get('grading-' + subject) if subject else None
    if score is None:
        return {'gradeLabel': 'Incomplete', 'passingStatus': 'Not yet determined'}
    if not policy:
        return {'gradeLabel': f'{score:g}%', 'passingStatus': 'Passing threshold not configured'}
    scale = _resolve_scale(policy)
    precision = int(policy.get('decimalPrecision', scale.get('decimalPrecision', 2)))
    rounding = policy.get('roundingRule', scale.get('roundingRule', 'half_up'))
    rounded_score = float(_round_dec(_dec(score), precision, rounding))
    bands = scale.get('bands') or policy.get('bands') or []
    label = next((x['label'] for x in bands if rounded_score >= x['minimum']), f'{rounded_score:g}%')
    passing_threshold = policy.get('passingThreshold', scale.get('passingThreshold', 75))
    return {
        'gradeLabel': label,
        'passingStatus': 'Passing' if rounded_score >= passing_threshold else 'Below passing threshold',
    }


def _calculate_category_stats(cat: dict, assessments: list, precision: int, rounding: str) -> dict:
    """Compute exact Decimal category percentage and weighted contribution."""
    cat_weight = _dec(cat['weight'])
    method = cat.get('calculationMethod', 'total_points')
    active_items = [a for a in assessments if not a.get('archivedAt')]

    if not active_items:
        return {
            'id': cat['id'],
            'name': cat['name'],
            'weight': float(cat_weight),
            'calculationMethod': method,
            'assessmentCount': 0,
            'isGraded': False,
            'percentage': None,
            'weightedContribution': 0.0,
            'assessments': [],
        }

    if method == 'equal_weight':
        pcts = []
        for a in active_items:
            if a.get('maxScore') and float(a['maxScore']) > 0:
                p = (_dec(a['obtainedScore']) / _dec(a['maxScore'])) * Decimal('100')
            else:
                p = _dec(a.get('score', 0))
            pcts.append(p)
        cat_pct = sum(pcts) / Decimal(len(pcts))
    elif method == 'custom_weighted':
        total_w = sum(_dec(a.get('weight') or 0) for a in active_items)
        if total_w > Decimal('0'):
            weighted_sum = Decimal('0')
            for a in active_items:
                if a.get('maxScore') and float(a['maxScore']) > 0:
                    p = (_dec(a['obtainedScore']) / _dec(a['maxScore'])) * Decimal('100')
                else:
                    p = _dec(a.get('score', 0))
                weighted_sum += p * _dec(a.get('weight') or 0)
            cat_pct = weighted_sum / total_w
        else:
            pcts = [
                (_dec(a['obtainedScore']) / _dec(a['maxScore'])) * Decimal('100')
                if a.get('maxScore') and float(a['maxScore']) > 0
                else _dec(a.get('score', 0))
                for a in active_items
            ]
            cat_pct = sum(pcts) / Decimal(len(pcts))
    else:
        # Default: Method A — Total points
        sum_obt = Decimal('0')
        sum_max = Decimal('0')
        for a in active_items:
            if a.get('maxScore') and float(a['maxScore']) > 0:
                sum_obt += _dec(a['obtainedScore'])
                sum_max += _dec(a['maxScore'])
            else:
                sum_obt += _dec(a.get('score', 0))
                sum_max += Decimal('100')
        cat_pct = (sum_obt / sum_max) * Decimal('100') if sum_max > 0 else Decimal('0')

    contribution = (cat_pct / Decimal('100')) * cat_weight
    formatted_items = []
    for a in active_items:
        if a.get('maxScore') and float(a['maxScore']) > 0:
            item_pct = float(_round_dec((_dec(a['obtainedScore']) / _dec(a['maxScore'])) * Decimal('100'), precision, rounding))
        else:
            item_pct = float(_round_dec(_dec(a.get('score', 0)), precision, rounding))
        formatted_items.append(dict(a, calculatedPercentage=item_pct))

    return {
        'id': cat['id'],
        'name': cat['name'],
        'weight': float(cat_weight),
        'calculationMethod': method,
        'assessmentCount': len(active_items),
        'isGraded': True,
        'percentage': float(_round_dec(cat_pct, precision, rounding)),
        'percentageExact': cat_pct,
        'weightedContribution': float(_round_dec(contribution, precision, rounding)),
        'contributionExact': contribution,
        'assessments': formatted_items,
    }


def calculate_subject_gradebook(state: dict, subject_id: str) -> dict:
    """Compute complete subject gradebook state: category stats, standing, final grade, and equivalent."""
    subject = state['subjects'].get(subject_id, {})
    policy = state['userSettings'].get('grading-' + subject_id)
    all_assessments = [
        a for a in state['grades'].values()
        if not a.get('archivedAt') and a.get('subjectId', '') == subject_id
    ]

    if not policy or not policy.get('categories'):
        # Unconfigured or legacy weighted mode
        legacy_score = None
        try:
            if all_assessments and all('weight' in a and a.get('weight', 0) > 0 for a in all_assessments):
                legacy_score = weighted_grade(all_assessments)
        except ValueError:
            legacy_score = None
        interp = interpretation(state, subject_id, legacy_score)
        return {
            'subjectId': subject_id,
            'subjectCode': subject.get('subjectCode', ''),
            'subjectName': subject.get('subjectName', 'Unassigned assessments'),
            'units': subject.get('units', ''),
            'semester': subject.get('semester', ''),
            'academicYear': subject.get('academicYear', ''),
            'color': subject.get('color', '#6654a4'),
            'configured': False,
            'hasPolicyWithoutCategories': bool(policy),
            'policy': policy or {},
            'categories': [],
            'assessmentCount': len(all_assessments),
            'earnedPoints': legacy_score if legacy_score is not None else 0.0,
            'gradedWeight': 100.0 if legacy_score is not None else 0.0,
            'remainingWeight': 0.0 if legacy_score is not None else 100.0,
            'coveragePct': 100.0 if legacy_score is not None else 0.0,
            'currentStanding': legacy_score,
            'finalGrade': legacy_score,
            'isFinal': legacy_score is not None,
            'isProvisional': False if legacy_score is not None else True,
            'passingThreshold': (policy or {}).get('passingThreshold'),
            'scaleName': _resolve_scale(policy).get('name', 'Percentage') if policy else 'Not configured',
            'gradeLabel': interp['gradeLabel'],
            'passingStatus': interp['passingStatus'],
            'records': all_assessments,
            'legacyRecords': all_assessments,
        }

    scale = _resolve_scale(policy)
    precision = int(policy.get('decimalPrecision', scale.get('decimalPrecision', 2)))
    rounding = policy.get('roundingRule', scale.get('roundingRule', 'half_up'))

    cat_map = {c['id']: [] for c in policy['categories']}
    legacy_records = []
    for a in all_assessments:
        cid = a.get('categoryId')
        if cid in cat_map:
            cat_map[cid].append(a)
        else:
            legacy_records.append(a)

    cat_stats = []
    earned_exact = Decimal('0')
    graded_weight_exact = Decimal('0')
    total_assessments = 0

    for cat in sorted(policy['categories'], key=lambda x: x.get('order', 0)):
        stats = _calculate_category_stats(cat, cat_map[cat['id']], precision, rounding)
        cat_stats.append(stats)
        total_assessments += stats['assessmentCount']
        if stats['isGraded']:
            earned_exact += stats['contributionExact']
            graded_weight_exact += _dec(cat['weight'])

    remaining_exact = Decimal('100') - graded_weight_exact
    if graded_weight_exact > Decimal('0'):
        standing_exact = (earned_exact / graded_weight_exact) * Decimal('100')
        current_standing = float(_round_dec(standing_exact, precision, rounding))
    else:
        current_standing = None

    earned_points = float(_round_dec(earned_exact, precision, rounding))
    graded_weight = float(_round_dec(graded_weight_exact, precision, rounding))
    remaining_weight = float(_round_dec(remaining_exact, precision, rounding))

    is_final = bool(policy.get('finalConfirmed') and remaining_exact == Decimal('0') and graded_weight_exact == Decimal('100'))
    display_score = earned_points if is_final else current_standing
    interp = interpretation(state, subject_id, display_score)

    return {
        'subjectId': subject_id,
        'subjectCode': subject.get('subjectCode', ''),
        'subjectName': subject.get('subjectName', 'Subject'),
        'units': subject.get('units', ''),
        'semester': subject.get('semester', ''),
        'academicYear': subject.get('academicYear', ''),
        'color': subject.get('color', '#6654a4'),
        'configured': True,
        'hasPolicyWithoutCategories': False,
        'policy': policy,
        'categories': cat_stats,
        'assessmentCount': total_assessments,
        'earnedPoints': earned_points,
        'gradedWeight': graded_weight,
        'remainingWeight': remaining_weight,
        'coveragePct': graded_weight,
        'currentStanding': current_standing,
        'finalGrade': earned_points if is_final else None,
        'isFinal': is_final,
        'isProvisional': not is_final,
        'passingThreshold': policy.get('passingThreshold', 75),
        'scaleName': scale.get('name') or ('Custom Equivalents' if policy.get('mode') == 'equivalents' else 'Percentage (0–100%)'),
        'gradeLabel': interp['gradeLabel'],
        'passingStatus': interp['passingStatus'],
        'records': [a for c in cat_stats for a in c['assessments']],
        'legacyRecords': legacy_records,
    }


def build_gradebook_overview(state: dict) -> dict:
    """Build complete gradebook data across all enrolled subjects without fabricating data."""
    templates = ensure_starter_templates(state)
    active_subjects = [s for s in state['subjects'].values() if not s.get('archivedAt')]
    active_subjects.sort(key=lambda s: (s.get('subjectCode') or s.get('subjectName') or '').casefold())

    subject_cards = [calculate_subject_gradebook(state, s['id']) for s in active_subjects]

    # Include unassigned legacy assessments if any exist
    unassigned = [a for a in state['grades'].values() if not a.get('archivedAt') and not a.get('subjectId')]
    if unassigned:
        subject_cards.append(calculate_subject_gradebook(state, ''))

    configured_cards = [c for c in subject_cards if c['configured']]
    unconfigured_cards = [c for c in subject_cards if not c['configured']]
    terms = sorted({c['semester'] for c in subject_cards if c.get('semester')})

    # Only compute an aggregate average if subjects have graded standings on percentage-compatible scales
    graded_standings = [c['currentStanding'] for c in subject_cards if c['currentStanding'] is not None]
    average_standing = round(sum(graded_standings) / len(graded_standings), 2) if graded_standings else None

    return {
        'templates': templates,
        'subjects': subject_cards,
        'configuredCount': len(configured_cards),
        'unconfiguredCount': len(unconfigured_cards),
        'totalAssessments': sum(c['assessmentCount'] for c in subject_cards),
        'averageStanding': average_standing,
        'terms': terms,
        'suggestedCategories': SUGGESTED_CATEGORIES,
    }


def calculate_subject_target(state: dict, data: dict) -> dict:
    """Calculate the required average across remaining ungraded categories for a target grade."""
    subject_id = str(data.get('subjectId') or '').strip()
    if subject_id:
        get_active(state, 'subjects', subject_id)
        summary = calculate_subject_gradebook(state, subject_id)
        earned = _dec(summary['earnedPoints'])
        remaining = _dec(summary['remainingWeight'])
        policy = summary.get('policy', {})
        scale = _resolve_scale(policy)
        bands = scale.get('bands') or policy.get('bands') or []
    else:
        # Backward-compatible standalone manual calculation
        earned = _dec(data.get('earned', 0), 'earned points')
        remaining = _dec(data.get('remaining', 0), 'remaining weight')
        if earned < 0 or earned > 100:
            raise ValueError('Earned points must be between 0 and 100.')
        if remaining <= 0 or remaining > 100:
            raise ValueError('Remaining weight must be between 0.01 and 100.')
        bands = []

    raw_target = str(data.get('target', '') or '').strip()
    if not raw_target:
        raise ValueError('Enter a target grade or percentage.')

    target_pct = None
    matched_label = None
    if bands:
        for b in bands:
            if b['label'].casefold() == raw_target.casefold():
                target_pct = _dec(b['minimum'])
                matched_label = b['label']
                break

    if target_pct is None:
        target_pct = _dec(raw_target, 'target grade')
        if target_pct < Decimal('0') or target_pct > Decimal('100'):
            raise ValueError('Target percentage must be between 0 and 100.')

    if remaining <= Decimal('0'):
        secured = earned >= target_pct
        return {
            'needed': None,
            'achievable': secured,
            'secured': secured,
            'targetPercentage': float(target_pct),
            'earnedPoints': float(earned),
            'remainingWeight': 0.0,
            'message': (
                f'No remaining ungraded category weight. Your final earned total is {float(earned):.2f}% '
                f'({"target met" if secured else "below target"}).'
            ),
            'assumption': 'All 100% of grading category weights already have recorded assessments.',
        }

    needed_dec = ((target_pct - earned) * Decimal('100')) / remaining
    needed = float(_round_dec(needed_dec, 2, 'half_up'))

    if needed <= 0:
        status = 'secured'
        msg = (
            f'Target already secured! Your current {float(earned):.2f} earned points already exceed '
            f'the {float(target_pct):.2f}% target.'
        )
    elif needed > 100:
        status = 'unachievable'
        msg = (
            f'Target is not achievable under current grades: you would need {needed:.2f}% '
            f'across the remaining {float(remaining):g}% weight (maximum possible is 100%).'
        )
    else:
        status = 'achievable'
        target_desc = f'{matched_label} ({float(target_pct):g}%)' if matched_label else f'{float(target_pct):g}%'
        msg = f'Required average across remaining {float(remaining):g}% weight for {target_desc}: {needed:.2f}%.'

    return {
        'needed': needed,
        'status': status,
        'achievable': needed <= 100,
        'secured': needed <= 0,
        'targetPercentage': float(target_pct),
        'earnedPoints': float(earned),
        'remainingWeight': float(remaining),
        'message': msg,
        'assumption': 'Assumes previously graded category averages remain unchanged.',
    }
