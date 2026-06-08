// ===== CHAT FUNCTIONALITY =====

let currentConversationId = null;
let isWaiting = false;
let isVoiceOutputEnabled = false;
let streamAbortController = null;
let userScrolledUp = false;
let cachedApiBase = null;
let renderTimer = null;

document.addEventListener('DOMContentLoaded', () => {
    initScrollWatcher();
    initTheme();
    loadChatProviders();
});

async function loadConversations() {
    try {
        const conversations = await API.getConversations();
        renderConversationList(conversations);
    } catch (error) {
        console.error('Failed to load conversations:', error);
    }
}

function renderConversationList(conversations) {
    const container = document.getElementById('conversationItems');
    if (!container) return;

    if (!conversations || conversations.length === 0) {
        container.innerHTML = `
            <div class="conversation-empty">
                <i class="fas fa-message"></i>
                <span>No chats yet</span>
            </div>`;
        return;
    }

    container.innerHTML = conversations.map((conversation) => {
        const activeClass = conversation.id === currentConversationId ? 'active' : '';
        const updated = formatTimestamp(conversation.updated_at || conversation.created_at);
        return `
            <button class="conversation-item ${activeClass}" onclick="loadConversation(${conversation.id}, '${escapeJsString(conversation.title)}')">
                <i class="fas fa-comment"></i>
                <span class="conversation-main">
                    <span class="conversation-title">${escapeHtml(conversation.title)}</span>
                    <span class="conversation-meta">${updated}</span>
                </span>
                <span class="delete-conv" onclick="event.stopPropagation(); deleteConversation(${conversation.id})" title="Delete">
                    <i class="fas fa-trash"></i>
                </span>
            </button>`;
    }).join('');
}

async function loadConversation(conversationId, title) {
    currentConversationId = conversationId;
    setChatTitle(title || 'Conversation');
    setWaitingState(false);

    const container = document.getElementById('chatMessages');
    container.innerHTML = '<div class="chat-loader"><i class="fas fa-spinner fa-spin"></i></div>';

    try {
        const messages = await API.getMessages(conversationId);
        container.innerHTML = '';
        if (!messages.length) {
            container.innerHTML = getWelcomeHTML();
        } else {
            messages.forEach((message) => {
                appendMessage(message.role, message.content, false, message.created_at);
            });
            scrollToBottom(true);
        }
        await loadConversations();
    } catch (error) {
        container.innerHTML = `
            <div class="chat-empty-state">
                <i class="fas fa-triangle-exclamation"></i>
                <p>Could not load this conversation.</p>
            </div>`;
    }
}

function createNewConversation() {
    currentConversationId = null;
    setChatTitle('New Conversation');
    const container = document.getElementById('chatMessages');
    if (container) {
        container.innerHTML = getWelcomeHTML();
        // Load Helena context preview
        setTimeout(() => loadHelenaContextPreview(), 100);
    }
    document.querySelectorAll('.conversation-item').forEach((item) => item.classList.remove('active'));
    document.getElementById('chatInput')?.focus();
}

