from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from csv import DictReader
from io import StringIO
import pytest
from screeninterval.projection_reports.service import screening_ReceiptStore,screening_export_plan,screening_fingerprint
from screeninterval.projection_reports.contracts import screening_StalePlan,screening_ReplayConflict


def test_delivery_csv_has_exact_count_and_capacity(session):
    key,plan,_=session.preview()
    screening_result=screening_export_plan(plan,key)
    rows=list(DictReader(StringIO(screening_result.contents.decode('utf-8-sig'))))
    assert len(rows)==screening_result.row_count==len(plan.queue)
    assert sum(int(row['units']) for row in rows)==plan.summary()['used']
    assert sha256(screening_result.contents).hexdigest()==screening_result.sha256


def test_issue_is_idempotent_and_versioned(tmp_path):
    store=screening_ReceiptStore(tmp_path/'book.db')
    screening_first,screening_fresh=store.publish('same-key','测试复核员',0,{'slots':9})
    screening_again,screening_replayed=store.publish('same-key','测试复核员',0,{'slots':9})
    assert screening_first==screening_again and screening_fresh and not screening_replayed
    screening_next_row,_=store.publish('different-key','测试复核员',1,{'slots':10})
    assert screening_next_row.revision==2 and screening_next_row.supersedes==screening_first.fingerprint
    assert store.revision(1)==screening_first


def test_changed_input_rejects_old_preview(session):
    # TRAP-54
    before,_,_=session.preview()
    screening_different,_,_=session.preview(0)
    assert before!=screening_different
    assert before==session.preview()[0]
    assert screening_fingerprint({'b':2,'a':1})==screening_fingerprint({'a':1,'b':2})


def test_changed_replay_payload_reports_conflict(tmp_path):
    store=screening_ReceiptStore(tmp_path/'book.db')
    store.publish('same-key','测试复核员',0,{'slots':9})
    with pytest.raises(screening_ReplayConflict):
        store.publish('same-key','测试复核员',1,{'slots':15})
    assert len(store.timeline())==1


def test_concurrent_version_collision_never_double_signs(tmp_path):
    store=screening_ReceiptStore(tmp_path/'book.db')
    def perform(j):
        try:
            return store.publish(f'key-{j}','测试复核员',0,{'candidate':j})[0].revision
        except screening_StalePlan:
            return None
    with ThreadPoolExecutor(max_workers=3) as screening_workers:
        screening_results=list(screening_workers.map(perform,range(3)))
    assert screening_results.count(1)==1
    assert len(store.timeline())==1


def test_sql_parameters_keep_operator_text(tmp_path):
    store=screening_ReceiptStore(tmp_path/'book.db')
    operator="O'Liu / 晚班"
    screening_result,_=store.publish('safe-idempotency',operator,0,{'sheet':'完整'})
    assert screening_result.operator==operator
    assert store.latest().payload=={'sheet':'完整'}


def test_signoff_verification_detects_changed_payload(tmp_path):
    from screeninterval.projection_reports.service import screening_verify_receipt_chain
    store=screening_ReceiptStore(tmp_path/'book.db')
    screening_original,_=store.publish('version-one','测试复核员',0,{'slots':9})
    store.publish('version-two','测试复核员',1,{'slots':10})
    assert screening_verify_receipt_chain(store)['healthy']
    from contextlib import closing
    with closing(store.connect()) as screening_conn:
        screening_conn.execute('UPDATE runbook SET document=? WHERE revision=?',('{"slots":11}',screening_original.revision))
    screening_audit=screening_verify_receipt_chain(store)
    assert not screening_audit['healthy']
    assert screening_audit['violations']==['PAYLOAD_MISMATCH:1']


def test_signed_report_totals_can_be_replayed(session,tmp_path):
    from screeninterval.projection_reports.service import screening_signed_batch_totals,screening_signed_review_queue
    store=screening_ReceiptStore(tmp_path/'book.db')
    screening_signed=session.document()
    screening_entry,_=store.publish('docket-check','测试复核员',0,screening_signed)
    report=screening_signed_batch_totals(store,screening_entry.revision)
    assert report['cleared'] and report['total']==screening_signed['summary']['total']
    assert sum(report['by_area'].values())==screening_signed['summary']['used']
    screening_jobs=screening_signed_review_queue(store,screening_entry.revision)
    assert all(row['state']=='manual' for row in screening_jobs)
    assert len(screening_jobs)==screening_signed['summary']['states']['manual']
    assert screening_signed_batch_totals(store,77) is None
    assert screening_signed_review_queue(store,77) is None
