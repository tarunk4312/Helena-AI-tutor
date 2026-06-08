// ===== API CONFIGURATION =====
const rawHost = window.location.hostname || '127.0.0.1';
const normalizedHost = rawHost === '0.0.0.0' ? '127.0.0.1' : rawHost;
const sameOriginApiBase = window.location.origin && window.location.origin !== 'null'
    ? `${window.location.origin}/api`
    : null;
const configuredApiBase = window.API_BASE_URL || null;

// Prefer same-origin API when FastAPI serves the frontend; fall back to :8000 for static hosting.
const BACKEND_API_PORT = '8000';
function buildApiBaseCandidates() {
    const backendBases = [
        `http://${normalizedHost}:${BACKEND_API_PORT}/api`,
        'http://127.0.0.1:8000/api',
        'http://localhost:8000/api',
    ];
    const candidates = [];
    if (configuredApiBase) candidates.push(configuredApiBase);
    if (sameOriginApiBase) candidates.push(sameOriginApiBase);
    candidates.push(...backendBases);
    return candidates.filter((value, index, array) => value && array.indexOf(value) === index);
}

const API_BASE_CANDIDATES = buildApiBaseCandidates();
window.API_BASE_CANDIDATES = API_BASE_CANDIDATES; // expose for streaming
const DEFAULT_REQUEST_TIMEOUT_MS = 20000;
const UPLOAD_REQUEST_TIMEOUT_MS = 60000;
const QUIZ_REQUEST_TIMEOUT_MS = 120000;
const ROADMAP_REQUEST_TIMEOUT_MS = 180000;

class API {
    static getHeaders(isFormData = false) {
        const headers = {};
        if (!isFormData) {
            headers['Content-Type'] = 'application/json';
        }
        const token = localStorage.getItem('token');
        if (token) {
            headers['Authorization'] = `Bearer ${token}`;
        }
        return headers;
    }

    static getRequestTimeout(endpoint, isFormData = false) {
        if (endpoint.includes('/quiz/generate') || endpoint.includes('/quiz/pdf/topics')) {
            return QUIZ_REQUEST_TIMEOUT_MS;
        }
        if (
            endpoint.includes('/progress/roadmap/pdf') ||
            endpoint === '/progress/roadmap'
        ) {
            return ROADMAP_REQUEST_TIMEOUT_MS;
        }
        if (isFormData) {
            return UPLOAD_REQUEST_TIMEOUT_MS;
        }
        return DEFAULT_REQUEST_TIMEOUT_MS;
    }

    static async request(endpoint, method = 'GET', body = null, isFormData = false) {
        const options = {
            method,
            headers: this.getHeaders(isFormData),
        };

        if (body) {
            options.body = isFormData ? body : JSON.stringify(body);
        }

        const requestTimeout = this.getRequestTimeout(endpoint, isFormData);
        const requestId = `${method} ${endpoint}`;
        console.info(`[API] Request sent: ${requestId}`, {
            isFormData,
            timeoutMs: requestTimeout,
        });

        let lastError = null;
        const candidates = API_BASE_CANDIDATES;
        for (let i = 0; i < candidates.length; i++) {
            const apiBase = candidates[i];
            const hasAnotherCandidate = i < candidates.length - 1;
            try {
                const response = await this.fetchWithTimeout(
                    `${apiBase}${endpoint}`,
                    options,
                    requestTimeout
                );
                const data = await this.parseResponse(response);
                console.info(`[API] Response received: ${requestId}`, {
                    status: response.status,
                    ok: response.ok,
                    apiBase,
                    data,
                });

                if (response.status === 401) {
                    const authMessage = API.extractErrorMessage(data, 'Unauthorized request');
                    this.handleUnauthorized(endpoint, authMessage);
                    throw API.toApiError(authMessage, response.status, data);
                }

                if (!response.ok) {
                    const detail = typeof data.detail === 'string' ? data.detail : '';
                    const looksLikeStaticServer =
                        response.status === 501 ||
                        (response.status === 404 && detail.includes('Error response'));
                    if (looksLikeStaticServer && hasAnotherCandidate) {
                        lastError = new Error(
                            'API request hit the static file server instead of the backend.'
                        );
                        continue;
                    }
                    throw API.toApiError(
                        API.extractErrorMessage(data, `Request failed (${response.status})`),
                        response.status,
                        data
                    );
                }

                return data;
            } catch (error) {
                lastError = error;
                console.error(`[API] API failure: ${requestId}`, {
                    apiBase,
                    error,
                    message: API.normalizeErrorMessage(error),
                });
                const isNetworkError =
                    error instanceof TypeError &&
                    (error.message.includes('fetch') ||
                        error.message.includes('NetworkError'));
                const isTimeout = error.name === 'AbortError';
                if ((isNetworkError || isTimeout) && hasAnotherCandidate) {
                    continue;
                }
                if (isTimeout) {
                    throw API.toApiError(API.timeoutErrorMessage(endpoint), 408);
                }
                if (isNetworkError) {
                    throw API.toApiError(API.connectionErrorMessage(), 0);
                }
                throw error;
            }
        }

        console.error(`API Error [${method} ${endpoint}]:`, lastError);
        throw API.toApiError(API.connectionErrorMessage(), 0);
    }

