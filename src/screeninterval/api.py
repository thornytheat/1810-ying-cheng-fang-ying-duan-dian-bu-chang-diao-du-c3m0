from functools import lru_cache
from pathlib import Path
import os
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .workflow import Session,screening_DEFAULT_INPUT,screening_DEFAULT_CLOCK
from .profile import screening_TITLE,screening_ROLE,screening_DOCUMENT,screening_OUTCOME,screening_UNIT,screening_ACTION,screening_HOLD,screening_BASE_CAPACITY,screening_CAPACITY_LABEL,screening_AREA_NAMES,screening_BRIEF
from .projection_reports.service import screening_ReceiptStore, screening_export_plan, screening_verify_receipt_chain, screening_signed_batch_totals, screening_signed_review_queue
from .projection_reports.contracts import screening_ReplayConflict, screening_StalePlan

app = FastAPI(title=screening_TITLE,description=screening_BRIEF,version='1.0.0')
screening_WEB = Path(__file__).with_name('web')
app.mount('/assets',StaticFiles(directory=screening_WEB),name='assets')

class screening_Scenario(BaseModel):
    capacity: int = Field(default=screening_BASE_CAPACITY, strict=True, ge=0, le=5000)
    unavailable: list[str] = Field(default_factory=list, max_length=3)

class screening_Issue(screening_Scenario):
    fingerprint: str = Field(min_length=64,max_length=64)
    key: str = Field(min_length=4,max_length=96)
    operator: str = Field(min_length=1,max_length=64)
    expected_revision: int = Field(ge=0)

@lru_cache(maxsize=3)
def screening_from_disk(source,clock,source_mtime,clock_mtime):
    return Session(source,clock)


def current():
    try:
        source = Path(os.environ.get('BATCH_SOURCE',screening_DEFAULT_INPUT))
        clock = Path(os.environ.get('BATCH_CLOCK',screening_DEFAULT_CLOCK))
        return screening_from_disk(source,clock,source.stat().st_mtime_ns,clock.stat().st_mtime_ns)
    except (OSError,ValueError) as screening_error:
        raise HTTPException(status_code=422,detail=str(screening_error)) from screening_error


def screening_storage():
    screening_destination = Path(os.environ.get('DECISION_LOG','state/receipts.db'))
    screening_destination.parent.mkdir(parents=True,exist_ok=True)
    return screening_ReceiptStore(screening_destination)


def screening_preview(session,scenario):
    try:
        return session.document(scenario.capacity,scenario.unavailable)
    except ValueError as screening_error:
        raise HTTPException(status_code=422,detail=str(screening_error)) from screening_error

@app.get('/',response_class=HTMLResponse,include_in_schema=False)
def screening_workbench():
    return (screening_WEB/'index.html').read_text(encoding='utf-8')

@app.get('/health')
def screening_health():
    return {'status':'ok','project':'screeninterval'}

@app.get('/api/catalog')
def screening_catalog():
    return {'title':screening_TITLE,'role':screening_ROLE,'document':screening_DOCUMENT,'outcome':screening_OUTCOME,'unit':screening_UNIT,'action':screening_ACTION,
            'hold':screening_HOLD,'capacity':screening_BASE_CAPACITY,'capacity_label':screening_CAPACITY_LABEL,'areas':screening_AREA_NAMES,'brief':screening_BRIEF}

@app.get('/api/plan')
def screening_active_plan():
    report = current().document()
    screening_latest = screening_storage().latest()
    return {'report':report,'revision':screening_latest.revision if screening_latest else 0}

@app.post('/api/preview')
def scenario(request:screening_Scenario):
    session = current()
    return {'report':screening_preview(session,request),'comparison':session.difference(request.capacity,request.unavailable)}

@app.get('/api/records/{reference}')
def screening_record(reference:str):
    try:
        return current().explain(reference)
    except KeyError as screening_error:
        raise HTTPException(status_code=404,detail='本批没有该单据') from screening_error

@app.get('/api/evidence')
def screening_evidence():
    return current().evidence()

@app.get('/api/diagnostics')
def screening_diagnostics():
    return current().diagnostics()

@app.get('/api/rejections')
def screening_rejections():
    return {'rows':current().rejection_manifest()}

@app.get('/api/export')
def screening_file_export(capacity:Annotated[int,Query(ge=0,le=5000)]=screening_BASE_CAPACITY,
                unavailable:Annotated[list[str] | None,Query()]=None):
    try:
        key,plan,_ = current().preview(capacity,unavailable or ())
    except ValueError as screening_error:
        raise HTTPException(status_code=422,detail=str(screening_error)) from screening_error
    screening_file = screening_export_plan(plan,key)
    return Response(screening_file.contents,media_type='text/csv; charset=utf-8',headers={
        'Content-Disposition':f'attachment; filename="{screening_file.filename}"','X-Content-SHA256':screening_file.sha256})

@app.post('/api/issue')
def screening_issue(request:screening_Issue):
    report = screening_preview(current(),request)
    if report['fingerprint']!=request.fingerprint:
        raise HTTPException(status_code=409,detail='预览已变更，请重算后签发')
    try:
        screening_entry,screening_created = screening_storage().publish(request.key,request.operator,request.expected_revision,report)
    except (screening_StalePlan,screening_ReplayConflict) as screening_error:
        raise HTTPException(status_code=409,detail=str(screening_error)) from screening_error
    except ValueError as screening_error:
        raise HTTPException(status_code=422,detail=str(screening_error)) from screening_error
    return JSONResponse(screening_entry.public(),status_code=201 if screening_created else 200)

@app.get('/api/issued')
def screening_signed_index():
    screening_book = screening_storage()
    return {'history':screening_book.timeline(),'integrity':screening_verify_receipt_chain(screening_book)}

@app.get('/api/issued/{revision}/review')
def screening_signed_review(revision:int):
    screening_tasks=screening_signed_review_queue(screening_storage(),revision)
    if screening_tasks is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return {'review':screening_tasks}

@app.get('/api/issued/{revision}/totals')
def screening_signed_totals(revision:int):
    screening_result=screening_signed_batch_totals(screening_storage(),revision)
    if screening_result is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return screening_result

@app.get('/api/issued/{revision}')
def screening_signed_revision(revision:int):
    screening_result=screening_storage().revision(revision)
    if screening_result is None:
        raise HTTPException(status_code=404,detail='签发版本不存在')
    return screening_result.public()
