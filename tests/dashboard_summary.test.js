const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {createController} = require('../static/dashboard_summary.js');

function node(tag) {
    return {tag, textContent:'', children:[], handlers:{},
        appendChild(child){this.children.push(child);},
        replaceChildren(...children){this.children=children;},
        addEventListener(event, handler){this.handlers[event]=handler;}};
}
function harness(fetch) {
    const nodes = {};
    const document = {getElementById:id => nodes[id] ||= node(id), createElement:node,
        createDocumentFragment:() => node('fragment')};
    document.getElementById('dashboardSummaryResult');
    return {nodes, controller:createController(document, fetch)};
}
function text(element) { return element.textContent + ' ' + element.children.map(text).join(' '); }
function report(overrides={}) {
    return {status:'success', data_source:'prediction_history', has_data:true,
        statistics:{total_warnings:1, high_severity:1, medium_severity:0, low_severity:0},
        monthly_data:[{month:12, total_count:1, high_count:1}],
        high_impact_warnings:[{time:'2026-12-13', score:80}],
        insights:{seasonal:'季節', peak_time:'時間', humidity:'濕度', wind:'風向'}, ...overrides};
}
const response = data => ({ok:true, json:async()=>data});

test('comparison is first and legacy dashboard is no longer linked in navigation', () => {
    const html = fs.readFileSync('templates/prediction_history.html', 'utf8');
    assert.ok(html.indexOf('id="verificationSection"') < html.indexOf('id="historyTitle"'));
    assert.match(html, /forecast_verification\.js/);
    assert.doesNotMatch(fs.readFileSync('templates/nav_fragment.html', 'utf8'), /href="\/burnsky-dashboard"/);
});
test('renders real data safely and keeps it on malformed refresh', async()=>{
    let data = report({insights:{seasonal:'<img src=x>', peak_time:'時間', humidity:'濕度', wind:'風向'}});
    const h = harness(async url => response(url.includes('scheduler') ? {status:'active'} : data));
    await h.controller.load();
    assert.match(text(h.nodes.dashboardSummaryResult), /<img src=x>/);
    assert.match(text(h.nodes.dashboardSummaryResult), /12 月/);
    assert.match(h.nodes.schedulerStatus.textContent, /近期有心跳/);
    data = report({monthly_data:[null]});
    await h.controller.load();
    assert.match(text(h.nodes.dashboardSummaryResult), /<img src=x>/);
    assert.match(h.nodes.dashboardSummaryStatus.textContent, /保留上次/);
});
test('empty data and independent monitoring failure are honest', async()=>{
    const h = harness(async url => {
        if (url.includes('scheduler')) throw new Error('offline');
        return response(report({has_data:false, statistics:{total_warnings:0, high_severity:0, medium_severity:0, low_severity:0}, monthly_data:[], high_impact_warnings:[]}));
    });
    await h.controller.load();
    assert.match(text(h.nodes.dashboardSummaryResult), /目前未有/);
    assert.match(h.nodes.schedulerStatus.textContent, /無法讀取/);
});
test('first request failure leaves summary unknown and retry available', async()=>{
    const h = harness(async()=>{throw new Error('offline');});
    await h.controller.load();
    assert.match(h.nodes.dashboardSummaryStatus.textContent, /未能載入/);
    assert.equal(h.nodes.dashboardSummaryResult.children.length, 0);
    assert.equal(h.nodes.dashboardSummaryRefresh.disabled, false);
});
