from datetime import date, timedelta
from app.algorithms.core import number
from app.services.v2_store import identifier, stamp, get_active, now
from app.services.subject_service import string, iso, color

def save_category(state,data,kind='taskCategories'):
    key=identifier(data.get('id'));name=string(data,'name',True)
    item=dict(name=name,color=color(data.get('color','#6654a4')))
    if kind=='transactionCategories':
        item['type']=data.get('type','expense')
        if item['type'] not in ['expense','income']:raise ValueError('Choose an income or expense category.')
    state[kind][key]=dict(stamp(item,state[kind].get(key)),id=key)
    return {'id':key}

def archive_category(state,data,kind='taskCategories'):
    key=identifier(data.get('id'));category=get_active(state,kind,key)
    target=data.get('replacementId')
    if target==key:raise ValueError('Choose a different replacement category.')
    get_active(state,kind,target)
    if kind=='transactionCategories' and state[kind][target]['type']!=category['type']:raise ValueError('Replacement must have the same category type.')
    for item in state['tasks' if kind=='taskCategories' else 'transactions'].values():
        if item.get('categoryId')==key:item.update(categoryId=target,updatedAt=now())
    category['archivedAt']=now();return {'ok':True}

def save_task(state,data):
    key=identifier(data.get('id'));old=state['tasks'].get(key,{})
    if old:
        data=dict(old,**data)
        if 'estimatedCost' not in data:
            cents=old.get('estimatedCostCents',0)
            data['estimatedCost']=f'{cents//100}.{cents%100:02d}'
    category=data.get('categoryId','personal');get_active(state,'taskCategories',category)
    subject=data.get('subjectId','');project=data.get('projectId','')
    if subject:get_active(state,'subjects',subject)
    if project:get_active(state,'projects',project)
    due=iso(data.get('dueDate'),False);start=iso(data.get('startDate',''))
    if start and start>due:raise ValueError('Task start date must precede its deadline.')
    status=data.get('status','todo')
    if status not in ['todo','doing','blocked','done']:raise ValueError('Choose a valid task status.')
    dependencies=data.get('dependencies',[])
    if not isinstance(dependencies,list) or len(dependencies)>30:raise ValueError('Invalid dependency list.')
    for dep in dependencies:
        get_active(state,'tasks',dep)
        stack=[dep];visited=set()
        while stack:
            current=stack.pop()
            if current==key:raise ValueError('Task dependencies cannot contain a cycle.')
            if current not in visited:visited.add(current);stack.extend(state['tasks'][current].get('dependencies',[]))
    subtasks=data.get('subtasks',[])
    if not isinstance(subtasks,list) or len(subtasks)>50:raise ValueError('Use at most 50 subtasks.')
    subtasks=[{'title':string(x,'title',True),'done':x.get('done') is True} for x in subtasks]
    progress=int(number(data.get('progress',0),0,100))
    if status=='done':progress=100
    recurrence=data.get('recurrence','')
    if recurrence not in ['','weekly','monthly']:raise ValueError('Unsupported recurrence.')
    from app.services.finance_service import money
    history=list(old.get('completionHistory',[]))
    if status=='done' and old.get('status')!='done':history.append(now())
    item=dict(title=string(data,'title',True),description=string(data,'description',limit=4000),categoryId=category,subjectId=subject,projectId=project,priority=int(number(data.get('priority',3),1,5)),status=status,startDate=start,dueDate=due,estimatedHours=number(data.get('estimatedHours',1),.25,1000),actualHours=number(data.get('actualHours',0),0,10000),estimatedCostCents=money(data.get('estimatedCost','0')),progress=progress,subtasks=subtasks,dependencies=list(dict.fromkeys(dependencies)),reminders=[iso(data['reminderDate'],False)] if data.get('reminderDate') else [],recurrence=recurrence,completionHistory=history[-100:],completed=status=='done')
    state['tasks'][key]=dict(stamp(item,old),id=key)
    return {'id':key}

def ranking(task,state,today=None,available_hours=2):
    today=today or date.today();days=(date.fromisoformat(task['dueDate'])-today).days
    remaining=task['estimatedHours']*(1-task.get('progress',0)/100)
    blocked=[x for x in task.get('dependencies',[]) if state['tasks'].get(x,{}).get('status')!='done']
    capacity=max(.25,available_hours)*max(1,days+1)
    score=min(100,round(max(0,40-days*4)+task['priority']*6+min(30,remaining/capacity*20)))
    explanation=f"{days} days to deadline; {remaining:g} hours estimated remaining against {capacity:g} preferred hours."
    if blocked:explanation+=f" Waiting on {len(blocked)} dependencies; unblock these first."
    return {'score':score,'explanation':explanation,'blocked':bool(blocked)}

def recur_task(state,key):
    old=get_active(state,'tasks',key)
    if old['status']!='done' or not old.get('recurrence'):raise ValueError('Complete a recurring task before creating the next occurrence.')
    due=date.fromisoformat(old['dueDate'])
    if old['recurrence']=='weekly':next_date=due+timedelta(days=7)
    else:
        import calendar
        month=due.month%12+1;year=due.year+(due.month==12)
        next_date=date(year,month,min(due.day,calendar.monthrange(year,month)[1]))
    next_id=key[:60]+'-'+next_date.isoformat()
    if next_id not in state['tasks']:
        state['tasks'][next_id]=dict(stamp(dict(old,id=next_id,dueDate=next_date.isoformat(),startDate='',status='todo',completed=False,progress=0,actualHours=0,completionHistory=[],subtasks=[dict(x,done=False) for x in old['subtasks']])),id=next_id)
    return {'id':next_id}
