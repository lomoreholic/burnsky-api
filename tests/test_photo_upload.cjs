const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');
const html = fs.readFileSync(path.join(__dirname, '../templates/index.html'), 'utf8');
const renderer = html.match(/        function displayPhotoAnalysisResult\(result\) \{[\s\S]*?(?=        async function loadPhotoCases\()/)[0];
const fetchMethod = html.match(/            async fetchAPI\(url, options = \{\}\) \{[\s\S]*?(?=            \/\/ 並行載入多個API)/)[0];

test('successful upload renders the actual API suggestions schema', () => {
    const resultDiv = {innerHTML: ''};
    const context = {document: {getElementById: () => resultDiv}};
    vm.createContext(context);
    vm.runInContext(renderer, context);
    context.result = {
        status: 'success', case_id: 'test-case',
        photo_analysis: {quality_score: 5, recommendation: 'Test reference'},
        suggestions: {data_collection_tips: ['Collect context'], ml_improvement_advice: ['More samples needed']},
    };
    vm.runInContext('displayPhotoAnalysisResult(result)', context);
    assert.match(resultDiv.innerHTML, /5\.0\/10/);
    assert.match(resultDiv.innerHTML, /Collect context/);
    assert.doesNotMatch(resultDiv.innerHTML, /undefined/);
});

test('older API responses without suggestions still render', () => {
    const resultDiv = {innerHTML: ''};
    const context = {document: {getElementById: () => resultDiv}};
    vm.createContext(context);
    vm.runInContext(renderer, context);
    context.result = {status: 'success', photo_analysis: {quality_score: 5, recommendation: 'Test'}};
    vm.runInContext('displayPhotoAnalysisResult(result)', context);
    assert.match(resultDiv.innerHTML, /5\.0\/10/);
    assert.doesNotMatch(resultDiv.innerHTML, /undefined/);
});

test('server validation errors preserve their useful message', async () => {
    const context = {
        AbortController, setTimeout, clearTimeout, console: {error() {}},
        fetch: async () => ({ok: false, status: 400, statusText: 'BAD REQUEST',
            json: async () => ({status: 'error', message: 'Unsupported image format'})}),
    };
    vm.createContext(context);
    vm.runInContext(fs.readFileSync(path.join(__dirname, '../static/home_requests.js'), 'utf8'), context);
    vm.runInContext(`const APIUtils = {${fetchMethod}}; globalThis.api = APIUtils;`, context);
    await assert.rejects(context.api.fetchAPI('/api/upload-photo'), /Unsupported image format/);
});
