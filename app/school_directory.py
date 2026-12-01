"""Local directory loading and repeatable, source-attributed campus enrichment."""
import json
from pathlib import Path

# Satellite branch school IDs mapped to (canonical_parent_id, campus_id)
SATELLITE_BRANCH_MAP = {
    'ched-04363': ('ched-04071', 'batstateu-alangilan'),
    'ched-04071a': ('ched-04071', 'batstateu-balayan'),
    'ched-name-b6139ec4b90311ae': ('ched-04071', 'batstateu-balayan'),
    'ched-04309': ('ched-04071', 'batstateu-lemery'),
    'ched-04071c': ('ched-04071', 'batstateu-lipa'),
    'ched-name-f38de64ee952e958': ('ched-04071', 'batstateu-lipa'),
    'ched-04071d': ('ched-04071', 'batstateu-lobo'),
    'ched-name-0abfa27120e80d49': ('ched-04071', 'batstateu-lobo'),
    'ched-04517': ('ched-04071', 'batstateu-mabini'),
    'ched-04151': ('ched-04071', 'batstateu-malvar'),
    'ched-04004': ('ched-04071', 'batstateu-nasugbu'),
    'ched-04071f': ('ched-04071', 'batstateu-rosario'),
    'ched-name-f76136c7fae7826b': ('ched-04071', 'batstateu-rosario'),
    'ched-04071g': ('ched-04071', 'batstateu-san-juan'),
    'ched-name-34b795b10a37f264': ('ched-04071', 'batstateu-san-juan'),
}

def resolve_satellite_branch(school_id: str = None, school_name: str = None) -> tuple[str, str] | None:
    """Resolves satellite branch school ID or school name to (parent_school_id, campus_id)."""
    if school_id and school_id in SATELLITE_BRANCH_MAP:
        return SATELLITE_BRANCH_MAP[school_id]

    if school_name and isinstance(school_name, str):
        s_clean = school_name.casefold().strip()
        if any(tok in s_clean for tok in ('batangas state', 'batstateu', 'bsu')):
            if 'alangilan' in s_clean:
                return 'ched-04071', 'batstateu-alangilan'
            if 'pablo borbon' in s_clean or 'main' in s_clean:
                return 'ched-04071', 'batstateu-pablo-borbon'
            if 'lipa' in s_clean:
                return 'ched-04071', 'batstateu-lipa'
            if 'malvar' in s_clean:
                return 'ched-04071', 'batstateu-malvar'
            if 'nasugbu' in s_clean:
                return 'ched-04071', 'batstateu-nasugbu'
            if 'balayan' in s_clean:
                return 'ched-04071', 'batstateu-balayan'
            if 'lemery' in s_clean:
                return 'ched-04071', 'batstateu-lemery'
            if 'rosario' in s_clean:
                return 'ched-04071', 'batstateu-rosario'
            if 'san juan' in s_clean:
                return 'ched-04071', 'batstateu-san-juan'
            if 'lobo' in s_clean:
                return 'ched-04071', 'batstateu-lobo'
            if 'mabini' in s_clean:
                return 'ched-04071', 'batstateu-mabini'
    return None

def load_directory(store, dataset_path=None):
    path = Path(dataset_path) if dataset_path else Path(__file__).resolve().parents[1] / 'data/schools.json'
    if not path.exists():
        return
    dataset = json.loads(path.read_text(encoding='utf-8'))
    with store.connect() as db:
        for row in dataset['schools']:
            db.execute(
                'INSERT INTO schools VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET '
                'official_name=excluded.official_name,normalized_name=excluded.normalized_name,'
                'institution_type=excluded.institution_type,region=excluded.region,'
                'source_reference=excluded.source_reference,retrieved_at=excluded.retrieved_at',
                (row['id'], row['official_name'], row['official_name'].casefold(), row['institution_type'],
                 row['region'], row['source_reference'], dataset['retrieved_at'])
            )
            db.execute(
                'INSERT INTO campuses VALUES(?,?,?,?,?,?,?) ON CONFLICT DO NOTHING',
                (row['id'] + '-location', row['id'], row['official_name'], '', row['address'],
                 row['source_reference'], dataset['retrieved_at'])
            )

        enrichment = path.parent / 'campus-enrichment.json'
        if enrichment.exists():
            for group in json.loads(enrichment.read_text(encoding='utf-8')):
                parent_id = group['school_id']
                if not db.execute('SELECT 1 FROM schools WHERE id=?', (parent_id,)).fetchone():
                    continue

                # Add satellite branch names as aliases for the canonical parent institution
                for branch_id in group.get('branch_school_ids', []):
                    branch_row = db.execute('SELECT official_name FROM schools WHERE id=?', (branch_id,)).fetchone()
                    if branch_row:
                        db.execute('INSERT INTO school_aliases VALUES(?,?) ON CONFLICT DO NOTHING', (parent_id, branch_row['official_name'].casefold()))
                    db.execute('DELETE FROM campuses WHERE id=?', (branch_id + '-location',))

                for campus in group['campuses']:
                    db.execute(
                        'INSERT INTO campuses VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET '
                        'official_name=excluded.official_name,source_reference=excluded.source_reference,'
                        'retrieved_at=excluded.retrieved_at',
                        (campus['id'], parent_id, campus['name'], campus.get('province', ''),
                         campus.get('city', ''), group['source_reference'], group['retrieved_at'])
                    )

                for alias in group.get('aliases', []):
                    db.execute('INSERT INTO school_aliases VALUES(?,?) ON CONFLICT DO NOTHING', (parent_id, alias.casefold()))

                db.execute('DELETE FROM campuses WHERE id=?', (parent_id + '-location',))
