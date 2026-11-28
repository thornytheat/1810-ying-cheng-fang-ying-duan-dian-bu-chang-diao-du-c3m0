from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3
from .contracts import screening_Receipt, screening_ReplayConflict, screening_StalePlan
from .wire import screening_canonical_json, screening_fingerprint, screening_export_plan


class screening_ReceiptStore:
    def __init__(self,path):
        self.path = str(path)
        with closing(self.connect()) as connection:
            connection.execute('''CREATE TABLE IF NOT EXISTS runbook(
                revision INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL,
                operator TEXT NOT NULL, issued_at TEXT NOT NULL, document TEXT NOT NULL, supersedes TEXT)''')

    def connect(self):
        connection = sqlite3.connect(self.path,timeout=12,isolation_level=None)
        connection.row_factory = sqlite3.Row
        return connection

    @staticmethod
    def hydrate(row):
        if row is None:
            return None
        return screening_Receipt(row['revision'],row['fingerprint'],row['operator'],row['issued_at'],
                       json.loads(row['document']),row['supersedes'])

    def latest(self):
        with closing(self.connect()) as connection:
            return self.hydrate(connection.execute('SELECT * FROM runbook ORDER BY revision DESC LIMIT 1').fetchone())

    def revision(self, number):
        with closing(self.connect()) as connection:
            return self.hydrate(connection.execute('SELECT * FROM runbook WHERE revision=?',(number,)).fetchone())

    def timeline(self):
        with closing(self.connect()) as connection:
            return [dict(row) for row in connection.execute(
                'SELECT revision, fingerprint,operator,issued_at,supersedes FROM runbook ORDER BY revision DESC')]

    def publish(self,key,operator,expected,content):
        operator = operator.strip()
        if not 4 <= len(key) <= 96 or not 1 <= len(operator) <= 64:
            raise ValueError('签发人或重放标识格式错误')
        identity = screening_fingerprint(content)
        with closing(self.connect()) as connection, connection:
            connection.execute('BEGIN IMMEDIATE')
            existing = self.hydrate(connection.execute('SELECT * FROM runbook WHERE key=?',(key,)).fetchone())
            if existing:
                if existing.fingerprint != identity or existing.operator != operator:
                    raise screening_ReplayConflict('重放标识已绑定其他内容')
                return existing, False
            current = self.hydrate(connection.execute('SELECT * FROM runbook ORDER BY revision DESC LIMIT 1').fetchone())
            version = current.revision if current else 0
            if expected != version:
                raise screening_StalePlan(f'当前签发版本为 {version}')
            issued = datetime.now(timezone.utc).isoformat()
            supersedes = current.fingerprint if current else None
            receipt = screening_Receipt(version+1,identity,operator,issued,content,supersedes)
            connection.execute('INSERT INTO runbook VALUES (?,?,?,?,?,?,?)',
                               (receipt.revision,key,identity,operator,issued,screening_canonical_json(content),supersedes))
            return receipt, True


def screening_verify_receipt_chain(store):
    screening_index = list(reversed(store.timeline()))
    screening_previous = None
    screening_issues = []
    for screening_counter, screening_descriptor in enumerate(screening_index,1):
        row = store.revision(screening_descriptor['revision'])
        if row.revision!=screening_counter:
            screening_issues.append(f'REVISION_GAP:{row.revision}')
        if row.supersedes!=screening_previous:
            screening_issues.append(f'SUPERSEDES_MISMATCH:{row.revision}')
        if row.fingerprint!=screening_fingerprint(row.payload):
            screening_issues.append(f'PAYLOAD_MISMATCH:{row.revision}')
        screening_previous = row.fingerprint
    return {'healthy':len(screening_issues)==0,'versions':len(screening_index),'last':screening_previous,'violations':screening_issues}


def screening_signed_batch_totals(store,revision):
    from collections import defaultdict
    row = store.revision(revision)
    if row is None:
        return None
    if not {'queue','summary'} <= row.payload.keys():
        raise ValueError('签发回执没有方案清单')
    screening_numbers = defaultdict(int)
    screening_state_count = defaultdict(int)
    screening_references = set()
    for screening_item in row.payload['queue']:
        if screening_item['reference'] in screening_references:
            raise ValueError('签发快照含同号单据')
        screening_references.add(screening_item['reference'])
        screening_numbers[screening_item['area']] += screening_item['units']
        screening_state_count[screening_item['state']] += 1
    source = row.payload['summary']
    screening_cons = source['used']==sum(screening_numbers.values()) and len(screening_references)==source['total']
    return {'revision':revision,'fingerprint':row.fingerprint,'cleared':screening_cons,
            'by_area':dict(screening_numbers),'states':dict(screening_state_count),'total':len(screening_references),
            'capacity':source['capacity'],'remaining':source['remaining']}


def screening_signed_review_queue(store,revision):
    screening_signed = store.revision(revision)
    if screening_signed is None:
        return None
    return sorted((screening_entry for screening_entry in screening_signed.payload['queue'] if screening_entry['state']=='manual'),
                  key=lambda screening_item:(screening_item['deadline'],screening_item['area'],screening_item['reference']))
