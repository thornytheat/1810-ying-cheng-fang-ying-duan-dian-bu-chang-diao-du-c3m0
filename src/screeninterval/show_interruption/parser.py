import csv
import io
import math
import unicodedata
from datetime import datetime, timezone
from .contracts import screening_Record
from ..profile import screening_FIELDS, screening_AREA_NAMES, screening_CLASSIFICATION

screening_BASE_COLUMNS = ('reference', 'area', 'happened', 'received', 'revision', 'resolved', 'outcome', 'censored')
screening_SCHEMA = screening_BASE_COLUMNS + tuple(field[0] for field in screening_FIELDS)

class screening_InvalidRow(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def screening_timestamp(value, field):
    try:
        screening_result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        if screening_result.utcoffset() is None:
            raise ValueError('offset missing')
    except ValueError as screening_error:
        raise screening_InvalidRow('BAD_TIMESTAMP', field) from screening_error
    return screening_result.astimezone(timezone.utc)


def number(value, field):
    screening_normalized = unicodedata.normalize('NFKC', value).strip()
    if ',' in screening_normalized:
        screening_groups = screening_normalized.partition('.')[0].split(',')
        if not (1 <= len(screening_groups[0].lstrip('-+')) <= 3 and all(len(g) == 3 for g in screening_groups[1:])):
            raise screening_InvalidRow('BAD_NUMBER', field)
    try:
        screening_result = float(screening_normalized.replace(',', ''))
    except ValueError as screening_error:
        raise screening_InvalidRow('BAD_NUMBER', field) from screening_error
    if not math.isfinite(screening_result):
        raise screening_InvalidRow('NONFINITE_READING', field)
    return screening_result


def screening_decode(payload):
    for screening_encoding in ('utf-8-sig', 'gb18030'):
        try:
            return payload.decode(screening_encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError('无法读取交付文件编码')


def screening_parse_rows(payload):
    rows = csv.reader(io.StringIO(screening_decode(payload), newline=''), strict=True)
    try:
        header = tuple(next(rows, ()))
        if len(set(header)) != len(header) or set(header) != set(screening_SCHEMA):
            raise ValueError('交付文件列缺失、重复或未知')
        for row, values in enumerate(rows, 2):
            yield row, header, values
    except csv.Error as screening_error:
        raise ValueError(f'CSV 格式错误，物理行 {rows.line_num}') from screening_error


def screening_parse_ticket(row, header, values):
    if len(values) != len(header):
        raise screening_InvalidRow('COLUMN_COUNT', str(len(values)))
    raw = dict(zip(header, values, strict=True))
    reference = raw['reference'].strip()
    if not reference or len(reference) > 48 or not all(c.isascii() and (c.isalnum() or c in '_-') for c in reference):
        raise screening_InvalidRow('BAD_REFERENCE', reference[:48])
    area = raw['area'].strip()
    if area not in screening_AREA_NAMES:
        raise screening_InvalidRow('UNKNOWN_AREA', area)
    screening_happened = screening_timestamp(raw['happened'], 'happened')
    screening_received = screening_timestamp(raw['received'], 'received')
    if screening_received < screening_happened:
        raise screening_InvalidRow('RECEIVED_BEFORE_EVENT', reference)
    screening_rev = raw['revision'].strip()
    if not screening_rev.isascii() or not screening_rev.isdecimal() or not 1 <= int(screening_rev) <= 9999:
        raise screening_InvalidRow('BAD_REVISION', reference)
    screening_resolved = screening_timestamp(raw['resolved'], 'resolved') if raw['resolved'].strip() else None
    screening_outcome = number(raw['outcome'], 'outcome') if raw['outcome'].strip() else None
    if screening_resolved is not None and screening_resolved < screening_happened:
        raise screening_InvalidRow('OUTCOME_BEFORE_EVENT', reference)
    if (screening_resolved is None) != (screening_outcome is None):
        raise screening_InvalidRow('UNPAIRED_OUTCOME', reference)
    if raw['censored'] not in ('0', '1') or (raw['censored'] == '1' and (screening_CLASSIFICATION or screening_outcome is None)):
        raise screening_InvalidRow('BAD_CENSORING', reference)
    if screening_outcome is not None and (screening_outcome < 0 or (screening_CLASSIFICATION and screening_outcome not in (0., 1.))):
        raise screening_InvalidRow('OUTCOME_RANGE', reference)
    readings = screening_parse_readings(raw)
    return screening_Record(reference, area, screening_happened, screening_received, int(screening_rev), screening_resolved, screening_outcome, readings, row, raw['censored']=='1')


def screening_parse_readings(raw):
    screening_buffer_loss = number(raw['buffer_loss'], 'buffer_loss')
    if not 0 <= screening_buffer_loss <= 256:
        raise screening_InvalidRow("READING_RANGE", '缓冲缺口')
    screening_projection_age = number(raw['projection_age'], 'projection_age')
    if not 0 <= screening_projection_age <= 134:
        raise screening_InvalidRow("READING_RANGE", '放映机连开小时')
    screening_reboots = number(raw['reboots'], 'reboots')
    if not 0 <= screening_reboots <= 130:
        raise screening_InvalidRow("READING_RANGE", '重启次数')
    screening_audio_delay = number(raw['audio_delay'], 'audio_delay')
    if not 0 <= screening_audio_delay <= 152:
        raise screening_InvalidRow("READING_RANGE", '声画偏移档')
    return screening_buffer_loss, screening_projection_age, screening_reboots, screening_audio_delay
