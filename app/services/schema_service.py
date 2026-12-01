"""Non-destructive V1 compatibility. Original keys and schedules remain retained."""
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
COLLECTIONS=('syncOperations','personalEvents','subjects','schedules','classSessions','tasks','projects','taskCategories','accounts','transactions','transactionCategories','budgets','obligations','repayments','receipts','grades','studySessions','savedLocations','commuteRoutes','commuteRecords','commuteSessions','recommendations','userSettings','gradingTemplates','savingsGoals','bills','imports')
TASK_CATEGORIES=['Academic','Personal','Work','Freelance','Financial','Errands','Health & Wellness','Other']
EXPENSE_CATEGORIES=['Food','Transportation','Education','School Projects','Bills','Rent','Groceries','Shopping','Health','Entertainment','Subscriptions','Other']
INCOME_CATEGORIES=['Allowance','Salary','Freelance Income','Scholarship','Gifts','Refunds','Other']
COLORS=['#6654a4','#318573','#b77838','#597fb0','#b65c80','#6d8293','#7b9650','#8b8194']

def slug(name): return name.lower().replace(' & ','-').replace(' ','-')
def cents(value): return int((Decimal(str(value))*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP))
def normalize(raw: dict) -> dict:
    state={name:deepcopy(raw.get(name,{})) for name in COLLECTIONS}
    for i,name in enumerate(TASK_CATEGORIES):
        key=slug(name);state['taskCategories'].setdefault(key,{'id':key,'name':name,'color':COLORS[i],'schemaVersion':2})
    for kind,names in [('expense',EXPENSE_CATEGORIES),('income',INCOME_CATEGORIES)]:
        for name in names:
            key=kind+'-'+slug(name);state['transactionCategories'].setdefault(key,{'id':key,'name':name,'type':kind,'color':'#6654a4','schemaVersion':2})
    for key,item in list(state['subjects'].items()):
        if item.get('schemaVersion')!=2: state['subjects'][key]=dict(item,subjectName=item.get('title','Untitled subject'),subjectCode='',shortName='',color='#6654a4',instructor='',semester='',academicYear='',status='active',schemaVersion=2)
    for key,item in state['schedules'].items():
        if item.get('archivedAt'):continue
        sid='legacy-'+key
        if sid in state['classSessions']: continue
        name=item.get('subject') or item.get('title','Untitled subject')
        matches=[x['id'] for x in state['subjects'].values() if x['subjectName'].casefold()==name.casefold()]
        subject_id=matches[0] if len(matches)==1 else 'legacy-'+key
        state['subjects'].setdefault(subject_id,dict(id=subject_id,subjectName=name,subjectCode='',shortName='',color='#6654a4',instructor='',semester='',academicYear='',status='active',schemaVersion=2))
        state['classSessions'][sid]=dict(id=sid,subjectId=subject_id,dayOfWeek=item['day'],startTime=item['start'],endTime=item['end'],room='',campusLocationId='',sessionType='Lecture',timezone='Asia/Manila',effectiveStartDate='',effectiveEndDate='',schemaVersion=2,legacySource=key)
    for key,item in list(state['tasks'].items()):
        if item.get('schemaVersion')==2: continue
        matches=[x['id'] for x in state['subjects'].values() if x['subjectName'].casefold()==item.get('subject','').casefold()]
        state['tasks'][key]=dict(item,description='',categoryId='academic',subjectId=matches[0] if len(matches)==1 else '',projectId='',priority=int(item.get('importance',3)),status='done' if item.get('completed') else 'todo',startDate='',dueDate=item.get('due',''),estimatedHours=item.get('hours',1),actualHours=0,estimatedCostCents=cents(item.get('cost',0)),progress=100 if item.get('completed') else 0,subtasks=[],dependencies=[],reminders=[],recurrence='',completionHistory=[],schemaVersion=2)
    for key,item in list(state['transactions'].items()):
        if item.get('schemaVersion')==2: continue
        state['accounts'].setdefault('legacy-unassigned',dict(id='legacy-unassigned',name='Legacy expenses · reconcile opening balance',type='cash',openingBalanceCents=0,currency='PHP',schemaVersion=2))
        state['transactions'][key]=dict(item,type='expense',amountCents=cents(item.get('amount',0)),accountId='legacy-unassigned',destinationAccountId='',categoryId='expense-other',merchant='',description=item.get('title',''),schemaVersion=2,legacyUnreconciled=True)
    return state
