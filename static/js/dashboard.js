(function () {
    var V2A = window.V2A;

    function setStatus(text, state) {
        var el = document.getElementById('ingest-status');
        if (!el) return;
        el.textContent = text || '';
        if (state) {
            el.dataset.state = state;
        } else {
            delete el.dataset.state;
        }
    }

    var form = document.getElementById('ingest-form');
    if (form) {
        form.addEventListener('submit', async function (event) {
            event.preventDefault();
            var input = document.getElementById('youtube-link');
            var button = document.getElementById('ingest-submit');
            var link = (input.value || '').trim();
            if (!link) return;

            button.disabled = true;
            setStatus('Starting the pipeline\u2026', 'busy');
            try {
                var created = await V2A.api('/api/videos/', {
                    method: 'POST',
                    body: JSON.stringify({ link: link })
                });
                input.value = '';
                var result = await V2A.poll(created.id, function (data) {
                    if (data.status === 'failed') {
                        setStatus(data.error_message || 'The pipeline failed.', 'error');
                    } else {
                        setStatus(data.status_display + '\u2026', 'busy');
                    }
                });
                if (result.status === 'completed') {
                    setStatus('Article ready. Reloading\u2026', 'busy');
                    window.location.reload();
                } else {
                    setStatus(result.error_message || 'The pipeline failed.', 'error');
                }
            } catch (error) {
                setStatus(error.message, 'error');
            } finally {
                button.disabled = false;
            }
        });
    }

    document.querySelectorAll('[data-role="delete"]').forEach(function (button) {
        button.addEventListener('click', async function () {
            var card = button.closest('.video-card');
            var id = card ? card.dataset.videoId : null;
            if (!id || !window.confirm('Delete this video, its transcript, and its article?')) {
                return;
            }
            try {
                await V2A.api('/api/videos/' + id + '/', { method: 'DELETE' });
                card.remove();
                if (!document.querySelector('.video-card')) {
                    window.location.reload();
                }
            } catch (error) {
                window.alert(error.message);
            }
        });
    });

    document.querySelectorAll('.video-card[data-status]').forEach(function (card) {
        if (V2A.TERMINAL.has(card.dataset.status)) return;
        var id = card.dataset.videoId;
        V2A.poll(id, function (data) {
            card.dataset.status = data.status;
            var badge = card.querySelector('[data-role="badge"]');
            if (badge) {
                badge.textContent = data.status_display;
                badge.className = V2A.badgeClass(data.status);
            }
            var error = card.querySelector('[data-role="error"]');
            if (error && data.error_message) {
                error.textContent = data.error_message;
            }
        }).then(function (data) {
            if (data.status === 'completed') {
                window.location.reload();
            }
        }).catch(function () { /* ignore background polling errors */ });
    });
})();