    static async fetchWithTimeout(url, options, timeoutMs) {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
        try {
            return await fetch(url, { ...options, signal: controller.signal });
        } finally {
            clearTimeout(timeoutId);
        }
    }

    static timeoutErrorMessage(endpoint) {
        if (endpoint.includes('/auth/')) {
            return 'The sign-in request timed out. Restart the backend and try again.';
        }
        if (endpoint.includes('/quiz/generate')) {
            return 'Quiz generation is taking longer than expected. The server may still be working — wait a moment and check Recent Quiz Results, or try again.';
        }
        return 'The request timed out. Please try again in a moment.';
    }

    static connectionErrorMessage() {
        const origin = window.location.origin || '';
        if (origin.includes(':8000')) {
            return 'Cannot reach the API. Restart the backend: cd backend -> python run.py';
        }
        return (
            'Cannot connect to the server. Start the backend first:\n' +
            '1. Open a terminal in the backend folder\n' +
            '2. Run: venv\\Scripts\\activate then python run.py\n' +
            '3. Open http://localhost:8000 in your browser (recommended)'
        );
    }

    static async checkBackendHealth() {
        const healthUrls = [
            `${window.location.origin}/health`,
            'http://127.0.0.1:8000/health',
            'http://localhost:8000/health',
        ].filter((u, i, a) => u && u !== 'null/health' && a.indexOf(u) === i);

        for (const url of healthUrls) {
            try {
                const response = await fetch(url, { method: 'GET' });
                if (response.ok) return true;
            } catch (_) {
                /* try next */
            }
        }
        return false;
    }

    static async parseResponse(response) {
        const text = await response.text();
        if (!text) return {};
        try {
            return JSON.parse(text);
        } catch (error) {
            console.error('[API] Response parsing failure', {
                status: response.status,
                text: text.slice(0, 500),
                error,
            });
            return { detail: text };
        }
    }

    static toApiError(message, status = null, data = null) {
        const error = new Error(API.cleanMessage(message));
        error.status = status;
        error.data = data;
        return error;
    }

    static cleanMessage(value, fallback = 'Something went wrong. Please try again.') {
        if (value == null) return fallback;
        if (typeof value === 'string') {
            const trimmed = value.trim();
            return trimmed && trimmed !== '[object Object]' ? trimmed : fallback;
        }
        if (value instanceof Error) {
            return API.cleanMessage(value.message, fallback);
        }
        if (Array.isArray(value)) {
            const first = value
                .map((item) => API.cleanMessage(item, ''))
                .find((item) => item);
            return first || fallback;
        }
        if (typeof value === 'object') {
            return API.extractErrorMessage(value, fallback);
        }
        return String(value) || fallback;
    }

