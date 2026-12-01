import re
from app.services.finance_service import money
from app.services.v2_store import get_active, now

def parse_receipt(text):
    lines=[x.strip() for x in text.splitlines() if x.strip()]
    candidates=[]
    for line in lines:
        values=re.findall(r'(?:PHP|₱|P)?\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})|[0-9]+\.[0-9]{2})\b',line,re.I)
        for value in values:
            low=line.lower();score=3 if re.search(r'grand total|amount paid|total amount|amount sent|amount transferred',low) else 2 if 'total' in low else 0
            if re.search(r'subtotal|sub total|tax|vat|change|cash tendered|balance|fee',low):score=-1
            candidates.append({'amount':value.replace(',',''),'label':line[:160],'score':score})
    best=sorted(candidates,key=lambda x:x['score'],reverse=True)
    chosen=best[0]['amount'] if best and best[0]['score']>0 else ''
    dates=re.findall(r'\b(20\d{2}-\d{2}-\d{2})\b',text)
    merchant=next((line for line in lines[:5] if not re.search(r'receipt|invoice|transaction|reference',line,re.I)), '')[:160]
    category='expense-food' if re.search(r'restaurant|cafe|coffee|food',text,re.I) else 'expense-transportation' if re.search(r'transport|fare|bus|jeepney',text,re.I) else 'expense-other'
    kind='transfer' if re.search(r'transfer|sent money',text,re.I) else 'expense'
    warnings=['Verify currency, final total, date, account, and type. Nothing has been posted.']
    if not chosen or len([x for x in best if best and x['score']==best[0]['score']])>1:warnings.append('Multiple or unclear amounts: choose the correct final total.')
    if not dates:warnings.append('No unambiguous ISO date found; select the transaction date.')
    return {'merchant':merchant,'amount':chosen,'date':dates[0] if dates else '', 'currency':'PHP','categoryId':category,'type':kind,'candidates':best[:20],'warnings':warnings}

def link_existing(state,receipt_id,transaction_id):
    receipt=get_active(state,'receipts',receipt_id);transaction=get_active(state,'transactions',transaction_id)
    if receipt.get('transactionId') and receipt['transactionId']!=transaction_id:raise ValueError('Receipt is already attached to another transaction.')
    if transaction.get('receiptId') and transaction['receiptId']!=receipt_id:raise ValueError('Transaction already has a receipt.')
    receipt.update(transactionId=transaction_id,status='confirmed',updatedAt=now());transaction.update(receiptId=receipt_id,updatedAt=now())
    return {'id':transaction_id}
