(function (root) {
    'use strict';

    async function fetchJSON(url, options = {}) {
        const {timeoutMs = 20000, retryDelayMs = 500, ...fetchOptions} = options;
        const method = (fetchOptions.method || 'GET').toUpperCase();
        const retryableMethod = method === 'GET' || method === 'HEAD';
        const defaultOptions = {
            cache: 'no-cache',
            headers: {'Cache-Control': 'no-cache, no-store, must-revalidate', 'Pragma': 'no-cache', 'Expires': '0'}
        };

        for (let attempt = 0; ; attempt++) {
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
            try {
                const response = await root.fetch(url, {...defaultOptions, ...fetchOptions, signal: controller.signal});
                if (!response.ok) {
                    const body = await response.json().catch(() => null);
                    const error = new Error(body?.message || (response.status === 413
                        ? '照片太大，請縮小圖片後重試。' : `HTTP ${response.status}: ${response.statusText}`));
                    if (body?.error === 'insufficient_prediction_data') error.predictionReason = body.message;
                    error.retryable = [502, 503, 504].includes(response.status) && !error.predictionReason;
                    throw error;
                }
                return await response.json();
            } catch (error) {
                if (!retryableMethod || attempt > 0 || !(error.retryable || error.name === 'TypeError')) throw error;
            } finally {
                clearTimeout(timeoutId);
            }
            await new Promise(resolve => setTimeout(resolve, retryDelayMs));
        }
    }

    const api = {fetchJSON};
    if (typeof module === 'object' && module.exports) module.exports = api;
    root.BurnSkyRequests = api;
})(typeof window === 'object' ? window : globalThis);
