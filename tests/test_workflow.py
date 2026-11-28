import csv
from io import StringIO
from fastapi.testclient import TestClient
from screeninterval.api import app
from screeninterval.profile import screening_BASE_CAPACITY


def test_api_runs_full_business_document(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    screening_client=TestClient(app)
    assert screening_client.get('/health').json()['status']=='ok'
    before=screening_client.get('/api/plan').json()['report']
    assert before['summary']['used']>0
    assert before['evidence']['validation']['count']>25
    screening_response=screening_client.post('/api/preview',json={'capacity':0})
    assert screening_response.status_code==200
    after=screening_response.json()['report']
    assert after['summary']['used']==0
    assert screening_response.json()['comparison']['changed']
    screening_first=before['queue'][0]['reference']
    assert screening_client.get('/api/records/'+screening_first).json()['reference']==screening_first
    assert screening_client.get('/api/records/not-found').status_code==404
    screening_rejected=screening_client.get('/api/rejections').json()['rows']
    assert len(screening_rejected)==before['evidence']['source']['rejected']
    screening_csv_result=screening_client.get('/api/export?capacity=0')
    rows=list(csv.DictReader(StringIO(screening_csv_result.content.decode('utf-8-sig'))))
    assert len(rows)==after['summary']['total'] and sum(int(row['units']) for row in rows)==0
    payload={'capacity':0,'unavailable':[],'fingerprint':after['fingerprint'],'operator':'验收复核员',
             'key':'check-end-to-end','expected_revision':0}
    screening_issue=screening_client.post('/api/issue',json=payload)
    assert screening_issue.status_code==201 and screening_issue.json()['revision']==1
    assert screening_client.post('/api/issue',json=payload).status_code==200
    assert screening_client.post('/api/issue',json={**payload,'capacity':screening_BASE_CAPACITY}).status_code==409
    assert screening_client.get('/api/issued/1').json()==screening_issue.json()


def test_diagnostics_and_records_cite_same_training_window(monkeypatch,tmp_path):
    monkeypatch.setenv('DECISION_LOG',str(tmp_path/'decisions.db'))
    screening_client=TestClient(app)
    reference=screening_client.get('/api/plan').json()['report']['queue'][0]['reference']
    screening_detail=screening_client.get('/api/records/'+reference).json()
    assert {row['field'] for row in screening_detail['measurement_bounds']}=={row['field'] for row in screening_detail['signals']}
    horizon=screening_client.get('/api/diagnostics').json()
    assert sum(row['observed'] for row in horizon['residuals']['bands'])>25
    assert len(horizon['area_impact'])==3
    assert horizon['capacity_sensitivity'][0]['capacity']==0
    assert horizon['timeline']['queued']==horizon['outlier_reasons']['items']