async function sendMessage() {
    const input = document.getElementById('chatInput');
    const message = input.value.trim();
    if (!message || isWaiting) return;

    const subject = document.getElementById('subjectSelect')?.value || null;
    userScrolledUp = false;
    setWaitingState(true);
    document.querySelector('.welcome-message')?.remove();
    appendMessage('user', message);

    input.value = '';
    autoResize(input);
    if (typeof updateCharCounter === 'function') updateCharCounter(input);

    const thinkingId = addThinkingIndicator();
    let streamAccepted = false;
    let streamBubble = null;
    let fullText = '';

    try {
        const apiBase = await getWorkingApiBase();
        const token = localStorage.getItem('token');
        streamAbortController = new AbortController();

        const response = await fetch(`${apiBase}/chat/stream`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`,
            },
            body: JSON.stringify({
                message,
                conversation_id: currentConversationId,
                subject,
            }),
            signal: streamAbortController.signal,
        });

        const isEventStream = response.headers.get('content-type')?.includes('text/event-stream');
        if (!response.ok || !isEventStream || !response.body) {
            throw new Error('Streaming unavailable');
        }

        removeThinkingIndicator(thinkingId);
        streamBubble = createStreamingBubble();
        const contentDiv = streamBubble.querySelector('.message-content');
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const events = buffer.split('\n\n');
            buffer = events.pop() || '';

            for (const eventText of events) {
                const line = eventText.split('\n').find((lineItem) => lineItem.startsWith('data: '));
                if (!line) continue;
                const event = JSON.parse(line.slice(6));

                if (event.type === 'start') {
                    streamAccepted = true;
                    if (!currentConversationId) {
                        currentConversationId = event.conversation_id;
                        setChatTitle(titleFromMessage(message));
                    }
                    updateProviderStatus(event.provider, event.model);
                } else if (event.type === 'delta') {
                    fullText += event.content || '';
                    contentDiv.dataset.raw = fullText;
                    scheduleMarkdownRender(contentDiv, fullText);
                    scrollToBottom();
                } else if (event.type === 'done') {
                    finalizeStreamingBubble(streamBubble, contentDiv, fullText);
                    if (isVoiceOutputEnabled) speakText(fullText);
                    await loadConversations();
                    if (typeof refreshDashboardIfVisible === 'function') {
                        refreshDashboardIfVisible();
                    }
                } else if (event.type === 'error') {
                    throw new Error(event.message || 'The AI provider failed.');
                }
            }
        }
    } catch (error) {
        removeThinkingIndicator(thinkingId);
        if (error.name === 'AbortError') {
            finalizeStoppedStream(streamBubble);
        } else if (!streamAccepted) {
            await sendMessageFallback(message, subject);
        } else {
            if (streamBubble) streamBubble.remove();
            appendMessage('assistant', `**Unable to finish the response.**\n\n${error.message || 'Please try again.'}`);
        }
    } finally {
        streamAbortController = null;
        setWaitingState(false);
        document.getElementById('chatInput')?.focus();
    }
}

async function sendMessageFallback(message, subject) {
    const typingId = addTypingIndicator();
    try {
        const response = await API.sendMessage(message, currentConversationId, subject);
        removeTypingIndicator(typingId);
        if (!currentConversationId) {
            currentConversationId = response.conversation_id;
            setChatTitle(titleFromMessage(message));
        }
        updateProviderStatus(response.provider, response.model);
        appendMessage('assistant', response.ai_response.content, true, response.ai_response.created_at);
        if (isVoiceOutputEnabled) speakText(response.ai_response.content);
        await loadConversations();
        if (typeof refreshDashboardIfVisible === 'function') {
            refreshDashboardIfVisible();
        }
    } catch (error) {
        removeTypingIndicator(typingId);
        appendMessage('assistant', `**Message failed.**\n\n${error.message || 'Please try again.'}`);
        showToast('Message failed', 'error');
    }
}

function stopGeneration() {
    if (streamAbortController) streamAbortController.abort();
}

function setWaitingState(waiting) {
    isWaiting = waiting;
    const sendBtn = document.getElementById('sendBtn');
    const stopBtn = document.getElementById('stopBtn');
    const input = document.getElementById('chatInput');
    if (sendBtn) sendBtn.style.display = waiting ? 'none' : 'flex';
    if (stopBtn) stopBtn.style.display = waiting ? 'flex' : 'none';
    if (input) input.disabled = waiting;
}

function initScrollWatcher() {
    const container = document.getElementById('chatMessages');
    if (!container) return;
    container.addEventListener('scroll', () => {
        const distance = container.scrollHeight - container.scrollTop - container.clientHeight;
        userScrolledUp = distance > 96;
    });
}

function scrollToBottom(force = false) {
    const container = document.getElementById('chatMessages');
    if (!container) return;
    if (force || !userScrolledUp) {
        requestAnimationFrame(() => {
            container.scrollTop = container.scrollHeight;
        });
    }
}

async function getWorkingApiBase() {
    if (cachedApiBase) return cachedApiBase;
    const candidates = window.API_BASE_CANDIDATES || ['http://127.0.0.1:8000/api'];
    for (const base of candidates) {
        try {
            const healthUrl = base.replace(/\/api$/, '/health');
            const response = await fetch(healthUrl);
            if (response.ok) {
                cachedApiBase = base;
                return base;
            }
        } catch (_) {
            // Try the next candidate.
        }
    }
    cachedApiBase = candidates[0];
    return cachedApiBase;
}

function createStreamingBubble() {
    const container = document.getElementById('chatMessages');
    const div = document.createElement('div');
    div.className = 'message assistant streaming';
    div.innerHTML = `
        <div class="message-avatar"><i class="fas fa-graduation-cap"></i></div>
        <div class="message-body">
            <div class="message-content"><span class="typing-cursor"></span></div>
        </div>`;
    container.appendChild(div);
    scrollToBottom();
    return div;
}

function appendMessage(role, content, animate = true, timestamp = null) {
    const container = document.getElementById('chatMessages');
    const div = document.createElement('div');
    div.className = `message ${role}`;
    if (!animate) div.style.animation = 'none';

    const icon = role === 'assistant' ? 'fa-graduation-cap' : 'fa-user';
    div.innerHTML = `
        <div class="message-avatar"><i class="fas ${icon}"></i></div>
        <div class="message-body">
            <div class="message-content">${renderMarkdown(content)}</div>
        </div>`;

    const body = div.querySelector('.message-body');
    addMessageMeta(body, timestamp);
    if (role === 'assistant') {
        applyCodeHighlighting(div.querySelector('.message-content'));
        addMessageActions(body, content);
    }

    container.appendChild(div);
    scrollToBottom();
    return div;
}

function scheduleMarkdownRender(element, text) {
    if (renderTimer) return;
    renderTimer = setTimeout(() => {
        renderTimer = null;
        element.innerHTML = `${renderMarkdown(text)}<span class="typing-cursor"></span>`;
    }, 65);
}

function finalizeStreamingBubble(messageDiv, contentDiv, text) {
    if (!messageDiv || !contentDiv) return;
    if (renderTimer) {
        clearTimeout(renderTimer);
        renderTimer = null;
    }
    contentDiv.innerHTML = renderMarkdown(text);
    applyCodeHighlighting(contentDiv);
    messageDiv.classList.remove('streaming');
    const body = messageDiv.querySelector('.message-body');
    addMessageMeta(body);
    addMessageActions(body, text);
    scrollToBottom();
}

function finalizeStoppedStream(streamBubble) {
    const bubble = streamBubble || document.querySelector('.message.assistant.streaming');
    if (!bubble) return;
    const content = bubble.querySelector('.message-content');
    const partial = content?.dataset.raw || '';
    if (!partial) {
        bubble.remove();
        return;
    }
    finalizeStreamingBubble(bubble, content, `${partial}\n\n_Response stopped._`);
}

function renderMarkdown(content) {
    const raw = content || '';
    try {
        if (typeof marked !== 'undefined') {
            marked.setOptions({ breaks: true, gfm: true });
            const html = marked.parse(raw);
            return typeof DOMPurify !== 'undefined' ? DOMPurify.sanitize(html) : html;
        }
    } catch (error) {
        console.warn('Markdown render failed:', error);
    }
    return escapeHtml(raw).replace(/\n/g, '<br>');
}

function applyCodeHighlighting(element) {
    if (!element) return;
    if (typeof hljs !== 'undefined') {
        element.querySelectorAll('pre code').forEach((block) => hljs.highlightElement(block));
    }
    element.querySelectorAll('pre').forEach((pre) => {
        if (pre.querySelector('.code-copy-btn')) return;
        const button = document.createElement('button');
        button.className = 'code-copy-btn';
        button.title = 'Copy code';
        button.innerHTML = '<i class="fas fa-copy"></i>';
        button.onclick = () => {
            const code = pre.querySelector('code')?.innerText || pre.innerText;
            navigator.clipboard.writeText(code).then(() => {
                button.innerHTML = '<i class="fas fa-check"></i>';
                setTimeout(() => { button.innerHTML = '<i class="fas fa-copy"></i>'; }, 1300);
            });
        };
        pre.appendChild(button);
    });
}

function addMessageMeta(parent, timestamp = null) {
    if (!parent) return;
    parent.querySelector('.message-meta')?.remove();
    const meta = document.createElement('div');
    meta.className = 'message-meta';
    meta.textContent = formatTimestamp(timestamp || new Date().toISOString());
    parent.appendChild(meta);
}

function addMessageActions(parent, rawContent) {
    if (!parent) return;
    parent.querySelector('.message-actions')?.remove();
    const actions = document.createElement('div');
    actions.className = 'message-actions';
    actions.innerHTML = `
        <button onclick="copyMessage(this)" class="msg-action-btn" title="Copy"><i class="fas fa-copy"></i></button>
        <button onclick="speakMessageBtn(this)" class="msg-action-btn" title="Read aloud"><i class="fas fa-volume-up"></i></button>
        <button onclick="regenerateMessage(this)" class="msg-action-btn" title="Regenerate"><i class="fas fa-rotate-right"></i></button>`;
    parent.appendChild(actions);
    parent.dataset.raw = rawContent || '';
}

function copyMessage(button) {
    const body = button.closest('.message-body');
    const text = body?.dataset.raw || body?.querySelector('.message-content')?.innerText || '';
    navigator.clipboard.writeText(text).then(() => {
        button.innerHTML = '<i class="fas fa-check"></i>';
        setTimeout(() => { button.innerHTML = '<i class="fas fa-copy"></i>'; }, 1300);
        showToast('Copied', 'success');
    });
}

function speakMessageBtn(button) {
    const body = button.closest('.message-body');
    const text = body?.dataset.raw || body?.querySelector('.message-content')?.innerText || '';
    speakText(text);
}

async function regenerateMessage(button) {
    if (isWaiting) return;
    const messageDiv = button.closest('.message');
    const all = [...document.querySelectorAll('#chatMessages .message')];
    const index = all.indexOf(messageDiv);
    const userMessage = all[index - 1];
    if (!userMessage?.classList.contains('user')) return;
    const text = userMessage.querySelector('.message-content')?.innerText || '';
    if (!text.trim()) return;
    messageDiv.remove();
    const input = document.getElementById('chatInput');
    input.value = text;
    await sendMessage();
}

function addThinkingIndicator() {
    const container = document.getElementById('chatMessages');
    const id = `thinking-${Date.now()}`;
    const div = document.createElement('div');
    div.className = 'message assistant';
    div.id = id;
    div.innerHTML = `
        <div class="message-avatar"><i class="fas fa-graduation-cap"></i></div>
        <div class="message-body">
            <div class="message-content">
                <div class="thinking-indicator">
                    <span></span><span></span><span></span>
                </div>
            </div>
        </div>`;
    container.appendChild(div);
    scrollToBottom();
    return id;
}

function removeThinkingIndicator(id) {
    document.getElementById(id)?.remove();
}

function addTypingIndicator() {
    const container = document.getElementById('chatMessages');
    const id = `typing-${Date.now()}`;
    const div = document.createElement('div');
    div.className = 'message assistant';
    div.id = id;
    div.innerHTML = `
        <div class="message-avatar"><i class="fas fa-graduation-cap"></i></div>
        <div class="message-body">
            <div class="message-content">
                <div class="typing-indicator"><span></span><span></span><span></span></div>
            </div>
        </div>`;
    container.appendChild(div);
    scrollToBottom();
    return id;
}

function removeTypingIndicator(id) {
    document.getElementById(id)?.remove();
}

function quickAction(message) {
    const input = document.getElementById('chatInput');
    input.value = message;
    autoResize(input);
    sendMessage();
}

function handleChatKeydown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
}

function autoResize(textarea) {
    if (!textarea) return;
    textarea.style.height = 'auto';
    textarea.style.height = `${Math.min(textarea.scrollHeight, 180)}px`;
}

function updateSubject() {
    const subject = document.getElementById('subjectSelect')?.value;
    const subtitle = document.querySelector('.chat-subtitle');
    if (subtitle) subtitle.textContent = subject ? `Focused on ${subject}` : 'Ready when you are';
}

async function deleteConversation(id) {
    if (!confirm('Delete this conversation?')) return;
    try {
        await API.deleteConversation(id);
        if (currentConversationId === id) createNewConversation();
        await loadConversations();
        showToast('Conversation deleted', 'info');
    } catch (error) {
        showToast('Could not delete conversation', 'error');
    }
}

async function askAITutor(question, context = null, subject = null) {
    showSection('chat');
    createNewConversation();
    await new Promise((resolve) => setTimeout(resolve, 100));
    const input = document.getElementById('chatInput');
    if (!input) return;
    input.value = context ? `${question}\n\nContext: ${context}` : question;
    const select = document.getElementById('subjectSelect');
    if (subject && select) {
        const option = [...select.options].find((item) => item.value.toLowerCase() === subject.toLowerCase());
        if (option) select.value = option.value;
    }
    await sendMessage();
}

async function loadChatProviders() {
    try {
        const data = await API.getChatProviders();
        const active = data.providers?.find((provider) => provider.active);
        if (active) updateProviderStatus(active.name, active.model, active.configured);
    } catch (_) {
        updateProviderStatus('offline', 'not connected', false);
    }
}

function updateProviderStatus(provider, model, configured = true) {
    const element = document.getElementById('providerStatus');
    if (!element) return;
    element.innerHTML = `
        <span class="status-dot ${configured ? 'online' : 'offline'}"></span>
        <span>${escapeHtml(provider || 'AI')}</span>
        <span class="provider-model">${escapeHtml(model || '')}</span>`;
}

function initTheme() {
    const saved = localStorage.getItem('theme') || 'dark';
    document.body.classList.toggle('light-mode', saved === 'light');
    updateThemeButton(saved);
}

function toggleTheme() {
    const next = document.body.classList.contains('light-mode') ? 'dark' : 'light';
    document.body.classList.toggle('light-mode', next === 'light');
    localStorage.setItem('theme', next);
    updateThemeButton(next);
}

function updateThemeButton(theme) {
    const button = document.getElementById('themeToggle');
    if (!button) return;
    button.innerHTML = theme === 'light' ? '<i class="fas fa-moon"></i>' : '<i class="fas fa-sun"></i>';
    button.title = theme === 'light' ? 'Dark mode' : 'Light mode';
}

function setChatTitle(title) {
    const titleElement = document.getElementById('chatTitle');
    if (titleElement) titleElement.textContent = title || 'New Conversation';
}

function titleFromMessage(message) {
    const words = (message || '').replace(/[^\w\s-]/g, '').trim().split(/\s+/).filter(Boolean);
    return words.slice(0, 7).join(' ') || 'New Conversation';
}

function formatTimestamp(value) {
    const date = value instanceof Date ? value : new Date(value);
    if (Number.isNaN(date.getTime())) return '';
    const now = new Date();
    const diff = now - date;
    if (diff < 60000) return 'just now';
    if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
    if (diff < 86400000) return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    return date.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

function escapeJsString(text) {
    return (text || '')
        .replace(/\\/g, '\\\\')
        .replace(/'/g, "\\'")
        .replace(/"/g, '\\"')
        .replace(/\n/g, '\\n')
        .replace(/\r/g, '\\r');
}

function getWelcomeHTML() {
    return `
        <div class="welcome-message">
            <div class="welcome-icon"><i class="fas fa-graduation-cap"></i></div>
            <h2>Hi! I'm Helena, your AI mentor</h2>
            <p>I remember your progress, track your strengths and weaknesses, and adapt to your learning style. Ask me anything!</p>
            <div id="helenaContextPreview" style="margin: 20px 0; padding: 16px; background: rgba(99, 102, 241, 0.1); border: 1px solid rgba(99, 102, 241, 0.2); border-radius: 12px; text-align: left; font-size: 13px; color: #cbd5e1;">
                <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 8px; color: #818cf8; font-weight: 600;">
                    <i class="fas fa-brain"></i> Helena knows about you:
                </div>
                <div id="helenaContextContent" style="color: #94a3b8;">
                    Loading your profile...
                </div>
            </div>
            <div class="quick-actions">
                <button onclick="quickAction('Explain photosynthesis step by step')"><i class="fas fa-seedling"></i><span>Photosynthesis</span></button>
                <button onclick="quickAction('Solve 2x^2 + 5x - 3 = 0 step by step')"><i class="fas fa-square-root-variable"></i><span>Quadratics</span></button>
                <button onclick="quickAction('Teach me Python functions with examples')"><i class="fas fa-code"></i><span>Python functions</span></button>
                <button onclick="quickAction('What caused World War 1?')"><i class="fas fa-landmark"></i><span>World War 1</span></button>
                <button onclick="quickAction('Explain Newton\\'s laws with real examples')"><i class="fas fa-atom"></i><span>Newton laws</span></button>
                <button onclick="quickAction('Help me structure an essay')"><i class="fas fa-pen-nib"></i><span>Essay structure</span></button>
            </div>
        </div>`;
}

// Load Helena context for welcome screen
async function loadHelenaContextPreview() {
    try {
        const context = await API.getHelenaContext();
        const preview = document.getElementById('helenaContextContent');
        if (!preview) return;
        
        const items = [];
        if (context.study_streak > 0) {
            items.push(`🔥 ${context.study_streak} day study streak`);
        }
        if (context.recent_quiz_scores && context.recent_quiz_scores.length > 0) {
            const lastQuiz = context.recent_quiz_scores[0];
            items.push(`📊 Last quiz: ${lastQuiz.topic} - ${lastQuiz.score}%`);
        }
        if (context.weak_topics && context.weak_topics.length > 0) {
            items.push(`⚠️ Working on: ${context.weak_topics.slice(0, 2).join(', ')}`);
        }
        if (context.mastered_topics && context.mastered_topics.length > 0) {
            items.push(`✅ Mastered: ${context.mastered_topics.slice(0, 2).join(', ')}`);
        }
        if (context.roadmap) {
            items.push(`🗺️ Roadmap: ${context.roadmap.subject} (${context.roadmap.progress})`);
        }
        
        if (items.length > 0) {
            preview.innerHTML = items.map(item => `<div style="margin: 4px 0;">• ${escapeHtml(item)}</div>`).join('');
        } else {
            preview.innerHTML = '<div style="color: #64748b;">Start learning and I\'ll track your progress!</div>';
        }
    } catch (error) {
        console.warn('Could not load Helena context:', error);
    }
}

let recognition = null;
let isDictating = false;

(function initSpeechRecognition() {
    const SpeechRecognition = window.webkitSpeechRecognition || window.SpeechRecognition;
    if (!SpeechRecognition) return;
    recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.lang = 'en-US';
    recognition.onstart = () => {
        isDictating = true;
        document.getElementById('dictationBtn')?.classList.add('active');
    };
    recognition.onresult = (event) => {
        let finalText = '';
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
            if (event.results[i].isFinal) finalText += event.results[i][0].transcript;
        }
        if (finalText) {
            const input = document.getElementById('chatInput');
            input.value = `${input.value} ${finalText}`.trim();
            autoResize(input);
        }
    };
    recognition.onerror = stopDictation;
    recognition.onend = stopDictation;
})();

function toggleDictation() {
    if (isDictating) stopDictation();
    else startDictation();
}

function startDictation() {
    if (!recognition) {
        showToast('Speech recognition is not available in this browser.', 'error');
        return;
    }
    try {
        recognition.start();
    } catch (_) {
        showToast('Microphone is already active', 'info');
    }
}

function stopDictation() {
    if (recognition && isDictating) {
        try { recognition.stop(); } catch (_) { /* noop */ }
    }
    isDictating = false;
    document.getElementById('dictationBtn')?.classList.remove('active');
}

function toggleVoiceOutput() {
    isVoiceOutputEnabled = !isVoiceOutputEnabled;
    const button = document.getElementById('voiceOutputBtn');
    if (!button) return;
    button.classList.toggle('active', isVoiceOutputEnabled);
    button.innerHTML = isVoiceOutputEnabled ? '<i class="fas fa-volume-up"></i>' : '<i class="fas fa-volume-mute"></i>';
    if (!isVoiceOutputEnabled) window.speechSynthesis?.cancel();
    showToast(isVoiceOutputEnabled ? 'Voice output enabled' : 'Voice output disabled', 'info');
}

function speakText(text) {
    if (!isVoiceOutputEnabled || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const clean = (text || '')
        .replace(/```[\s\S]*?```/g, ' code block ')
        .replace(/[#*_~`>\-]/g, '')
        .replace(/\s+/g, ' ')
        .trim()
        .slice(0, 1200);
    const utterance = new SpeechSynthesisUtterance(clean);
    utterance.rate = 0.96;
    utterance.pitch = 1;
    utterance.volume = 1;
    const voices = window.speechSynthesis.getVoices();
    const preferred = voices.find((voice) => voice.lang === 'en-US') || voices.find((voice) => voice.lang.startsWith('en'));
    if (preferred) utterance.voice = preferred;
    window.speechSynthesis.speak(utterance);
}

if ('speechSynthesis' in window) {
    window.speechSynthesis.onvoiceschanged = () => window.speechSynthesis.getVoices();
}
