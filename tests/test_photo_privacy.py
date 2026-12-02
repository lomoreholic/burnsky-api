"""Exercise actual public routes without importing application startup."""

import ast
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request
import pytest

from modules.photo_privacy import public_photo_case_summary


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def photo_app():
    cases = {
        'private-case-id': {
            'visual_rating': 8,
            'time': '18:30',
            'location': 'PRIVATE_LOCATION',
            'weather_conditions': {'notes': 'PRIVATE_NOTES'},
            'saved_path': 'PRIVATE_FILE_PATH',
            'photo_analysis': {'extra': 'PRIVATE_FEATURE'},
        }
    }
    patterns = {
        'successful_conditions': list(cases.values()),
        'weather_patterns': {'notes': ['PRIVATE_NOTES']},
    }
    names = {'handle_photo_cases', 'analyze_current_conditions'}
    tree = ast.parse((ROOT / 'app.py').read_text(encoding='utf-8'))
    nodes = [node for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name in names]
    assert len(nodes) == len(names)
    for node in nodes:
        node.decorator_list = []
    namespace = dict(
        jsonify=jsonify, request=request, datetime=datetime,
        BURNSKY_PHOTO_CASES=cases,
        public_photo_case_summary=public_photo_case_summary,
        analyze_photo_case_patterns=lambda: patterns,
        get_cached_data=lambda *_: {}, fetch_weather_data=lambda: {},
        is_similar_to_successful_cases=lambda _: (False, 0),
        record_burnsky_photo_case=lambda **_: 'new-private-case',
    )
    exec(compile(ast.Module(body=nodes, type_ignores=[]), 'app.py', 'exec'), namespace)
    app = Flask(__name__)
    app.config['TESTING'] = True
    app.add_url_rule('/api/photo-cases', view_func=namespace['handle_photo_cases'],
                     methods=['GET', 'POST'])
    app.add_url_rule('/api/photo-cases/analyze',
                     view_func=namespace['analyze_current_conditions'])
    return app


@pytest.mark.parametrize('path', ['/api/photo-cases', '/api/photo-cases/analyze'])
def test_public_routes_do_not_publish_case_content(photo_app, path):
    response = photo_app.test_client().get(path)
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    assert 'PRIVATE_' not in text
    assert 'private-case-id' not in text
    result = response.get_json()
    summary = result if path == '/api/photo-cases' else result['successful_patterns']
    assert summary['total_cases'] == 1
    assert summary['successful_cases'] == 1
    assert summary['verification_status'] == 'unverified'
    assert 'cases' not in result
    assert 'patterns' not in result


def test_summary_handles_missing_and_invalid_ratings():
    cases = {str(index): {'visual_rating': value}
             for index, value in enumerate([None, 'invalid', float('nan'),
                                            float('inf'), 99, -1, 6, 7, '8', 10])}
    before = repr(cases)
    assert public_photo_case_summary(cases) == {
        'total_cases': 10, 'successful_cases': 3,
        'rating_threshold': 7, 'verification_status': 'unverified',
    }
    assert repr(cases) == before
    assert public_photo_case_summary({})['total_cases'] == 0


def test_case_submission_still_returns_receipt(photo_app):
    response = photo_app.test_client().post('/api/photo-cases', json={
        'location': 'PRIVATE_LOCATION', 'visual_rating': 8,
    })
    assert response.status_code == 200
    assert response.get_json()['case_id'] == 'new-private-case'
