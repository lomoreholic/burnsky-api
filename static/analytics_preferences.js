/* No Analytics request is made before explicit acceptance. */
(() => {
    'use strict';
    const key = 'burnsky.analytics-consent.v1';
    const lifetime = 180 * 24 * 60 * 60 * 1000;
    const script = document.querySelector('script[data-measurement-id]');
    const measurementId = script ? script.dataset.measurementId : '';
    const disableKey = 'ga-disable-G-4KLPHLD5EQ';
    const panel = document.getElementById('analyticsPreferences');
    const settings = document.getElementById('openAnalyticsPreferences');
    const status = document.getElementById('analyticsPreferenceStatus');
    const close = document.getElementById('closeAnalyticsPreferences');
    let loaded = false;
    let decision = readDecision();

    function readDecision() {
        try {
            const stored = JSON.parse(localStorage.getItem(key));
            if (stored && stored.version === 1 &&
                ['accepted', 'rejected'].includes(stored.choice) &&
                Number.isFinite(stored.expiresAt) && stored.expiresAt > Date.now() &&
                stored.expiresAt <= Date.now() + lifetime) {
                return stored.choice;
            }
        } catch (_) { /* Unavailable storage defaults to no consent. */ }
        return null;
    }

    function clearAnalyticsCookies() {
        // Best effort for first-party GA cookies, including parent domains.
        const hostParts = location.hostname.split('.');
        const domains = [''];
        for (let index = 0; index < hostParts.length - 1; index += 1) {
            domains.push(`; domain=${hostParts.slice(index).join('.')}`);
        }
        for (const cookie of document.cookie.split(';')) {
            const name = cookie.split('=')[0].trim();
            if (name === '_ga' || name.startsWith('_ga_') || name === '_gid' || name.startsWith('_gat')) {
                for (const domain of domains) {
                    document.cookie = `${name}=; Max-Age=0; path=/${domain}; SameSite=Lax`;
                }
            }
        }
    }

    function applyDecision() {
        window[disableKey] = decision !== 'accepted';
        if (decision !== 'accepted') {
            clearAnalyticsCookies();
            if (loaded) location.reload();
            return;
        }
        if (!measurementId || loaded) return;
        loaded = true;
        window.dataLayer = window.dataLayer || [];
        window.gtag = function () { window.dataLayer.push(arguments); };
        window.gtag('js', new Date());
        window.gtag('config', measurementId, {allow_google_signals: false, allow_ad_personalization_signals: false});
        const analytics = document.createElement('script');
        analytics.async = true;
        analytics.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(measurementId)}`;
        document.head.appendChild(analytics);
    }

    function showPreferences(focus) {
        panel.hidden = false;
        close.hidden = decision === null;
        status.textContent = decision === 'accepted' ? '目前已接受流量分析。你可以隨時拒絕並撤回。' :
            decision === 'rejected' ? '目前已拒絕流量分析。' : '你尚未選擇，流量分析不會載入。';
        if (focus) document.getElementById('rejectAnalytics').focus();
    }

    function choose(choice) {
        decision = choice;
        try {
            localStorage.setItem(key, JSON.stringify({version: 1, choice, expiresAt: Date.now() + lifetime}));
        } catch (_) { /* The current-page choice still applies. */ }
        panel.hidden = true;
        settings.focus();
        applyDecision();
    }

    document.getElementById('acceptAnalytics').addEventListener('click', () => choose('accepted'));
    document.getElementById('rejectAnalytics').addEventListener('click', () => choose('rejected'));
    settings.addEventListener('click', () => showPreferences(true));
    close.addEventListener('click', () => { panel.hidden = true; settings.focus(); });
    window.addEventListener('storage', (event) => {
        if (event.key === key || event.key === null) {
            decision = readDecision();
            applyDecision();
            if (!panel.hidden || (decision === null && measurementId)) showPreferences(false);
        }
    });
    window.addEventListener('pageshow', () => {
        decision = readDecision();
        applyDecision();
        if (!panel.hidden || (decision === null && measurementId)) showPreferences(false);
    });
    applyDecision();
    if (decision === null && measurementId) showPreferences(false);
})();
