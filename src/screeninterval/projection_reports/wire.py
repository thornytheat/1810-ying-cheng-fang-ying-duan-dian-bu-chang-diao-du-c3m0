import csv
import io
import json
from hashlib import sha256
from .contracts import screening_Export


def screening_canonical_json(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)


def screening_fingerprint(payload):
    return sha256(screening_canonical_json(payload).encode()).hexdigest()


def screening_cell(value):
    if isinstance(value, str) and value.startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'"+value
    return value


def screening_export_plan(plan, reference):
    screening_buffer = io.StringIO(newline='')
    screening_writer = csv.writer(screening_buffer,lineterminator='\r\n')
    screening_writer.writerow(['reference','area','prediction','lower','upper','revision','state','units','resolution'])
    for screening_entry in plan.queue:
        screening_item = screening_entry.candidate
        screening_writer.writerow([screening_cell(screening_item.reference),screening_cell(screening_item.area),screening_item.prediction,*screening_item.band,screening_item.source_revision,
                         screening_entry.state,screening_entry.units,'|'.join(screening_entry.resolution)])
    screening_contents = screening_buffer.getvalue().encode('utf-8-sig')
    return screening_Export(screening_contents,'screeninterval-'+reference[:12]+'.csv',sha256(screening_contents).hexdigest(),len(plan.queue))
