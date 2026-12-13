const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');

test('homepage does not block rendering on an unused chart library', () => {
    const homepage = fs.readFileSync('templates/index.html', 'utf8');
    assert.doesNotMatch(homepage, /chart\.umd\.js|new Chart\(|loadWarningCharts\(/);
    assert.doesNotMatch(homepage, /id=["'](?:timelineChartCanvas|categoryChartCanvas)["']/);
});

test('the separate dashboard still has its own chart library and charts', () => {
    const dashboard = fs.readFileSync('templates/burnsky_dashboard.html', 'utf8');
    assert.match(dashboard, /chart\.umd\.js/);
    assert.match(dashboard, /new Chart\(/);
});
