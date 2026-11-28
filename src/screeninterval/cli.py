import argparse
import json
from pathlib import Path
from .workflow import Session,screening_DEFAULT_INPUT,screening_DEFAULT_CLOCK
from .profile import screening_BASE_CAPACITY
from .projection_reports.service import screening_export_plan


def screening_main(arguments=None):
    screening_command = argparse.ArgumentParser(description='业务单据复演')
    screening_command.add_argument('--source',type=Path,default=screening_DEFAULT_INPUT)
    screening_command.add_argument('--clock',type=Path,default=screening_DEFAULT_CLOCK)
    screening_actions = screening_command.add_subparsers(dest='command',required=True)
    for name in ('evidence','rejections'):
        screening_actions.add_parser(name)
    for name in ('plan','compare','export'):
        screening_task = screening_actions.add_parser(name)
        screening_task.add_argument('--capacity',type=int,default=screening_BASE_CAPACITY)
        screening_task.add_argument('--unavailable',action='append',default=[])
        if name=='export':
            screening_task.add_argument('destination',type=Path)
    screening_detail = screening_actions.add_parser('record')
    screening_detail.add_argument('reference')
    screening_config = screening_command.parse_args(arguments)
    try:
        session = Session(screening_config.source,screening_config.clock)
        if screening_config.command=='evidence':
            report=session.evidence()
        elif screening_config.command=='rejections':
            report=session.rejection_manifest()
        elif screening_config.command=='record':
            report=session.explain(screening_config.reference)
        elif screening_config.command=='plan':
            report=session.document(screening_config.capacity,screening_config.unavailable)
        elif screening_config.command=='compare':
            report=session.difference(screening_config.capacity,screening_config.unavailable)
        else:
            key,plan,_=session.preview(screening_config.capacity,screening_config.unavailable)
            screening_export=screening_export_plan(plan,key)
            screening_config.destination.write_bytes(screening_export.contents)
            report={'sha256':screening_export.sha256,'rows':screening_export.row_count,'file':str(screening_config.destination)}
    except (ValueError,KeyError,OSError) as screening_error:
        screening_command.exit(2,f'{screening_error}\n')
    print(json.dumps(report,ensure_ascii=False,allow_nan=False,indent=2))

if __name__=='__main__':
    screening_main()
