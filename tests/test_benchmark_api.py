"""No-key public read-only benchmark endpoints, tenant-scoped telemetry."""
import json

from fastapi.testclient import TestClient

from groundwork.config import Settings
from server.app import ServerConfig, create_app
from server.benchmark import build_suite


def make_client(tmp_path):
    return TestClient(create_app(settings=Settings(demo_step_delay=0),
                                 config=ServerConfig(data_dir=tmp_path, frontend_dir=tmp_path / 'dist')))


def test_public_scorecard_is_readonly_and_exactly_reproducible(tmp_path):
    with make_client(tmp_path) as client:
        response = client.get('/api/benchmark')
        assert response.status_code == 200, response.text
        data = response.json()
        assert data['dataset']['sha256'] == build_suite()['sha256']
        assert data['dataset']['total'] == 48
        assert 'human_reviewed' in data['dataset'] and not data['dataset']['human_reviewed']
        assert len(data['case_rows']) == 48
        assert len(data['systems']) == 3
        assert response.headers['cache-control'] == 'no-store'
        assert client.get('/api/benchmark').json() == data
        assert client.post('/api/benchmark', json={}).status_code == 405
        assert client.get('/api/benchmark?download=not-a-bool').status_code == 422
        export = client.get('/api/benchmark?download=true')
        assert export.status_code == 200
        assert export.json() == data
        assert 'attachment;' in export.headers['content-disposition']
        assert 'secret' not in export.text.lower()


def test_review_template_is_blank_and_no_paid_key_required(tmp_path):
    with make_client(tmp_path) as client:
        result = client.get('/api/benchmark/review-template')
        assert result.status_code == 200
        assert len(result.json()['annotations']) == 48
        assert all(row['semantic_label'] is None for row in result.json()['annotations'])
        assert 'attachment;' in result.headers['content-disposition']


def test_run_metrics_only_visible_in_owner_browser(tmp_path):
    app = create_app(settings=Settings(demo_step_delay=0), config=ServerConfig(data_dir=tmp_path))
    with TestClient(app) as first:
        first.get('/api/health')
        before = first.get('/api/benchmark/runs').json()
        assert before['history_rows_sampled'] == 0
        created = first.post('/api/runs', json={'mode':'demo', 'example_id':'rag-vs-finetuning'})
        assert created.status_code == 202
        with TestClient(app) as stranger:
            assert stranger.get('/api/benchmark/runs').json()['history_rows_sampled'] == 0
            assert stranger.get('/api/benchmark').json()['dataset']['total'] == 48
        result = first.get('/api/benchmark/runs').json()
        assert result['history_rows_sampled'] == 1
        assert result['groups'][0]['runs_seen'] == 1
        assert all(group['cost_usd'] is None for group in result['groups'])
