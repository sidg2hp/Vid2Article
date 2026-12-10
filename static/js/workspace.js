(function () {
    var V2A = window.V2A;
    var root = document.querySelector('.workspace');
    if (!root) return;

    var videoId = root.dataset.videoId;
    var articleId = root.dataset.articleId;

    /* ---- Markdown (small, dependency-free renderer) --------------------- */

    function renderInline(text) {
        return text
            .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
            .replace(/\*([^*]+)\*/g, '<em>$1</em>')
            .replace(/`([^`]+)`/g, '<code>$1</code>');
    }

    function renderMarkdown(markdown) {
        var escaped = V2A.escapeHtml(markdown || '');
        var lines = escaped.split(/\r?\n/);
        var html = [];
        var inList = false;
        var inCode = false;
        var codeLines = [];

        function closeList() {
            if (inList) {
                html.push('</ul>');
                inList = false;
            }
        }

        lines.forEach(function (line) {
            if (/^```/.test(line)) {
                if (inCode) {
                    html.push('<pre><code>' + codeLines.join('\n') + '</code></pre>');
                    codeLines = [];
                    inCode = false;
                } else {
                    closeList();
                    inCode = true;
                }
                return;
            }
            if (inCode) {
                codeLines.push(line);
                return;
            }
            if (!line.trim()) {
                closeList();
                return;
            }
            var heading = line.match(/^(#{1,6})\s+(.*)$/);
            if (heading) {
                closeList();
                var level = heading[1].length;
                html.push('<h' + level + '>' + renderInline(heading[2]) + '</h' + level + '>');
                return;
            }
            var bullet = line.match(/^\s*[-*]\s+(.*)$/);
            if (bullet) {
                if (!inList) {
                    html.push('<ul>');
                    inList = true;
                }
                html.push('<li>' + renderInline(bullet[1]) + '</li>');
                return;
            }
            var ordered = line.match(/^\s*\d+\.\s+(.*)$/);
            if (ordered) {
                closeList();
                html.push('<p>' + renderInline(ordered[1]) + '</p>');
                return;
            }
            closeList();
            html.push('<p>' + renderInline(line) + '</p>');
        });

        closeList();
        if (inCode) {
            html.push('<pre><code>' + codeLines.join('\n') + '</code></pre>');
        }
        return html.join('\n');
    }

    /* ---- Tabs ----------------------------------------------------------- */

    var tabs = Array.prototype.slice.call(document.querySelectorAll('.tab'));
    var panels = Array.prototype.slice.call(document.querySelectorAll('.panel'));

    function activate(name) {
        tabs.forEach(function (tab) {
            tab.setAttribute('aria-selected', tab.dataset.tab === name ? 'true' : 'false');
        });
        panels.forEach(function (panel) {
            panel.hidden = panel.dataset.panel !== name;
        });
    }

    tabs.forEach(function (tab) {
        tab.addEventListener('click', function () {
            activate(tab.dataset.tab);
        });
    });

    /* ---- Article view / edit / download --------------------------------- */

    var view = document.getElementById('article-view');
    var editor = document.getElementById('article-editor');
    var editButton = document.getElementById('article-edit');
    var saveButton = document.getElementById('article-save');
    var cancelButton = document.getElementById('article-cancel');
    var downloadButton = document.getElementById('article-download');

    var markdown = view ? view.textContent.trim() : '';
    if (view && markdown) {
        view.innerHTML = renderMarkdown(markdown);
    }

    function enterEdit() {
        if (!view || !editor) return;
        editor.value = markdown;
        view.hidden = true;
        editor.hidden = false;
        editButton.hidden = true;
        saveButton.hidden = false;
        cancelButton.hidden = false;
        editor.focus();
    }

    function exitEdit() {
        if (!view || !editor) return;
        view.hidden = false;
        editor.hidden = true;
        editButton.hidden = false;
        saveButton.hidden = true;
        cancelButton.hidden = true;
    }

    if (editButton) {
        editButton.addEventListener('click', enterEdit);
    }

    if (cancelButton) {
        cancelButton.addEventListener('click', exitEdit);
    }

    if (saveButton) {
        saveButton.addEventListener('click', async function () {
            if (!articleId) return;
            saveButton.disabled = true;
            try {
                var payload = await V2A.api('/api/articles/' + articleId + '/', {
                    method: 'PATCH',
                    body: JSON.stringify({ content: editor.value })
                });
                markdown = payload.article.content;
                view.innerHTML = renderMarkdown(markdown);
                exitEdit();
                V2A.toast('Article saved.');
            } catch (error) {
                V2A.toast(error.message);
            } finally {
                saveButton.disabled = false;
            }
        });
    }

    if (downloadButton) {
        downloadButton.addEventListener('click', function () {
            var title = document.querySelector('.workspace-title');
            var safeName = (title ? title.textContent : 'article')
                .trim()
                .toLowerCase()
                .replace(/[^a-z0-9]+/g, '-')
                .replace(/^-+|-+$/g, '') || 'article';
            var blob = new Blob([markdown], { type: 'text/markdown;charset=utf-8' });
            var url = URL.createObjectURL(blob);
            var link = document.createElement('a');
            link.href = url;
            link.download = safeName + '.md';
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            URL.revokeObjectURL(url);
        });
    }

    /* ---- Search --------------------------------------------------------- */

    var searchForm = document.getElementById('search-form');
    var searchInput = document.getElementById('search-input');
    var searchResults = document.getElementById('search-results');

    function renderSearchResults(results) {
        if (!results.length) {
            searchResults.innerHTML =
                '<div class="empty"><h3>No matches</h3><p>Try different words or check that other videos are indexed.</p></div>';
            return;
        }
        searchResults.innerHTML = results.map(function (item) {
            var meta = [
                '<a href="/video/' + item.video_id + '/">' +
                    V2A.escapeHtml(item.video_title || 'Untitled video') + '</a>'
            ];
            if (item.start != null) {
                meta.push('<span class="mono">' + V2A.formatTime(item.start) + '</span>');
            }
            meta.push('<span class="mono">passage ' + (item.chunk_index + 1) + '</span>');
            return (
                '<div class="search-result">' +
                    '<div class="search-result__meta">' + meta.join(' ') + '</div>' +
                    '<div class="search-result__text">' + V2A.escapeHtml(item.text) + '</div>' +
                '</div>'
            );
        }).join('');
    }

    if (searchForm) {
        searchForm.addEventListener('submit', async function (event) {
            event.preventDefault();
            var query = (searchInput.value || '').trim();
            if (!query) return;
            searchResults.innerHTML =
                '<div class="loading-row"><span class="spinner"></span> Searching transcripts\u2026</div>';
            try {
                var data = await V2A.api('/api/search/?q=' + encodeURIComponent(query));
                renderSearchResults(data.results || []);
            } catch (error) {
                searchResults.innerHTML =
                    '<p class="form-error">' + V2A.escapeHtml(error.message) + '</p>';
            }
        });
    }

    /* ---- Summary -------------------------------------------------------- */

    var summaryButton = document.getElementById('summary-generate');
    var summaryOutput = document.getElementById('summary-output');

    if (summaryButton) {
        summaryButton.addEventListener('click', async function () {
            summaryButton.disabled = true;
            var previous = summaryOutput.innerHTML;
            summaryOutput.innerHTML =
                '<div class="loading-row"><span class="spinner"></span> Summarising the transcript\u2026</div>';
            try {
                var data = await V2A.api('/api/videos/' + videoId + '/summarize/', {
                    method: 'POST'
                });
                summaryOutput.textContent = data.summary || 'No summary was returned.';
            } catch (error) {
                summaryOutput.innerHTML = previous;
                V2A.toast(error.message);
            } finally {
                summaryButton.disabled = false;
            }
        });
    }

    /* Expose pieces for later feature modules. */
    window.V2AWorkspace = {
        root: root,
        videoId: videoId,
        articleId: articleId,
        renderMarkdown: renderMarkdown
    };
})();