    static extractErrorMessage(data, fallback = 'Request failed. Please try again.') {
        if (!data) return fallback;
        if (typeof data === 'string') return API.cleanMessage(data, fallback);
        if (data instanceof Error) return API.cleanMessage(data.message, fallback);
        if (Array.isArray(data)) return API.cleanMessage(data, fallback);
        if (typeof data !== 'object') return API.cleanMessage(data, fallback);

        const candidates = [
            data.message,
            data.reason,
            data.title,
        ];
        if (data.error) {
            if (typeof data.error === 'object') {
                candidates.unshift(data.error.message, data.error.detail, data.error.reason);
            } else {
                candidates.unshift(data.error);
            }
        }
        if (data.detail) {
            if (typeof data.detail === 'object') {
                candidates.unshift(
                    data.detail.message,
                    data.detail.error,
                    data.detail.reason,
                    data.detail.title
                );
                if (Array.isArray(data.detail)) {
                    const validationMessage = data.detail
                        .map((item) => item?.msg || item?.message)
                        .find(Boolean);
                    candidates.unshift(validationMessage);
                }
            } else {
                candidates.unshift(data.detail);
            }
        }

        const message = candidates
            .map((item) => (typeof item === 'string' ? item.trim() : ''))
            .find((item) => item && item !== '[object Object]');
        return message || fallback;
    }

