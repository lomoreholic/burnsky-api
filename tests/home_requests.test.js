const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function requester(fetch) {
    const context = {fetch, AbortController, setTimeout, clearTimeout};
    vm.createContext(context);
    vm.runInContext(fs.readFileSync('static/home_requests.js', 'utf8'), context);
    return context.BurnSkyRequests;
}
function response(status, data) {
    return {ok:status >= 200 && status < 300, status, statusText:'error', json:async()=>data};
}

test('a transient gateway error is retried once for a read', async()=>{
    let calls=0;
    const api=requester(async()=>++calls === 1 ? response(503, {}) : response(200, {value:42}));
    assert.equal((await api.fetchJSON('/predict', {retryDelayMs:0})).value, 42);
    assert.equal(calls,2);
});

test('network failures retry only once', async()=>{
    let calls=0;
    const api=requester(async()=>{calls++; throw new TypeError('Failed to fetch');});
    await assert.rejects(api.fetchJSON('/predict', {retryDelayMs:0}), /Failed to fetch/);
    assert.equal(calls,2);
});

test('uploads and validation errors are never retried', async()=>{
    let calls=0;
    const upload=requester(async()=>{calls++; return response(503, {});});
    await assert.rejects(upload.fetchJSON('/api/upload-photo', {method:'POST', retryDelayMs:0}));
    assert.equal(calls,1);
    calls=0;
    const prediction=requester(async()=>{calls++; return response(503,
        {error:'insufficient_prediction_data', message:'缺少必要資料'});});
    await assert.rejects(prediction.fetchJSON('/predict', {retryDelayMs:0}), error=>error.predictionReason === '缺少必要資料');
    assert.equal(calls,1);
});

test('timeouts do not automatically duplicate a potentially still-running request', async()=>{
    let calls=0;
    const api=requester(async (_url, options)=>{
        calls++;
        return new Promise((_resolve, reject)=>options.signal.addEventListener('abort', ()=>{
            const error=new Error('timeout'); error.name='AbortError'; reject(error);
        }));
    });
    await assert.rejects(api.fetchJSON('/predict', {timeoutMs:1, retryDelayMs:0}), /timeout/);
    assert.equal(calls,1);
});
