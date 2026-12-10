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

    /* ---- Ask (grounded chat) -------------------------------------------- */

    var askForm = document.getElementById('ask-form');
    var askInput = document.getElementById('ask-input');
    var askLog = document.getElementById('ask-log');
    var askSubmit = document.getElementById('ask-submit');

    function appendMessage(role, bodyHtml, extraClass) {
        if (!askLog) return null;
        var wrap = document.createElement('div');
        wrap.className = 'chat-msg' + (extraClass ? ' ' + extraClass : '');
        var roleEl = document.createElement('div');
        roleEl.className = 'chat-msg__role';
        roleEl.textContent = role;
        var body = document.createElement('div');
        body.className = 'chat-msg__body';
        body.innerHTML = bodyHtml;
        wrap.appendChild(roleEl);
        wrap.appendChild(body);
        askLog.appendChild(wrap);
        wrap.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        return wrap;
    }

    function sourcesHtml(sources) {
        if (!sources || !sources.length) return '';
        var items = sources.map(function (source) {
            var where = [];
            if (source.start != null) where.push(V2A.formatTime(source.start));
            where.push('passage ' + ((source.index || 0) + 1));
            return (
                '<div class="source">' +
                    '<span class="source__where">' + where.join(' \u00b7 ') + '</span>' +
                    '<span class="source__text">' + V2A.escapeHtml(source.text) + '</span>' +
                '</div>'
            );
        }).join('');
        return '<div class="sources">' + items + '</div>';
    }

    if (askForm) {
        askForm.addEventListener('submit', async function (event) {
            event.preventDefault();
            var question = (askInput.value || '').trim();
            if (!question) return;

            appendMessage('You', V2A.escapeHtml(question), 'chat-msg--user');
            askInput.value = '';
            askSubmit.disabled = true;
            var pending = appendMessage(
                'Vid2Article',
                '<span class="spinner"></span> Reading the transcript\u2026'
            );

            try {
                var data = await V2A.api('/api/videos/' + videoId + '/ask/', {
                    method: 'POST',
                    body: JSON.stringify({ question: question })
                });
                if (pending) pending.remove();
                var answerHtml = V2A.escapeHtml(data.answer || '').replace(/\n/g, '<br>');
                appendMessage('Vid2Article', answerHtml + sourcesHtml(data.sources));
            } catch (error) {
                if (pending) pending.remove();
                appendMessage(
                    'Vid2Article',
                    '<span class="form-error" style="display:inline-block">' +
                        V2A.escapeHtml(error.message) + '</span>'
                );
            } finally {
                askSubmit.disabled = false;
                askInput.focus();
            }
        });
    }

    /* ---- Quiz ----------------------------------------------------------- */

    var quizButton = document.getElementById('quiz-generate');
    var quizOutput = document.getElementById('quiz-output');
    var quizState = { questions: [], current: 0, answered: false, score: 0 };

    function renderQuiz() {
        if (!quizState.questions.length) {
            quizOutput.innerHTML = '<p class="muted">No quiz questions were generated for this transcript.</p>';
            return;
        }
        if (quizState.current >= quizState.questions.length) {
            renderQuizSummary();
            return;
        }

        var item = quizState.questions[quizState.current];
        var progress = Math.round((quizState.current / quizState.questions.length) * 100);
        var optionsHtml = item.options.map(function (option, index) {
            return (
                '<button class="option" type="button" data-index="' + index + '">' +
                    '<span class="option__key">' + String.fromCharCode(65 + index) + '</span>' +
                    '<span>' + V2A.escapeHtml(option) + '</span>' +
                '</button>'
            );
        }).join('');

        quizOutput.innerHTML =
            '<div class="quiz__progress">' +
                '<span>Question ' + (quizState.current + 1) + ' of ' + quizState.questions.length + '</span>' +
                '<div class="progress-bar"><div class="progress-bar__fill" style="width:' + progress + '%"></div></div>' +
                '<span class="mono">Score ' + quizState.score + '</span>' +
            '</div>' +
            '<div class="quiz-card">' +
                '<div class="quiz-card__question">' + V2A.escapeHtml(item.question) + '</div>' +
                '<div class="options">' + optionsHtml + '</div>' +
                '<div class="quiz__feedback" id="quiz-feedback"></div>' +
                '<div class="quiz__footer">' +
                    '<span class="inline-note" id="quiz-hint">Pick an answer to check it.</span>' +
                    '<button class="btn btn--sm btn--primary" id="quiz-next" type="button" hidden>Next</button>' +
                '</div>' +
            '</div>';

        Array.prototype.forEach.call(quizOutput.querySelectorAll('.option'), function (button) {
            button.addEventListener('click', function () {
                if (quizState.answered) return;
                answerQuestion(parseInt(button.dataset.index, 10));
            });
        });
    }

    function answerQuestion(selected) {
        var item = quizState.questions[quizState.current];
        var correct = item.answer;
        quizState.answered = true;

        Array.prototype.forEach.call(quizOutput.querySelectorAll('.option'), function (button, index) {
            button.disabled = true;
            if (index === correct) button.classList.add('option--correct');
            if (index === selected && index !== correct) button.classList.add('option--wrong');
        });

        var isRight = selected === correct;
        if (isRight) quizState.score += 1;

        var feedback = document.getElementById('quiz-feedback');
        if (feedback) {
            feedback.innerHTML =
                '<strong>' + (isRight ? 'Correct.' : 'Not quite.') + '</strong> ' +
                V2A.escapeHtml(item.explanation || ('The answer is ' + item.options[correct] + '.'));
        }

        var next = document.getElementById('quiz-next');
        if (next) {
            next.hidden = false;
            next.textContent = quizState.current === quizState.questions.length - 1
                ? 'See results'
                : 'Next';
            next.addEventListener('click', function () {
                quizState.current += 1;
                quizState.answered = false;
                renderQuiz();
            });
        }
    }

    function renderQuizSummary() {
        var total = quizState.questions.length;
        var percent = Math.round((quizState.score / total) * 100);
        var note = percent >= 80 ? 'Strong recall.' : percent >= 50 ? 'Solid start.' : 'Worth a reread.';
        quizOutput.innerHTML =
            '<div class="quiz-card" style="text-align:center">' +
                '<div class="quiz__score">' + quizState.score + ' / ' + total + '</div>' +
                '<p class="muted">' + note + '</p>' +
                '<button class="btn btn--sm btn--ghost" id="quiz-restart" type="button">Try again</button>' +
            '</div>';
        var restart = document.getElementById('quiz-restart');
        if (restart) {
            restart.addEventListener('click', function () {
                quizState.current = 0;
                quizState.answered = false;
                quizState.score = 0;
                renderQuiz();
            });
        }
    }

    if (quizButton) {
        quizButton.addEventListener('click', async function () {
            quizButton.disabled = true;
            quizOutput.innerHTML =
                '<div class="loading-row"><span class="spinner"></span> Building a quiz from the transcript\u2026</div>';
            try {
                var data = await V2A.api('/api/videos/' + videoId + '/quiz/', {
                    method: 'POST',
                    body: JSON.stringify({ num_questions: 5 })
                });
                quizState = {
                    questions: (data.quiz && data.quiz.questions) || [],
                    current: 0,
                    answered: false,
                    score: 0
                };
                renderQuiz();
            } catch (error) {
                quizOutput.innerHTML =
                    '<p class="form-error">' + V2A.escapeHtml(error.message) + '</p>';
            } finally {
                quizButton.disabled = false;
            }
        });
    }

    /* ---- Mind map ------------------------------------------------------- */

    var mindmapButton = document.getElementById('mindmap-generate');
    var mindmapOutput = document.getElementById('mindmap-output');

    function layoutTree(nodes, edges) {
        var byId = {};
        nodes.forEach(function (node) { byId[node.id] = node; });
        var children = {};
        nodes.forEach(function (node) { children[node.id] = []; });
        edges.forEach(function (edge) {
            if (children[edge.source] && byId[edge.target]) {
                children[edge.source].push(edge.target);
            }
        });

        var rootId = nodes[0].id;
        var positions = {};
        var cursor = 0;
        var NODE_W = 156;
        var NODE_H = 38;
        var GAP_X = 28;
        var GAP_Y = 100;

        function walk(id, depth) {
            var kids = children[id] || [];
            if (!kids.length) {
                var leafX = cursor;
                cursor += 1;
                positions[id] = { x: leafX, y: depth, node: byId[id] };
                return leafX;
            }
            var xs = kids.map(function (kid) { return walk(kid, depth + 1); });
            var x = (Math.min.apply(null, xs) + Math.max.apply(null, xs)) / 2;
            positions[id] = { x: x, y: depth, node: byId[id] };
            return x;
        }

        walk(rootId, 0);

        var pixel = {};
        Object.keys(positions).forEach(function (id) {
            var position = positions[id];
            pixel[id] = {
                x: position.x * (NODE_W + GAP_X),
                y: position.y * GAP_Y,
                node: position.node
            };
        });

        return {
            pixel: pixel,
            children: children,
            rootId: rootId,
            count: cursor,
            NODE_W: NODE_W,
            NODE_H: NODE_H
        };
    }

    function truncate(text, max) {
        text = String(text || '');
        return text.length > max ? text.slice(0, max - 1) + '\u2026' : text;
    }

    function renderMindmap(mindmap) {
        var nodes = mindmap.nodes || [];
        var edges = mindmap.edges || [];
        if (!nodes.length) {
            mindmapOutput.innerHTML = '<p class="muted" style="padding:20px">No mind map was generated.</p>';
            return;
        }

        var layout = layoutTree(nodes, edges);
        var NODE_W = layout.NODE_W;
        var NODE_H = layout.NODE_H;
        var ids = Object.keys(layout.pixel);

        var minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
        ids.forEach(function (id) {
            var p = layout.pixel[id];
            minX = Math.min(minX, p.x);
            maxX = Math.max(maxX, p.x + NODE_W);
            minY = Math.min(minY, p.y);
            maxY = Math.max(maxY, p.y + NODE_H);
        });

        var padding = 70;
        var width = (maxX - minX) + padding * 2;
        var height = (maxY - minY) + padding * 2;
        var viewX = minX - padding;
        var viewY = minY - padding;

        var svgNs = 'http://www.w3.org/2000/svg';
        var svg = document.createElementNS(svgNs, 'svg');
        svg.setAttribute('class', 'mindmap-svg');
        svg.setAttribute('viewBox', viewX + ' ' + viewY + ' ' + width + ' ' + height);
        svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
        svg.setAttribute('role', 'img');
        svg.setAttribute('aria-label', 'Mind map of the video transcript');

        var viewport = document.createElementNS(svgNs, 'g');
        viewport.setAttribute('id', 'mindmap-viewport');
        svg.appendChild(viewport);

        edges.forEach(function (edge) {
            var source = layout.pixel[edge.source];
            var target = layout.pixel[edge.target];
            if (!source || !target) return;
            var x1 = source.x + NODE_W / 2;
            var y1 = source.y + NODE_H;
            var x2 = target.x + NODE_W / 2;
            var y2 = target.y;
            var midY = (y1 + y2) / 2;
            var path = document.createElementNS(svgNs, 'path');
            path.setAttribute(
                'd',
                'M ' + x1 + ' ' + y1 +
                ' C ' + x1 + ' ' + midY + ', ' + x2 + ' ' + midY + ', ' + x2 + ' ' + y2
            );
            path.setAttribute('class', 'mindmap-edge');
            viewport.appendChild(path);
        });

        ids.forEach(function (id) {
            var p = layout.pixel[id];
            var isRoot = id === layout.rootId;
            var group = document.createElementNS(svgNs, 'g');
            group.setAttribute(
                'class',
                'mindmap-node' + (isRoot ? ' mindmap-node--root' : '')
            );
            group.setAttribute('transform', 'translate(' + p.x + ' ' + p.y + ')');

            var rect = document.createElementNS(svgNs, 'rect');
            rect.setAttribute('width', NODE_W);
            rect.setAttribute('height', NODE_H);
            rect.setAttribute('rx', '6');
            group.appendChild(rect);

            var text = document.createElementNS(svgNs, 'text');
            text.setAttribute('x', NODE_W / 2);
            text.setAttribute('y', NODE_H / 2 + 4);
            text.setAttribute('text-anchor', 'middle');
            text.textContent = truncate(p.node.label, isRoot ? 26 : 22);
            group.appendChild(text);

            var title = document.createElementNS(svgNs, 'title');
            title.textContent = p.node.label;
            group.appendChild(title);

            viewport.appendChild(group);
        });

        mindmapOutput.innerHTML = '';
        mindmapOutput.appendChild(svg);

        var hint = document.createElement('span');
        hint.className = 'mindmap-hint';
        hint.textContent = 'drag to pan \u00b7 scroll to zoom';
        mindmapOutput.appendChild(hint);

        // Pan / zoom
        var transform = { x: 0, y: 0, k: 1 };
        function applyTransform() {
            viewport.setAttribute(
                'transform',
                'translate(' + transform.x + ' ' + transform.y + ') scale(' + transform.k + ')'
            );
        }

        svg.addEventListener('wheel', function (event) {
            event.preventDefault();
            var factor = event.deltaY < 0 ? 1.12 : 0.89;
            transform.k = Math.max(0.35, Math.min(3.5, transform.k * factor));
            applyTransform();
        }, { passive: false });

        var dragging = false;
        var startX = 0, startY = 0, originX = 0, originY = 0;
        svg.addEventListener('pointerdown', function (event) {
            dragging = true;
            startX = event.clientX;
            startY = event.clientY;
            originX = transform.x;
            originY = transform.y;
            try { svg.setPointerCapture(event.pointerId); } catch (error) { /* ignore */ }
        });
        svg.addEventListener('pointermove', function (event) {
            if (!dragging) return;
            var box = svg.viewBox.baseVal;
            var unitsPerPixel = box && svg.clientWidth ? box.width / svg.clientWidth : 1;
            transform.x = originX + (event.clientX - startX) * unitsPerPixel;
            transform.y = originY + (event.clientY - startY) * unitsPerPixel;
            applyTransform();
        });
        function endDrag(event) {
            dragging = false;
            try { svg.releasePointerCapture(event.pointerId); } catch (error) { /* ignore */ }
        }
        svg.addEventListener('pointerup', endDrag);
        svg.addEventListener('pointercancel', endDrag);
    }

    if (mindmapButton) {
        mindmapButton.addEventListener('click', async function () {
            mindmapButton.disabled = true;
            mindmapOutput.innerHTML =
                '<p class="loading-row" style="padding:20px"><span class="spinner"></span> Drawing the mind map\u2026</p>';
            try {
                var data = await V2A.api('/api/videos/' + videoId + '/mindmap/', {
                    method: 'POST'
                });
                renderMindmap(data.mindmap || { nodes: [], edges: [] });
            } catch (error) {
                mindmapOutput.innerHTML =
                    '<p class="form-error" style="margin:20px">' +
                        V2A.escapeHtml(error.message) + '</p>';
            } finally {
                mindmapButton.disabled = false;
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