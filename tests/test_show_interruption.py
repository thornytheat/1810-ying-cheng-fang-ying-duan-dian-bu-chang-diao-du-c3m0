from io import StringIO
import csv
import pytest
from screeninterval.workflow import screening_DEFAULT_INPUT
from screeninterval.show_interruption.service import screening_reconcile_delivery
from screeninterval.show_interruption.parser import number,screening_timestamp,screening_InvalidRow


def test_delivery_conservation():
    screening_result = screening_reconcile_delivery(screening_DEFAULT_INPUT.read_bytes())
    assert screening_result.reconciles
    assert screening_result.delivery_count > 220
    assert len(screening_result.digest) == 64
    assert len({screening_entry.identity() for screening_entry in screening_result.rows}) == len(screening_result.rows)


def test_revision_collision_quarantines_both():
    # TRAP-14
    screening_batch = screening_reconcile_delivery(screening_DEFAULT_INPUT.read_bytes())
    screening_conflicts = [row for row in screening_batch.rejected if row.reason=='REVISION_CONFLICT']
    assert len(screening_conflicts)==2
    assert screening_conflicts[0].reference==screening_conflicts[1].reference
    assert all(screening_entry.reference!=screening_conflicts[0].reference for screening_entry in screening_batch.rows)


def test_duplicate_is_not_a_conflict():
    screening_batch = screening_reconcile_delivery(screening_DEFAULT_INPUT.read_bytes())
    screening_duplicate = next(row for row in screening_batch.rejected if row.reason=='REDELIVERY')
    screening_winning = [row for row in screening_batch.rows if row.reference==screening_duplicate.reference]
    assert len(screening_winning)==1 and screening_winning[0].row<screening_duplicate.row


def test_flexible_number_with_strict_groups():
    assert number('１,２３０.５','reading')==1230.5
    with pytest.raises(screening_InvalidRow,match='reading'):
        number('1,2','reading')
    with pytest.raises(screening_InvalidRow) as screening_error:
        number('NaN','outcome')
    assert screening_error.value.code=='NONFINITE_READING'


def test_explicit_offset_and_clock_order():
    assert screening_timestamp('2025-04-08T08:00+08:00','received')==screening_timestamp('2025-04-08T00:00Z','received')
    with pytest.raises(screening_InvalidRow) as screening_error:
        screening_timestamp('2025-04-08T08:00','received')
    assert screening_error.value.code=='BAD_TIMESTAMP'


def test_empty_schema_is_a_delivery_error():
    with pytest.raises(ValueError,match='列缺失'):
        screening_reconcile_delivery(b'unknown\n')


def test_reordered_header_preserves_payloads():
    source=list(csv.reader(StringIO(screening_DEFAULT_INPUT.read_text(encoding='utf-8-sig'))))[:9]
    screening_stream=StringIO(newline='')
    csv.writer(screening_stream).writerows([screening_entry[::-1] for screening_entry in source])
    screening_reversed_batch=screening_reconcile_delivery(screening_stream.getvalue().encode())
    screening_compare=StringIO(newline='')
    csv.writer(screening_compare).writerows(source)
    screening_original=screening_reconcile_delivery(screening_compare.getvalue().encode())
    assert [screening_entry.payload() for screening_entry in screening_reversed_batch.rows]==[screening_entry.payload() for screening_entry in screening_original.rows]


def test_utf8_bom_repeated_header_has_own_reason():
    screening_delivery = screening_reconcile_delivery(screening_DEFAULT_INPUT.read_bytes())
    screening_repeated = [screening_entry for screening_entry in screening_delivery.rejected if screening_entry.reason=='REPEATED_HEADER']
    assert len(screening_repeated)==1
    assert screening_repeated[0].row==screening_delivery.delivery_count+1
    assert screening_repeated[0].reference==''


def test_legacy_export_is_readable():
    screening_original = screening_DEFAULT_INPUT.read_text(encoding='utf-8-sig')
    expected = screening_reconcile_delivery(screening_original.encode('utf-8'))
    screening_legacy = screening_reconcile_delivery(screening_original.encode('gb18030'))
    assert screening_legacy.rows==expected.rows
    assert screening_legacy.rejected==expected.rejected
    assert screening_legacy.digest!=expected.digest


def test_event_receipt_protection():
    with screening_DEFAULT_INPUT.open(encoding='utf-8-sig',newline='') as source:
        screening_cols,screening_entry = [next(screening_feed) for screening_feed in [csv.reader(source),csv.reader(source)]]
    screening_entry[3]='2020-04-08T00:00Z'
    screening_output=StringIO(newline='')
    csv.writer(screening_output).writerows([screening_cols,screening_entry])
    screening_result=screening_reconcile_delivery(screening_output.getvalue().encode())
    assert screening_result.rejected[0].reason=='RECEIVED_BEFORE_EVENT'
    assert screening_result.reconciles and not screening_result.rows
