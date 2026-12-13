(function (root) {
    'use strict';

    function createController(document, fetch) {
        const el = id => document.getElementById(id);
        let busy = false;
        let loaded = false;
        function add(parent, tag, value) {
            const node = document.createElement(tag);
            node.textContent = String(value ?? '未提供');
            parent.appendChild(node);
            return node;
        }
        function render(data) {
            const parent = document.createDocumentFragment();
            const stats = data.statistics;
            add(parent, 'p', `全部已保存：${stats.total_warnings} 次；高分 ${stats.high_severity} 次、中分 ${stats.medium_severity} 次、低分 ${stats.low_severity} 次。`);
            if (!data.has_data) {
                add(parent, 'p', '目前未有已保存的模型預測紀錄。');
                el('dashboardSummaryResult').replaceChildren(parent);
                return;
            }
            add(parent, 'h3', '最近 12 個月');
            const list = add(parent, 'ul', '');
            data.monthly_data.forEach(month => add(list, 'li', `${month.month} 月：${month.total_count} 次，高分 ${month.high_count} 次`));
            add(parent, 'h3', '近期高分模型紀錄');
            if (!data.high_impact_warnings.length) add(parent, 'p', '暫無高分紀錄。');
            data.high_impact_warnings.forEach(record => add(parent, 'p', `${record.time}（香港時間・保存時間）：${record.score}/100`));
            add(parent, 'h3', '歷史資料摘要');
            ['seasonal', 'peak_time', 'humidity', 'wind'].forEach(key => add(parent, 'p', data.insights[key]));
            el('dashboardSummaryResult').replaceChildren(parent);
        }
        async function scheduler() {
            try {
                const response = await fetch('/api/scheduler-health', {signal: AbortSignal.timeout(20000)});
                const data = await response.json();
                if (!response.ok) throw new Error('unavailable');
                const labels = {active:'近期有心跳', stale:'心跳已過期', disabled:'已停用', unknown:'尚無心跳紀錄', unavailable:'暫時無法查詢'};
                const state = labels[data.status] || labels.unavailable;
                const when = data.last_run ? new Date(data.last_run).toLocaleString('zh-HK', {timeZone:'Asia/Hong_Kong', hour12:false}) : '尚無紀錄';
                el('schedulerStatus').textContent = `排程：${state}；上次完成：${when}（香港時間）；保存 ${data.last_saved ?? '未知'} 筆，失敗 ${data.last_failed ?? '未知'} 筆。心跳不保證服務持續運行。`;
            } catch (error) {
                el('schedulerStatus').textContent = '暫時無法讀取排程狀態。';
            }
        }
        async function load() {
            if (busy) return;
            busy = true;
            el('dashboardSummaryRefresh').disabled = true;
            el('dashboardSummaryStatus').textContent = '正在載入歷史摘要。';
            const monitoring = scheduler();
            try {
                const response = await fetch('/api/burnsky-dashboard-data', {signal: AbortSignal.timeout(20000)});
                const data = await response.json();
                if (!response.ok || data.status !== 'success' || data.data_source !== 'prediction_history' ||
                    !['total_warnings', 'high_severity', 'medium_severity', 'low_severity'].every(key => Number.isFinite(data.statistics?.[key])) ||
                    typeof data.has_data !== 'boolean' || !Array.isArray(data.monthly_data) ||
                    !data.monthly_data.every(month => month && Number.isInteger(month.month) && month.month >= 1 && month.month <= 12 && Number.isFinite(month.total_count) && Number.isFinite(month.high_count)) ||
                    !Array.isArray(data.high_impact_warnings) || !data.high_impact_warnings.every(record => record && typeof record.time === 'string' && Number.isFinite(record.score)) ||
                    !data.insights || !['seasonal', 'peak_time', 'humidity', 'wind'].every(key => typeof data.insights[key] === 'string')) throw new Error('invalid');
                render(data);
                loaded = true;
                el('dashboardSummaryStatus').textContent = '已載入歷史模型統計。';
            } catch (error) {
                el('dashboardSummaryStatus').textContent = loaded ? '未能更新；保留上次歷史摘要。' : '未能載入歷史摘要，請重試。';
            } finally {
                await monitoring;
                busy = false;
                el('dashboardSummaryRefresh').disabled = false;
            }
        }
        el('dashboardSummaryRefresh').addEventListener('click', load);
        return {load};
    }

    const api = {createController};
    if (typeof module === 'object' && module.exports) module.exports = api;
    const details = root.document?.getElementById('dashboardDetails');
    if (details) {
        const controller = createController(root.document, root.fetch.bind(root));
        let started = false;
        function start() {
            if (details.open && !started) { started = true; controller.load(); }
        }
        details.addEventListener('toggle', start);
        start();
    }
})(typeof window === 'object' ? window : globalThis);
