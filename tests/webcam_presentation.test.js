const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function page() {
    const nodes = {};
    const context = {document: {getElementById(id) { return nodes[id] ||= {innerHTML: '', textContent: ''}; },
        addEventListener() {}}, console};
    vm.createContext(context);
    vm.runInContext(fs.readFileSync('static/webcam_presentation.js', 'utf8'), context);
    const html = fs.readFileSync('templates/webcam_analysis.html', 'utf8');
    const script = html.match(/<script>\s*([\s\S]*?)<\/script>/)[1];
    vm.runInContext(script, context);
    return {context, nodes};
}

function camera(level, score, status = 'success') {
    return {name: '測試', region: '新界', analysis: {level, sunset_potential: score, status}};
}

test('API failure does not display a zero score or update time', () => {
    const {context, nodes} = page();
    assert.equal(context.displayResults({analysis_status: 'error', webcam_data: {}}), false);
    assert.match(nodes['overall-potential'].textContent, /暫未有評分/);
    assert.match(nodes['webcam-container'].innerHTML, /重新載入/);
    assert.doesNotMatch(nodes['webcam-container'].innerHTML, /無燒天|0\.0/);
    assert.equal(nodes['last-update'].textContent, '');
});

test('night and dark observations show images without claiming a score', () => {
    const {context, nodes} = page();
    const cameras = {HK_LFS: camera('night_observation', null, 'not_applicable'),
        HK_WGL: camera('too_dark', null, 'not_applicable')};
    assert.equal(context.displayResults({analysis_status: 'success', webcam_data: cameras}), true);
    assert.match(nodes['overall-potential'].innerHTML, /暫未有可用評分/);
    assert.match(nodes['webcam-container'].innerHTML, /夜間天空觀測，暫不評分/);
    assert.match(nodes['webcam-container'].innerHTML, /圖片過暗，暫不評分/);
    assert.doesNotMatch(nodes['webcam-container'].innerHTML, /無燒天|0\.0/);
});

test('valid zero remains a score and unavailable cameras do not dilute the average', () => {
    const {context, nodes} = page();
    const cameras = {HK_LFS: camera('very_poor', 0), HK_WGL: camera('good', 60),
        HK_TPK: camera('night_observation', null, 'not_applicable')};
    context.displayResults({analysis_status: 'success', webcam_data: cameras});
    assert.match(nodes['overall-potential'].innerHTML, /30\.0/);
    assert.match(nodes['overall-potential'].innerHTML, /2 個可評分位置/);
    assert.match(nodes['webcam-container'].innerHTML, /0\.0/);
    assert.match(nodes['webcam-container'].innerHTML, /暫無資料/);
});

test('malformed and missing scores are not presented as zero', () => {
    const {context} = page();
    for (const score of [null, undefined, '0', NaN, -1, 101]) {
        assert.equal(context.WebcamPresentation.assessment(camera('good', score).analysis).score, null);
    }
});
