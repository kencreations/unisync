"""Download and import the public CHED roster. No downloads occur during onboarding."""
import argparse
import concurrent.futures
import hashlib
import html
import json
import math
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import SQLiteStore
BASE = 'https://heida.ched.gov.ph'
CACHE = Path('data/ched-source')

def clean(value):
    return ' '.join(html.unescape(re.sub('<[^>]+>', ' ', value)).split())

def fetch(url):
    name = hashlib.sha256(url.encode()).hexdigest()+'.html'
    path = CACHE/name
    if path.exists():
        return path.read_text(encoding='utf-8')
    req = urllib.request.Request(url, headers={'User-Agent':'UniSync-Academic-Directory/1.0'})
    with urllib.request.urlopen(req, timeout=40) as response:
        source = response.read().decode('utf-8')
    path.write_text(source, encoding='utf-8')
    return source

def entries(source, url, region):
    body = re.search(r'<tbody[^>]*>(.*?)</tbody>', source, re.S)
    result = []
    if not body:
        return result
    for row in re.findall(r'<tr[^>]*>(.*?)</tr>', body[1], re.S):
        cells = re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)
        if len(cells)<4:
            continue
        spans = re.findall(r'<span[^>]*>(.*?)</span>', cells[0], re.S)
        if len(spans)<2:
            continue
        source_id = clean(spans[1])
        if source_id.upper() == 'CLOSED':
            continue
        name = clean(spans[0])
        stable_id = 'ched-'+source_id if source_id.isdigit() else 'ched-name-'+hashlib.sha256(name.casefold().encode()).hexdigest()[:16]
        result.append(dict(id=stable_id, source_id=source_id, official_name=name,
                           institution_type=clean(cells[1]), region=region,
                           address=clean(cells[3]), source_reference=url))
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--database', default='instance/unisync.sqlite3')
    args=parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    index=fetch(BASE+'/hei-directory')
    regions = sorted(set(re.findall(r'https://heida.ched.gov.ph/hei-directory/(\d+)', index)))
    if not regions:
        regions = sorted(set(re.findall(r'/hei-directory/(\d+)', index)))
    records={}; coverage=[]; conflicts=[]
    for region in regions:
        url=BASE+'/hei-directory/'+region
        source=fetch(url)
        title=re.search(r'Comprehensive list of institutions in\s*(.*?)\.',source,re.S)
        region_name=clean(title[1]) if title else region
        match=re.search(r'([\d,]+)\s+Records Found',source)
        total=int(match[1].replace(',','')) if match else len(entries(source,url,region_name))
        pages=max(1,math.ceil(total/10))
        urls=[url+'?page='+str(page) for page in range(2,pages+1)]
        rows=entries(source,url,region_name)
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            for page_url,page_source in zip(urls,pool.map(fetch,urls)):
                rows.extend(entries(page_source,page_url,region_name))
        unique={}
        for row in rows:
            old=unique.get(row['id']) or records.get(row['id'])
            if old and old['official_name'].casefold()!=row['official_name'].casefold():
                conflicts.append({'identifier':row['source_id'],'names':[old['official_name'],row['official_name']]})
                row['id'] += '-'+hashlib.sha256(row['official_name'].casefold().encode()).hexdigest()[:8]
            unique[row['id']]=row
        coverage.append(dict(region=region_name,reported=total,imported=len(unique)))
        records.update(unique)
        print(region_name, len(unique), '/', total, flush=True)
    retrieved=datetime.now(timezone.utc).isoformat()
    dataset=dict(retrieved_at=retrieved,identifier_conflicts=conflicts,coverage=coverage,schools=list(records.values()),
                 limitations='CHED campus-level institutions remain distinct records. University-system grouping and additional extension campuses require official institutional reconciliation. Not a claim of nationwide completeness.')
    Path('data/schools.json').write_text(json.dumps(dataset,ensure_ascii=False,indent=2),encoding='utf-8')
    store=SQLiteStore(args.database)
    with store.connect() as db:
        for row in records.values():
            db.execute('INSERT INTO schools VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET official_name=excluded.official_name,normalized_name=excluded.normalized_name,institution_type=excluded.institution_type,region=excluded.region,source_reference=excluded.source_reference,retrieved_at=excluded.retrieved_at',
                       (row['id'],row['official_name'],row['official_name'].casefold(),row['institution_type'],row['region'],row['source_reference'],retrieved))
            # This is the CHED-listed institutional location, not an invented "Main Campus".
            db.execute('INSERT INTO campuses VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET official_name=excluded.official_name,source_reference=excluded.source_reference,retrieved_at=excluded.retrieved_at',
                       (row['id']+'-location',row['id'],row['official_name'],'',row['address'],row['source_reference'],retrieved))
            words=re.findall(r'[A-Za-z]+',row['official_name'])
            abbreviation=''.join(w[0] for w in words if w.casefold() not in ('of','the','and','in')).casefold()
            if len(abbreviation)>=2:
                db.execute('INSERT OR IGNORE INTO school_aliases VALUES(?,?)',(row['id'],abbreviation))
    print('Imported',len(records),'official institution records.')

if __name__=='__main__':
    main()
