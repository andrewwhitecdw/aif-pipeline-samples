// SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: MIT
//
// Transparent CSRF protection for fetch() requests.
// Wraps window.fetch to auto-inject the X-CSRFToken header on all
// non-GET/HEAD requests.  If a request fails due to an expired token,
// a fresh token is fetched from the server and the request is retried once.

(function () {
    const originalFetch = window.fetch;
    let refreshing = null;

    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : null;
    }

    function setCsrfToken(token) {
        const meta = document.querySelector('meta[name="csrf-token"]');
        if (meta) meta.setAttribute('content', token);
    }

    function applyToken(options) {
        options = Object.assign({}, options);
        options.headers = Object.assign({}, options.headers);
        const token = getCsrfToken();
        if (token) {
            options.headers['X-CSRFToken'] = token;
        }
        return options;
    }

    async function refreshToken() {
        if (refreshing) return refreshing;
        refreshing = originalFetch.call(window, '/api/csrf-token')
            .then(r => r.json())
            .then(data => {
                if (data.csrf_token) setCsrfToken(data.csrf_token);
                refreshing = null;
            })
            .catch(() => { refreshing = null; });
        return refreshing;
    }

    window.fetch = async function (url, options) {
        options = options || {};
        const method = (options.method || 'GET').toUpperCase();
        const needsCsrf = method !== 'GET' && method !== 'HEAD';

        if (!needsCsrf) {
            return originalFetch.call(this, url, options);
        }

        let opts = applyToken(options);
        const response = await originalFetch.call(this, url, opts);

        if (response.status === 400) {
            const clone = response.clone();
            try {
                const body = await clone.json();
                if (body.error === 'csrf_expired') {
                    if (body.csrf_token) {
                        setCsrfToken(body.csrf_token);
                    } else {
                        await refreshToken();
                    }
                    return originalFetch.call(this, url, applyToken(options));
                }
            } catch (_) {
                // Non-JSON 400 — try refreshing the token as a last resort
                await refreshToken();
                return originalFetch.call(this, url, applyToken(options));
            }
        }

        return response;
    };
})();
