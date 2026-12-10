/* Shared client helpers: CSRF-aware fetch, status polling, escaping, toasts. */
window.V2A = (function () {
    var meta = document.querySelector('meta[name="csrf-token"]');
    var csrf = meta ? meta.content : '';
    var TERMINAL = new Set(['completed', 'failed']);

    async function api(url, options) {
        options = options || {};
        var headers = Object.assign(
            { 'X-CSRFToken': csrf, 'Accept': 'application/json' },
            options.body ? { 'Content-Type': 'application/json' } : {},
            options.headers || {}
        );
        var response = await fetch(url, Object.assign({ credentials: 'same-origin' }, options, { headers: headers }));
        var data = null;
        try {
            data = await response.json();
        } catch (error) {
            data = null;
        }
        if (!response.ok) {
            var message = (data && (data.error || data.detail)) || ('Request failed (' + response.status + ')');
            throw new Error(message);
        }
        return data;
    }

    async function poll(videoId, onUpdate, intervalMs) {
        var delay = intervalMs || 2500;
        for (var attempt = 0; attempt < 240; attempt += 1) {
            var data = await api('/api/videos/' + videoId + '/status/');
            if (onUpdate) {
                onUpdate(data);
            }
            if (TERMINAL.has(data.status)) {
                return data;
            }
            await new Promise(function (resolve) { setTimeout(resolve, delay); });
        }
        throw new Error('Timed out waiting for the pipeline.');
    }

    function toast(message) {
        var el = document.getElementById('toast');
        if (!el) {
            return;
        }
        el.textContent = message;
        el.classList.add('toast--show');
        clearTimeout(toast._timer);
        toast._timer = setTimeout(function () { el.classList.remove('toast--show'); }, 2600);
    }

    function escapeHtml(value) {
        return String(value == null ? '' : value)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    function formatTime(seconds) {
        if (seconds == null || isNaN(seconds)) {
            return '';
        }
        var total = Math.max(0, Math.floor(seconds));
        var minutes = Math.floor(total / 60);
        var rest = total % 60;
        return minutes + ':' + String(rest).padStart(2, '0');
    }

    function badgeClass(status) {
        if (status === 'completed') return 'badge badge--done';
        if (status === 'failed') return 'badge badge--failed';
        return 'badge badge--busy';
    }

    return {
        csrf: csrf,
        api: api,
        poll: poll,
        toast: toast,
        escapeHtml: escapeHtml,
        formatTime: formatTime,
        badgeClass: badgeClass,
        TERMINAL: TERMINAL
    };
})();
