from datetime import date, time
from app.algorithms.core import number

def text(data, key, required=True):
    value = str(data.get(key, '')).strip()
    if (required and not value) or len(value)>160: raise ValueError(f'{key.replace("_"," ").title()} is required and must be under 160 characters.')
    return value

def record(kind, data):
    title = text(data, 'title')
    if kind == 'subjects': return {'title':title}
    if kind == 'schedules':
        day = text(data,'day'); start = text(data,'start'); end = text(data,'end')
        if day not in ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']: raise ValueError('Choose a valid day.')
        time.fromisoformat(start); time.fromisoformat(end)
        if len(start)!=5 or len(end)!=5 or start>=end: raise ValueError('End time must be after start time.')
        return dict(title=title, day=day, start=start, end=end, subject=text(data,'subject',False))
    if kind == 'tasks':
        due = text(data,'due'); date.fromisoformat(due)
        return dict(title=title, due=due, hours=number(data.get('hours',1),.25,1000), importance=number(data.get('importance',3),1,5), cost=number(data.get('cost',0)), subject=text(data,'subject',False), completed=False)
    if kind == 'transactions':
        day = text(data,'date'); date.fromisoformat(day)
        return dict(title=title, amount=number(data.get('amount')), date=day)
    if kind == 'grades': return dict(title=title, score=number(data.get('score'),0,100), weight=number(data.get('weight'),0,100))
    raise ValueError('Unsupported collection.')


def json_object():
    from flask import request, abort
    data = request.get_json(silent=True)
    if not isinstance(data, dict): abort(400, 'Expected a JSON object.')
    return data

class FieldErrors(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__('Please correct the highlighted fields.')

def personal_information(data, account_email):
    import re
    errors = {}
    result = {}
    for field in ('first_name', 'last_name', 'email'):
        value = data.get(field, '')
        if not isinstance(value, str) or not value.strip() or len(value)>160:
            errors[field] = 'This field is required (maximum 160 characters).'
        else:
            result[field] = value.strip()
    email = result.get('email', '')
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        errors['email'] = 'Enter a valid email address.'
    elif account_email and email.casefold()!=account_email.casefold():
        errors['email'] = 'Use your signed-in account email. Change account email through verified account settings.'
    if errors:
        raise FieldErrors(errors)
    result['name'] = result['first_name']+' '+result['last_name']
    return result

def academic_information(data, directory):
    errors = {}
    school = str(data.get('school_id', ''))
    campus = str(data.get('campus_id', ''))
    raw_school_text = str(data.get('school', ''))

    from app.school_directory import resolve_satellite_branch
    res = resolve_satellite_branch(school, raw_school_text)
    if res:
        parent_id, mapped_campus_id = res
        school = parent_id
        if not campus or campus.endswith('-location'):
            campus = mapped_campus_id

    with directory.connect() as db:
        if not school and raw_school_text:
            match = db.execute('''SELECT s.id FROM schools s LEFT JOIN school_aliases a ON a.school_id = s.id
                                  WHERE (s.institution_type NOT LIKE '%Satellite%' OR s.institution_type IS NULL)
                                    AND (s.normalized_name = ? OR a.alias = ?) LIMIT 1''',
                               (raw_school_text.casefold().strip(), raw_school_text.casefold().strip())).fetchone()
            if match:
                school = match['id']

        school_row = db.execute('SELECT * FROM schools WHERE id=?', (school,)).fetchone()
        campus_row = db.execute('SELECT * FROM campuses WHERE id=? AND school_id=?', (campus, school)).fetchone()
    if not school_row:
        errors['school_id'] = 'Select a verified institution from the results.'
    if not campus_row:
        errors['campus_id'] = 'Select a campus belonging to this institution.'
    program=data.get('degree_program','')
    if not isinstance(program,str) or not program.strip() or len(program)>160:
        errors['degree_program']='Enter your degree program (maximum 160 characters).'
    year=str(data.get('year_level',''))
    if year not in ('1','2','3','4','5'):
        errors['year_level']='Select 1st through 5th Year.'
    if errors:
        raise FieldErrors(errors)
    return dict(school_id=school,campus_id=campus,degree_program=program.strip(),year_level=int(year),
                school=school_row['official_name'],campus=campus_row['official_name'],level=year)

def financial_information(data):
    from app.services.finance_service import money
    frequency=data.get('allowance_frequency')
    errors={}
    if frequency not in ('Daily','Weekly','Monthly','No regular allowance'):
        errors['allowance_frequency']='Choose an allowance frequency.'
    try:
        amount=money(data.get('allowance_amount'))
        if (frequency=='No regular allowance' and amount!=0) or (frequency!='No regular allowance' and amount<=0):
            raise ValueError('Use zero for no regular allowance; otherwise enter a positive amount.')
    except (ValueError,TypeError) as exc:
        errors['allowance_amount']=str(exc)
        amount=0
    if errors:
        raise FieldErrors(errors)
    return dict(allowance_cents=amount,allowance_frequency=frequency,currency='PHP')
