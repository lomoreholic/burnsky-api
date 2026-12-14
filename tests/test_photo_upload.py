"""Verify the real upload route and analyzer without writing live databases."""

import ast
import base64
from datetime import datetime
import io
import os
from pathlib import Path

from flask import Flask, jsonify, request
import numpy as np
from PIL import Image
import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def upload_app():
    names = {'upload_burnsky_photo', 'allowed_file', 'validate_image_content',
             'analyze_photo_quality', 'analyze_burnsky_colors', 'analyze_cloud_variations',
             'analyze_lighting_quality', 'generate_photo_recommendation',
             'get_data_collection_tips', 'get_ml_improvement_advice'}
    tree = ast.parse((ROOT / 'app.py').read_text(encoding='utf-8'))
    nodes = [node for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name in names]
    assert len(nodes) == len(names)
    for node in nodes:
        node.decorator_list = []
    recorded = []

    def record_case(**case):
        recorded.append(case)
        return 'isolated-case'

    namespace = dict(np=np, Image=Image, io=io, os=os, base64=base64,
                     datetime=datetime, request=request, jsonify=jsonify,
                     print=lambda *_: None,
                     ALLOWED_EXTENSIONS={'jpg', 'jpeg', 'png', 'gif', 'webp'},
                     MAX_FILE_SIZE=16 * 1024 * 1024, AUTO_SAVE_PHOTOS=False,
                     record_burnsky_photo_case=record_case,
                     cross_check_photo_with_prediction=lambda *_: {},
                     get_ml_training_stats=lambda: {'total_cases': 1, 'pending_cases': 1, 'avg_quality': 5})
    exec(compile(ast.Module(body=nodes, type_ignores=[]), 'app.py', 'exec'), namespace)
    app = Flask(__name__)
    app.config['TESTING'] = True
    app.add_url_rule('/api/upload-photo', view_func=namespace['upload_burnsky_photo'], methods=['POST'])
    return app, recorded


@pytest.mark.parametrize('format,name', [('PNG', 'sample.png'), ('JPEG', 'sample.JPG')])
def test_valid_photo_returns_renderable_analysis(upload_app, format, name):
    app, recorded = upload_app
    photo = io.BytesIO()
    Image.new('RGB', (32, 32), (240, 100, 30)).save(photo, format=format)
    photo.seek(0)
    response = app.test_client().post('/api/upload-photo', data={
        'photo': (photo, name), 'visual_rating': '5', 'location': 'Test',
    })
    assert response.status_code == 200
    result = response.get_json()
    assert result['status'] == 'success'
    assert 0 <= result['photo_analysis']['quality_score'] <= 10
    assert 'error' not in result['photo_analysis']
    assert isinstance(result['suggestions']['data_collection_tips'], list)
    assert result['case_id'] == 'isolated-case'
    assert result['saved'] is False
    assert len(recorded) == 1


def test_invalid_image_does_not_record_case(upload_app):
    app, recorded = upload_app
    response = app.test_client().post('/api/upload-photo', data={
        'photo': (io.BytesIO(b'not an image'), 'sample.png'),
    })
    assert response.status_code == 400
    assert response.get_json()['message']
    assert recorded == []


def test_solid_warm_image_is_not_described_as_verified_burning_sky(upload_app):
    app, _ = upload_app
    photo = io.BytesIO()
    Image.new('RGB', (32, 32), (240, 100, 30)).save(photo, format='PNG')
    photo.seek(0)
    response = app.test_client().post('/api/upload-photo', data={
        'photo': (photo, 'warm.png'), 'visual_rating': '9', 'location': 'Test',
    })
    result = response.get_json()
    assert response.status_code == 200
    assert '不代表' in result['photo_analysis']['recommendation']
    assert result['immediate_prediction_update'] is False
    assert result['contributes_to_ml_training'] is False
    assert result['ml_training_info']['will_trigger_retrain'] is False
    advice = ' '.join(result['suggestions']['data_collection_tips'] +
                      result['suggestions']['ml_improvement_advice'])
    assert '準確度將' not in advice
    assert '準確度' not in advice


def test_analysis_failure_does_not_save_a_fabricated_score(upload_app, monkeypatch):
    app, recorded = upload_app
    scope = app.view_functions['upload_burnsky_photo'].__globals__
    monkeypatch.setitem(scope, 'analyze_photo_quality',
                        lambda _: {'quality_score': 5.0, 'error': 'analysis failed'})
    photo = io.BytesIO()
    Image.new('RGB', (32, 32), (240, 100, 30)).save(photo, format='PNG')
    photo.seek(0)
    response = app.test_client().post('/api/upload-photo', data={
        'photo': (photo, 'warm.png'), 'visual_rating': '5', 'location': 'Test',
    })
    assert response.status_code == 422
    assert response.get_json()['status'] == 'error'
    assert recorded == []


def test_standalone_analysis_failure_is_not_reported_as_a_score():
    tree = ast.parse((ROOT / 'app.py').read_text(encoding='utf-8'))
    node = next(node for node in tree.body
                if isinstance(node, ast.FunctionDef) and node.name == 'analyze_photo')
    node.decorator_list = []
    scope = dict(os=os, io=io, Image=Image, request=request, jsonify=jsonify,
                 print=lambda *_: None, MAX_FILE_SIZE=16 * 1024 * 1024,
                 analyze_photo_quality=lambda _: {'quality_score': 5.0, 'error': 'internal'})
    exec(compile(ast.Module(body=[node], type_ignores=[]), 'app.py', 'exec'), scope)
    app = Flask(__name__)
    app.add_url_rule('/api/analyze-photo', view_func=scope['analyze_photo'], methods=['POST'])
    photo = io.BytesIO()
    Image.new('RGB', (32, 32), (240, 100, 30)).save(photo, format='PNG')
    photo.seek(0)
    response = app.test_client().post('/api/analyze-photo', data={'photo': (photo, 'warm.png')})
    assert response.status_code == 422
    assert response.get_json()['success'] is False
    assert 'ai_score' not in response.get_json()
