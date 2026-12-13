(function (root) {
    'use strict';

    function assessment(analysis) {
        const data = analysis || {};
        if (data.time_period === 'night' || data.level === 'night_observation') {
            return {score: null, label: '夜間天空觀測，暫不評分'};
        }
        if (data.level === 'too_dark') return {score: null, label: '圖片過暗，暫不評分'};
        if (data.level === 'outdated_image') return {score: null, label: '圖片未更新，暫不評分'};
        if (data.status !== 'success' || !Number.isFinite(data.sunset_potential)
            || data.sunset_potential < 0 || data.sunset_potential > 100) {
            return {score: null, label: '暫未有分析結果'};
        }
        return {score: data.sunset_potential, label: null};
    }

    function summary(data) {
        const cameras = Object.values(data?.webcam_data || {});
        if (data?.analysis_status !== 'success' || cameras.length === 0) {
            return {available: false, score: null, count: cameras.length};
        }
        const scores = cameras.map(camera => assessment(camera.analysis).score).filter(score => score !== null);
        return {available: true, count: cameras.length, scored: scores.length,
            score: scores.length ? scores.reduce((sum, score) => sum + score, 0) / scores.length : null};
    }

    root.WebcamPresentation = {assessment, summary};
})(typeof globalThis !== 'undefined' ? globalThis : this);
