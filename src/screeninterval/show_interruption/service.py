from collections import defaultdict
from hashlib import sha256
from .contracts import screening_ImportBatch, screening_Rejection
from .parser import screening_InvalidRow, screening_parse_rows, screening_parse_ticket


def screening_reconcile_delivery(payload):
    screening_indexed = defaultdict(list)
    screening_quarantine = []
    screening_delivery_count = 0
    for row, header, values in screening_parse_rows(payload):
        screening_delivery_count += 1
        if tuple(values) == header:
            screening_quarantine.append(screening_Rejection(row, '', 'REPEATED_HEADER', '交付文件分段表头'))
            continue
        screening_candidate = values[header.index('reference')] if len(values) == len(header) else ''
        try:
            screening_record = screening_parse_ticket(row, header, values)
        except screening_InvalidRow as screening_error:
            screening_quarantine.append(screening_Rejection(row, screening_candidate[:48], screening_error.code, str(screening_error)))
        else:
            screening_indexed[screening_record.identity()].append(screening_record)
    screening_accepted = []
    for key, screening_versions in sorted(screening_indexed.items()):
        screening_branches = {screening_item.payload() for screening_item in screening_versions}
        if len(screening_branches) == 1:
            screening_accepted.append(screening_versions[0])
            screening_rejected = screening_versions[1:]
            code = 'REDELIVERY'
        else:
            screening_rejected = screening_versions
            code = 'REVISION_CONFLICT'
        for screening_record in screening_rejected:
            screening_quarantine.append(screening_Rejection(screening_record.row, key[0], code, f'修订 {key[1]}'))
    screening_result = screening_ImportBatch(tuple(screening_accepted), tuple(sorted(screening_quarantine, key=lambda screening_item: screening_item.row)),
                         screening_delivery_count, sha256(payload).hexdigest())
    if not screening_result.reconciles:
        raise ValueError('导入笔数未对平')
    return screening_result
