"""Exercise the public location response without app startup or network access."""
import ast
from datetime import datetime
import logging
from pathlib import Path
from types import SimpleNamespace

from flask import Flask, jsonify, request


def location_response(observations, prediction_type='sunset'):
    source = (Path(__file__).resolve().parents[1] / 'app.py').read_text(encoding='utf-8')
    function = next(node for node in ast.parse(source).body
                    if isinstance(node, ast.FunctionDef) and node.name == 'get_location_recommendations')
    function.decorator_list = []
    module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    monitor = SimpleNamespace(get_current_conditions=lambda **kwargs: {'individual_analyses': observations})
    namespace = {'datetime': datetime, 'request': request, 'jsonify': jsonify,
                 'webcam_monitor': monitor, 'logger': logging.getLogger(__name__)}
    exec(compile(module, 'app.py', 'exec'), namespace)
    app = Flask(__name__)
    with app.test_request_context(f'/api/locations/recommendations?type={prediction_type}'):
        return namespace['get_location_recommendations']().get_json()


def test_missing_or_dark_camera_is_not_an_invented_zero():
    data = location_response({'HK_HK2': {'analysis': {'sunset_potential': {'time_period': 'night',
                                                                            'level': 'too_dark', 'score': 0}}}})
    for location in data['recommendations']:
        assert location['live_observation']['score'] is None
        assert location['recommendation_score'] is None
    lantau = next(item for item in data['recommendations'] if item['id'] == 'lantau')
    assert '長洲' in lantau['webcam_name'] and '非長沙現場' in lantau['webcam_name']
    assert '不保證上游影像' in data['data_freshness']['message']


def test_valid_zero_is_distinct_from_missing_camera_data():
    data = location_response({'HK_HK2': {'analysis': {'sunset_potential': {'time_period': 'day',
                                                                            'level': 'very_poor', 'score': 0}}}})
    harbour = next(item for item in data['recommendations'] if item['id'] == 'victoria-harbour')
    assert harbour['live_observation']['score'] == 0
    assert '不代表拍攝地點實況' in harbour['recommendation_reason']