    static normalizeErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
        return API.extractErrorMessage(error?.data || error, error?.message || fallback);
    }

    static handleUnauthorized(endpoint, message) {
        const isAuthEndpoint = endpoint === '/auth/login' || endpoint === '/auth/register';
        if (isAuthEndpoint) return;

        localStorage.removeItem('token');
        localStorage.removeItem('user');

        if (typeof showLandingPage === 'function') {
            showLandingPage();
        }

        if (typeof showToast === 'function') {
            showToast(message || 'Session expired. Please sign in again.', 'error');
        }
    }

    // Auth
    static register(username, email, password, fullName, gradeClass, favoriteSubject) {
        return this.request('/auth/register', 'POST', {
            username, email, password, full_name: fullName, grade_class: gradeClass, favorite_subject: favoriteSubject
        });
    }

    static login(username, password) {
        return this.request('/auth/login', 'POST', { username, password });
    }

    static getMe() {
        return this.request('/auth/me');
    }

    static changePassword(currentPassword, newPassword) {
        return this.request('/auth/change-password', 'POST', {
            current_password: currentPassword,
            new_password: newPassword,
        });
    }

    static resetSettingsSection(section) {
        return this.request(`/settings/reset/${section}`, 'POST');
    }

    // Chat
    static getConversations() {
        return this.request('/chat/conversations');
    }

    static createConversation(title, subject) {
        return this.request('/chat/conversations', 'POST', { title, subject });
    }

    static getMessages(conversationId) {
        return this.request(`/chat/conversations/${conversationId}/messages`);
    }

    static sendMessage(message, conversationId = null, subject = null) {
        return this.request('/chat/send', 'POST', {
            message,
            conversation_id: conversationId,
            subject
        });
    }

    static deleteConversation(conversationId) {
        return this.request(`/chat/conversations/${conversationId}`, 'DELETE');
    }

    static renameConversation(conversationId, title) {
        return this.request(`/chat/conversations/${conversationId}`, 'PATCH', { title });
    }

    static getChatProviders() {
        return this.request('/chat/providers');
    }

    static submitMessageFeedback(messageId, helpful) {
        return this.request(`/chat/messages/${messageId}/feedback`, 'POST', { helpful });
    }

    static uploadChatFile(file) {
        const formData = new FormData();
        formData.append('file', file);
        return this.request('/chat/upload', 'POST', formData, true);
    }

    // Quiz
    static generateQuiz(subject, classGrade, quizType, topic, numQuestions, difficulty) {
        return this.request('/quiz/generate', 'POST', {
            subject,
            class_grade: classGrade,
            quiz_type: quizType,
            topic,
            num_questions: numQuestions,
            difficulty
        });
    }

    static generateQuizFromPDF(file, subject, classGrade, quizType, numQuestions, difficulty) {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('subject', subject);
        formData.append('class_grade', classGrade);
        formData.append('quiz_type', quizType);
        formData.append('num_questions', numQuestions);
        formData.append('difficulty', difficulty);
        return this.request('/quiz/generate/pdf', 'POST', formData, true);
    }

    static extractPDFTopics(file) {
        const formData = new FormData();
        formData.append('file', file);
        return this.request('/quiz/pdf/topics', 'POST', formData, true);
    }

    static generateQuizFromPDFTopic(contentHash, topics, subject, classGrade, quizType, numQuestions, difficulty) {
        return this.request('/quiz/generate/pdf-topic', 'POST', {
            content_hash: contentHash,
            topics: topics,
            subject,
            class_grade: classGrade,
            quiz_type: quizType,
            num_questions: numQuestions,
            difficulty: difficulty
        });
    }

    static startQuiz(quizId) {
        return this.request(`/quiz/start/${quizId}`, 'POST');
    }

    static submitAnswer(attemptId, questionId, selectedAnswer, textAnswer = null) {
        return this.request('/quiz/answer', 'POST', {
            attempt_id: attemptId,
            question_id: questionId,
            selected_answer: selectedAnswer,
            text_answer: textAnswer
        });
    }

    static completeQuiz(attemptId) {
        return this.request(`/quiz/complete/${attemptId}`, 'POST');
    }

    static getQuizHistory() {
        return this.request('/quiz/history');
    }

    static getQuizAnalytics() {
        return this.request('/quiz/analytics');
    }

    // Progress & Roadmap
    static getDashboard() {
        return this.request('/progress/dashboard');
    }

    static syncDashboard() {
        return this.request('/progress/dashboard/sync', 'POST');
    }

    static createRoadmap(data) {
        return this.request('/progress/roadmap', 'POST', data);
    }

    static createRoadmapFromPDF(formData) {
        return this.request('/progress/roadmap/pdf', 'POST', formData, true);
    }

    static getCurrentRoadmap() {
        return this.request('/progress/roadmap');
    }

    static getAllRoadmaps() {
        return this.request('/progress/roadmaps');
    }

    static getProgressRoadmapById(roadmapId) {
        return this.request(`/progress/roadmap/${roadmapId}`);
    }

    static deleteRoadmap(roadmapId) {
        return this.request(`/progress/roadmap/${roadmapId}`, 'DELETE');
    }

    static updateTopicStatus(topicId, data) {
        return this.request(`/progress/roadmap/topics/${topicId}`, 'PATCH', data);
    }

    static syncRoadmapWithQuiz(roadmapId) {
        return this.request(`/progress/roadmap/${roadmapId}/sync-quiz`, 'POST');
    }

    static getAIAnalysis() {
        return this.request('/progress/ai-analysis');
    }

    // Helena Intelligence Engine
    static getHelenaProfile() {
        return this.request('/helena/profile');
    }

    static getHelenaContext() {
        return this.request('/helena/context');
    }

    static getHelenaInsights() {
        return this.request('/helena/insights');
    }

    static getHelenaMotivation() {
        return this.request('/helena/motivation');
    }

    static getRecommendations() {
        return this.request('/helena/recommendations');
    }

    static updateRecommendation(recId, action) {
        return this.request(`/helena/recommendations/${recId}`, 'PATCH', { action });
    }

    static getAchievements() {
        return this.request('/helena/achievements');
    }

    static getAdaptiveDifficulty(topic) {
        return this.request(`/helena/adaptive-difficulty?topic=${encodeURIComponent(topic)}`);
    }

    static analyzePDF(file, subject = '') {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('subject', subject);
        return this.request('/helena/analyze-pdf', 'POST', formData, true);
    }

    static syncHelena() {
        return this.request('/helena/sync', 'POST');
    }

    // Contextual one-shot question (Dashboard / Roadmap integration)
    static askAbout(question, context = null, subject = null) {
        return this.request('/chat/ask-about', 'POST', { question, context, subject });
    }

    // Multi-Roadmap System
    static getRoadmaps(page = 1, limit = 10, activeOnly = true) {
        return this.request(`/roadmaps?page=${page}&limit=${limit}&active_only=${activeOnly}`);
    }

    static getMultiRoadmapById(roadmapId, includeTopics = true) {
        return this.request(`/roadmaps/${roadmapId}?include_topics=${includeTopics}`);
    }

    static createMultiRoadmap(data) {
        return this.request('/roadmaps', 'POST', data);
    }

    static updateMultiRoadmap(roadmapId, data) {
        return this.request(`/roadmaps/${roadmapId}`, 'PATCH', data);
    }

    static updateRoadmapTopic(roadmapId, topicId, data) {
        return this.request(`/roadmaps/${roadmapId}/topics/${topicId}`, 'PATCH', data);
    }

    static deleteMultiRoadmap(roadmapId, permanent = false) {
        return this.request(`/roadmaps/${roadmapId}?permanent=${permanent}`, 'DELETE');
    }

    static getRoadmapStatistics(roadmapId) {
        return this.request(`/roadmaps/${roadmapId}/stats`);
    }
}
