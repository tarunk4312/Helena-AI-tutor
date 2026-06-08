// ===== PREMIUM HELENA ADAPTIVE QUIZ WIZARD =====

let currentQuiz = null;
let currentAttemptId = null;
let currentQuestionIndex = 0;
let userAnswers = {};
let quizAnswered = {};
let sessionDifficulty = 'medium';
let isAdaptiveQuiz = false;

// Onboarding Wizard State Machine
let wizardState = {
    step: 1, // 1: Subject, 2: Grade, 3: Topic/PDF, 4: Type, 5: Difficulty, 6: Questions
    subject: '',
    class_grade: '',
    topic: '',
    pdf_file: null,
    pdf_hash: '',
    selected_topics: [],
    quiz_type: 'mcq',
    difficulty: 'medium',
    num_questions: 10
};

// Hook listeners immediately
document.addEventListener('DOMContentLoaded', () => {
    initQuizWizard();
    loadQuizAnalytics();
});

setTimeout(() => {
    initQuizWizard();
}, 500);

function initQuizWizard() {
    loadQuizHistory();
    // Reset state
    wizardState = {
        step: 1,
        subject: '',
        class_grade: '',
        topic: '',
        pdf_file: null,
        pdf_hash: '',
        selected_topics: [],
        quiz_type: 'mcq',
        difficulty: 'medium',
        num_questions: 10
    };
    
    // Reset wizard view if visible
    const container = document.getElementById('wizardChatContainer');
    if (container) {
        container.innerHTML = `
            <div class="wizard-message assistant">
                <div class="wizard-avatar"><i class="fas fa-graduation-cap"></i></div>
                <div class="wizard-bubble-wrapper">
                    <div class="wizard-bubble">
                        Hello! I'm Helena, your intelligent mentor. Let's design a hyper-personalized quiz. <br><br>
                        To get started, <strong>what subject are we testing today?</strong>
                        <div class="wizard-options-grid" id="wizardSubjectOptions" style="margin-top: 14px;">
                            <button type="button" class="wizard-chip" onclick="selectWizardSubject('Mathematics')"><i class="fas fa-calculator"></i> Mathematics</button>
                            <button type="button" class="wizard-chip" onclick="selectWizardSubject('Science')"><i class="fas fa-flask"></i> Science</button>
                            <button type="button" class="wizard-chip" onclick="selectWizardSubject('Biology')"><i class="fas fa-dna"></i> Biology</button>
                            <button type="button" class="wizard-chip" onclick="selectWizardSubject('Chemistry')"><i class="fas fa-atom"></i> Chemistry</button>
                            <button type="button" class="wizard-chip" onclick="selectWizardSubject('Physics')"><i class="fas fa-bolt"></i> Physics</button>
                            <button type="button" class="wizard-chip" onclick="selectWizardSubject('Programming')"><i class="fas fa-code"></i> Programming</button>
                            <button type="button" class="wizard-chip" onclick="selectWizardSubject('History')"><i class="fas fa-landmark"></i> History</button>
                            <button type="button" class="wizard-chip" onclick="selectWizardSubject('English')"><i class="fas fa-pen-nib"></i> English</button>
                        </div>
                        <div class="wizard-input-wrapper" style="margin-top: 14px; display: flex; gap: 8px;">
                            <input type="text" class="wizard-text-input" id="wizardSubjectInput" placeholder="Or type a custom subject..." onkeydown="handleWizardSubjectKeydown(event)" style="flex: 1; padding: 10px 14px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.08); background: rgba(0,0,0,0.2); color: white; font-size: 13px;">
                            <button type="button" class="btn btn-primary" onclick="submitCustomSubject()" style="padding: 8px 16px;"><i class="fas fa-paper-plane"></i></button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        updateWizardProgress();
    }
}

// Global scope helpers for onclick attributes in HTML
window.selectWizardSubject = selectWizardSubject;
window.submitCustomSubject = submitCustomSubject;
window.handleWizardSubjectKeydown = handleWizardSubjectKeydown;
window.toggleSelectAllPdfTopics = toggleSelectAllPdfTopics;

// Step 1: Subject Handlers
function selectWizardSubject(subject) {
    wizardState.subject = subject;
    appendUserMessage(subject);
    wizardState.step = 2;
    setTimeout(renderWizardStep2Grade, 600);
}

function submitCustomSubject() {
    const input = document.getElementById('wizardSubjectInput');
    const value = input ? input.value.trim() : '';
    if (!value) return;
    selectWizardSubject(value);
}

function handleWizardSubjectKeydown(event) {
    if (event.key === 'Enter') {
        event.preventDefault();
        submitCustomSubject();
    }
}

// Step 2: Grade Level Rendering
function renderWizardStep2Grade() {
    updateWizardProgress();
    const htmlContent = `
        Helena here! Great choice of subject: <strong>${escapeHtml(wizardState.subject)}</strong>.<br><br>
        Next, <strong>what is your current grade or class level?</strong> This helps me match the question complexity properly.
        <div class="wizard-options-grid" style="margin-top: 14px;">
            <button type="button" class="wizard-chip" onclick="selectWizardGrade('8th Grade')">8th Grade</button>
            <button type="button" class="wizard-chip" onclick="selectWizardGrade('10th Grade')">10th Grade</button>
            <button type="button" class="wizard-chip" onclick="selectWizardGrade('12th Grade')">12th Grade</button>
            <button type="button" class="wizard-chip" onclick="selectWizardGrade('University/College')">University / College</button>
            <button type="button" class="wizard-chip" onclick="selectWizardGrade('Professional/Expert')">Professional / Expert</button>
        </div>
        <div class="wizard-input-wrapper" style="margin-top: 14px; display: flex; gap: 8px;">
            <input type="text" class="wizard-text-input" id="wizardGradeInput" placeholder="Or type another grade level..." onkeydown="handleWizardGradeKeydown(event)" style="flex: 1; padding: 10px 14px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.08); background: rgba(0,0,0,0.2); color: white; font-size: 13px;">
            <button type="button" class="btn btn-primary" onclick="submitCustomGrade()" style="padding: 8px 16px;"><i class="fas fa-paper-plane"></i></button>
        </div>
    `;
    appendAssistantMessage(htmlContent);
}

window.selectWizardGrade = selectWizardGrade;
window.submitCustomGrade = submitCustomGrade;
window.handleWizardGradeKeydown = handleWizardGradeKeydown;

function selectWizardGrade(grade) {
    wizardState.class_grade = grade;
    appendUserMessage(grade);
    wizardState.step = 3;
    setTimeout(renderWizardStep3TopicPdf, 600);
}

function submitCustomGrade() {
    const input = document.getElementById('wizardGradeInput');
    const value = input ? input.value.trim() : '';
    if (!value) return;
    selectWizardGrade(value);
}

function handleWizardGradeKeydown(event) {
    if (event.key === 'Enter') {
        event.preventDefault();
        submitCustomGrade();
    }
}

// Step 3: Detailed Topic or PDF Upload
function renderWizardStep3TopicPdf() {
    updateWizardProgress();
    const htmlContent = `
        Perfect! Now let's specify the detailed syllabus or chapters. <br><br>
        <strong>What specific topic or chapter should we cover?</strong><br>
        Alternatively, you can <strong>upload a syllabus/notes PDF document</strong>, and I will analyze it to generate content-specific conceptual questions directly from it!
        
        <div class="sa-textarea-wrapper" style="margin-top: 14px;">
            <input type="text" class="wizard-text-input" id="wizardTopicInput" placeholder="e.g., Photosynthesis reactants, Newton's second law, Python lists..." style="width: 100%; padding: 12px 14px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.08); background: rgba(0,0,0,0.2); color: white; font-size: 13px; margin-bottom: 12px;">
            <button type="button" class="btn btn-primary btn-full" onclick="submitWizardTopic()"><i class="fas fa-arrow-right"></i> Use this Topic</button>
        </div>

        <div style="margin: 16px 0; text-align: center; color: #64748b; font-size: 12px; font-weight: 600;">— OR UPLOAD DOCUMENT —</div>
        
        <div class="pdf-drag-drop-zone" id="wizardPdfZone" onclick="triggerWizardPdfUpload()">
            <i class="fas fa-file-pdf" style="font-size: 32px; color: #f87171;"></i>
            <span style="font-size: 13px; color: #cbd5e1; font-weight: 500;">Click to upload or drag & drop a PDF file here</span>
            <span style="font-size: 11px; color: #64748b;">Maximum size: 10MB</span>
            <input type="file" id="wizardPdfInput" accept=".pdf" onchange="handleWizardPdfUpload(event)" style="display: none;">
        </div>
    `;
    appendAssistantMessage(htmlContent);
    setupWizardDragAndDrop();
}

window.triggerWizardPdfUpload = triggerWizardPdfUpload;
window.submitWizardTopic = submitWizardTopic;
window.handleWizardPdfUpload = handleWizardPdfUpload;
window.confirmPdfTopics = confirmPdfTopics;

function triggerWizardPdfUpload() {
    const input = document.getElementById('wizardPdfInput');
    if (input) input.click();
}

function setupWizardDragAndDrop() {
    setTimeout(() => {
        const zone = document.getElementById('wizardPdfZone');
        if (!zone) return;
        
        ['dragenter', 'dragover'].forEach(eventName => {
            zone.addEventListener(eventName, (e) => {
                e.preventDefault();
                zone.classList.add('dragover');
            }, false);
        });
        
        ['dragleave', 'drop'].forEach(eventName => {
            zone.addEventListener(eventName, (e) => {
                e.preventDefault();
                zone.classList.remove('dragover');
            }, false);
        });
        
        zone.addEventListener('drop', (e) => {
            const dt = e.dataTransfer;
            const files = dt.files;
            if (files && files.length > 0) {
                handleWizardPdfUpload({ target: { files: files } });
            }
        }, false);
    }, 200);
}

function submitWizardTopic() {
    const input = document.getElementById('wizardTopicInput');
    const value = input ? input.value.trim() : '';
    if (!value) {
        showToast('Please enter a topic or upload a PDF', 'error');
        return;
    }
    wizardState.topic = value;
    appendUserMessage(`Topic: ${value}`);
    wizardState.step = 4;
    setTimeout(renderWizardStep4Type, 600);
}

async function handleWizardPdfUpload(event) {
    const file = event.target.files[0];
    if (!file || !file.name.toLowerCase().endsWith('.pdf')) {
        showToast('Please upload a valid PDF file', 'error');
        return;
    }
    
    wizardState.pdf_file = file;
    
    // Show loading state in wizard chat
    const loadingId = appendAssistantMessage(`
        <div style="display: flex; align-items: center; gap: 8px; color: #94a3b8;">
            <i class="fas fa-spinner fa-spin"></i> Helena is performing a deep syllabus analysis of <strong>${escapeHtml(file.name)}</strong>...
        </div>
    `);
    
    try {
        const result = await API.extractPDFTopics(file);
        wizardState.pdf_hash = result.content_hash;
        wizardState.topic = `PDF: ${result.title}`;
        
        // Remove loading state
        const loadingEl = document.getElementById(loadingId);
        if (loadingEl) loadingEl.remove();
        
        if (!result.topics || result.topics.length === 0) {
            appendAssistantMessage(`
                Analysis complete! I couldn't extract specific chapters automatically, so I will quiz you on the general PDF content.<br><br>
                Let's move on to selecting the quiz structure.
            `);
            wizardState.step = 4;
            setTimeout(renderWizardStep4Type, 1200);
            return;
        }
        
        // Render checklist of topics
        const topicsChecklist = result.topics.map((t, idx) => `
            <label style="display: flex; align-items: center; gap: 8px; padding: 8px 12px; background: rgba(255,255,255,0.02); border: 1px solid rgba(255,255,255,0.05); border-radius: 8px; color: #cbd5e1; font-size: 13px; cursor: pointer; transition: all 0.2s;" onmouseover="this.style.background='rgba(255,255,255,0.06)'" onmouseout="this.style.background='rgba(255,255,255,0.02)'">
                <input type="checkbox" name="wizardSelectedTopics" value="${escapeHtml(t)}" checked style="accent-color: var(--primary); cursor: pointer;">
                <span style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 180px;" title="${escapeHtml(t)}">${escapeHtml(t)}</span>
            </label>
        `).join('');
        
        appendAssistantMessage(`
            I've analyzed <strong>${escapeHtml(file.name)}</strong> and extracted these syllabus topics. <br>
            Please <strong>select the topics/chapters</strong> you want to include in the quiz:
            
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px; margin-top: 14px; max-height: 180px; overflow-y: auto; padding: 8px; background: rgba(0,0,0,0.15); border-radius: 8px;">
                ${topicsChecklist}
            </div>
            
            <div style="display: flex; gap: 8px; margin-top: 14px;">
                <button type="button" class="btn btn-secondary" onclick="toggleSelectAllPdfTopics()"><i class="fas fa-check-double"></i> Toggle All</button>
                <button type="button" class="btn btn-primary" onclick="confirmPdfTopics()" style="flex: 1;"><i class="fas fa-clipboard-check"></i> Confirm Selection</button>
            </div>
        `);
        
    } catch (error) {
        const loadingEl = document.getElementById(loadingId);
        if (loadingEl) loadingEl.remove();
        showToast('Failed to analyze PDF: ' + error.message, 'error');
        appendAssistantMessage(`Failed to analyze the PDF syllabus. Please try writing in your topics manually or re-upload the file.`);
    }
}

function toggleSelectAllPdfTopics() {
    const checkboxes = document.querySelectorAll('input[name="wizardSelectedTopics"]');
    if (!checkboxes || checkboxes.length === 0) return;
    const allChecked = Array.from(checkboxes).every(cb => cb.checked);
    checkboxes.forEach(cb => cb.checked = !allChecked);
}

function confirmPdfTopics() {
    const checked = document.querySelectorAll('input[name="wizardSelectedTopics"]:checked');
    const selected = Array.from(checked).map(cb => cb.value);
    
    if (selected.length === 0) {
        showToast('Please select at least one topic chapter', 'error');
        return;
    }
    
    wizardState.selected_topics = selected;
    appendUserMessage(`Selected ${selected.length} topics/chapters from PDF.`);
    wizardState.step = 4;
    setTimeout(renderWizardStep4Type, 600);
}

// Step 4: Quiz Type Selection
function renderWizardStep4Type() {
    updateWizardProgress();
    const htmlContent = `
        Brilliant! Now, <strong>what type of questions should I generate?</strong><br>
        I support multiple academic formats depending on how you want to be tested:
        
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 14px;">
            <div class="wizard-chip" onclick="selectWizardType('mcq')" style="display: flex; flex-direction: column; align-items: flex-start; gap: 6px; padding: 14px; text-align: left; height: auto;">
                <div style="font-weight: 600; color: white;"><i class="fas fa-list-ul" style="color: var(--primary);"></i> Multiple Choice</div>
                <div style="font-size: 11px; color: #94a3b8;">Standard 4 options (A-D) with detailed explanations.</div>
            </div>
            <div class="wizard-chip" onclick="selectWizardType('true_false')" style="display: flex; flex-direction: column; align-items: flex-start; gap: 6px; padding: 14px; text-align: left; height: auto;">
                <div style="font-weight: 600; color: white;"><i class="fas fa-toggle-on" style="color: #10b981;"></i> True / False</div>
                <div style="font-size: 11px; color: #94a3b8;">Fact verification and rapid conceptual review.</div>
            </div>
            <div class="wizard-chip" onclick="selectWizardType('short_answer')" style="display: flex; flex-direction: column; align-items: flex-start; gap: 6px; padding: 14px; text-align: left; height: auto; grid-column: 1/-1;">
                <div style="font-weight: 600; color: white;"><i class="fas fa-keyboard" style="color: #fbbf24;"></i> Conceptual Short Answer (AI Graded)</div>
                <div style="font-size: 11px; color: #94a3b8;">Type your explanations in detail. Graded in real-time by AI with personalized constructive feedback!</div>
            </div>
            <div class="wizard-chip" onclick="selectWizardType('mixed')" style="display: flex; flex-direction: column; align-items: flex-start; gap: 6px; padding: 14px; text-align: left; height: auto; grid-column: 1/-1;">
                <div style="font-weight: 600; color: white;"><i class="fas fa-cubes" style="color: #a855f7;"></i> Mixed Formats</div>
                <div style="font-size: 11px; color: #94a3b8;">A balanced mix of MCQs, True/False, and Short Answer questions.</div>
            </div>
        </div>
    `;
    appendAssistantMessage(htmlContent);
}

window.selectWizardType = selectWizardType;

function selectWizardType(type) {
    wizardState.quiz_type = type;
    const label = type === 'mcq' ? 'Multiple Choice' : type === 'true_false' ? 'True / False' : type === 'short_answer' ? 'Conceptual Short Answer' : 'Mixed Formats';
    appendUserMessage(label);
    wizardState.step = 5;
    setTimeout(renderWizardStep5Difficulty, 600);
}

// Step 5: Difficulty level
function renderWizardStep5Difficulty() {
    updateWizardProgress();
    const htmlContent = `
        Understood! Let's choose the difficulty level.<br>
        <strong>What difficulty fits your goals today?</strong>
        
        <div style="display: flex; flex-direction: column; gap: 8px; margin-top: 14px;">
            <button type="button" class="wizard-chip" onclick="selectWizardDifficulty('easy')" style="justify-content: space-between; width: 100%;">
                <span><i class="fas fa-angle-double-right" style="color: #34d399;"></i> Easy</span>
                <span style="font-size: 11px; color: #64748b;">Basic terms & recall</span>
            </button>
            <button type="button" class="wizard-chip" onclick="selectWizardDifficulty('medium')" style="justify-content: space-between; width: 100%;">
                <span><i class="fas fa-play" style="color: #60a5fa;"></i> Medium</span>
                <span style="font-size: 11px; color: #64748b;">Standard application & exercises</span>
            </button>
            <button type="button" class="wizard-chip" onclick="selectWizardDifficulty('hard')" style="justify-content: space-between; width: 100%;">
                <span><i class="fas fa-angle-double-up" style="color: #fbbf24;"></i> Hard</span>
                <span style="font-size: 11px; color: #64748b;">Detailed analysis & problem-solving</span>
            </button>
            <button type="button" class="wizard-chip" onclick="selectWizardDifficulty('expert')" style="justify-content: space-between; width: 100%;">
                <span><i class="fas fa-crown" style="color: #ec4899;"></i> Expert</span>
                <span style="font-size: 11px; color: #64748b;">Highly rigorous, technical & conceptual challenges</span>
            </button>
            <button type="button" class="wizard-chip" onclick="selectWizardDifficulty('adaptive')" style="justify-content: space-between; width: 100%; border-color: rgba(99,102,241,0.3); background: rgba(99,102,241,0.05);">
                <span><i class="fas fa-brain" style="color: #a855f7;"></i> Adaptive AI (AI Recommended)</span>
                <span style="font-size: 11px; color: #818cf8; font-weight: 600;">Starts Medium, auto-adapts dynamically to your history & weak areas!</span>
            </button>
        </div>
    `;
    appendAssistantMessage(htmlContent);
}

window.selectWizardDifficulty = selectWizardDifficulty;

function selectWizardDifficulty(difficulty) {
    wizardState.difficulty = difficulty;
    const label = difficulty.charAt(0).toUpperCase() + difficulty.slice(1);
    appendUserMessage(label + ' Difficulty');
    wizardState.step = 6;
    setTimeout(renderWizardStep6Questions, 600);
}

// Step 6: Questions Count Selection
function renderWizardStep6Questions() {
    updateWizardProgress();
    const htmlContent = `
        Perfectly tuned! Finally, <strong>how many questions should we generate?</strong>
        <div class="wizard-options-grid" style="margin-top: 14px;">
            <button type="button" class="wizard-chip" onclick="selectWizardQuestions(5)">5 Questions</button>
            <button type="button" class="wizard-chip selected" onclick="selectWizardQuestions(10)">10 Questions</button>
            <button type="button" class="wizard-chip" onclick="selectWizardQuestions(15)">15 Questions</button>
            <button type="button" class="wizard-chip" onclick="selectWizardQuestions(20)">20 Questions</button>
        </div>
    `;
    appendAssistantMessage(htmlContent);
}

window.selectWizardQuestions = selectWizardQuestions;

function selectWizardQuestions(num) {
    wizardState.num_questions = num;
    appendUserMessage(`${num} Questions`);
    wizardState.step = 7;
    setTimeout(startWizardQuiz, 600);
}

// Start Quiz Generation
async function startWizardQuiz() {
    updateWizardProgress();
    
    // Add custom glowing loading card
    const loadingId = appendAssistantMessage(`
        <div style="display: flex; flex-direction: column; gap: 10px; align-items: center; padding: 12px; text-align: center;">
            <div class="wizard-header-logo" style="margin-bottom: 8px;">
                <i class="fas fa-brain"></i>
            </div>
            <div style="font-weight: 600; color: white;">Helena is architecting your custom quiz...</div>
            <div style="font-size: 12px; color: #94a3b8; display: flex; flex-direction: column; gap: 4px;">
                <span>• Detecting core formulas & definitions...</span>
                <span>• Evenly covering complete topic materials...</span>
                <span>• Aligning rigor to ${escapeHtml(wizardState.class_grade)} level...</span>
            </div>
        </div>
    `);
    
    try {
        console.info('[Quiz] Generation request sent', {
            subject: wizardState.subject,
            class_grade: wizardState.class_grade,
            quiz_type: wizardState.quiz_type,
            num_questions: wizardState.num_questions,
            difficulty: wizardState.difficulty,
            has_pdf: Boolean(wizardState.pdf_file),
            selected_topics: wizardState.selected_topics?.length || 0,
        });
        let quiz;
        if (wizardState.pdf_file) {
            if (wizardState.pdf_hash && wizardState.selected_topics.length > 0) {
                quiz = await API.generateQuizFromPDFTopic(
                    wizardState.pdf_hash,
                    wizardState.selected_topics,
                    wizardState.subject,
                    wizardState.class_grade,
                    wizardState.quiz_type,
                    wizardState.num_questions,
                    wizardState.difficulty
                );
            } else {
                quiz = await API.generateQuizFromPDF(
                    wizardState.pdf_file,
                    wizardState.subject,
                    wizardState.class_grade,
                    wizardState.quiz_type,
                    wizardState.num_questions,
                    wizardState.difficulty
                );
            }
        } else {
            quiz = await API.generateQuiz(
                wizardState.subject,
                wizardState.class_grade,
                wizardState.quiz_type,
                wizardState.topic,
                wizardState.num_questions,
                wizardState.difficulty
            );
        }

        console.info('[Quiz] Generation response received', quiz);
        validateGeneratedQuiz(quiz);
        
        currentQuiz = quiz;

        // Start attempt
        const attempt = await API.startQuiz(quiz.id);
        currentAttemptId = attempt.attempt_id;
        sessionDifficulty = attempt.session_difficulty || wizardState.difficulty || 'medium';
        isAdaptiveQuiz = attempt.adaptive_mode || wizardState.difficulty === 'adaptive';
        currentQuestionIndex = 0;
        userAnswers = {};
        quizAnswered = {};

        // Transition views
        document.getElementById('quizGenerator').style.display = 'none';
        document.getElementById('activeQuiz').style.display = 'block';
        document.getElementById('quizResults').style.display = 'none';

        document.getElementById('quizTitle').textContent = quiz.title;
        updateAdaptiveBadge();
        renderQuestion();
        showToast('Quiz generated successfully!', 'success');
        
    } catch (error) {
        const message = getReadableQuizError(error);
        console.error('[Quiz] Generation failed', {
            error,
            message,
            wizardState: {
                subject: wizardState.subject,
                class_grade: wizardState.class_grade,
                quiz_type: wizardState.quiz_type,
                difficulty: wizardState.difficulty,
                has_pdf: Boolean(wizardState.pdf_file),
            },
        });
        showToast(`Failed to generate quiz: ${message}`, 'error');
        // Remove loading state and let them try again
        const loadingEl = document.getElementById(loadingId);
        if (loadingEl) loadingEl.remove();
        
        appendAssistantMessage(`
            Oh dear, I encountered an error creating your quiz: <em>${escapeHtml(message)}</em><br><br>
            Please check your connection or choose another topic to try again!
        `);
        wizardState.step = 3;
        setTimeout(renderWizardStep3TopicPdf, 1500);
    }
}

function getReadableQuizError(error) {
    const fallback = 'Failed to generate quiz.';
    if (typeof API !== 'undefined' && typeof API.normalizeErrorMessage === 'function') {
        return API.normalizeErrorMessage(error, fallback);
    }
    if (!error) return fallback;
    if (typeof error === 'string') return error;
    if (error.message && error.message !== '[object Object]') return error.message;
    if (error.data?.message) return error.data.message;
    if (error.data?.detail?.message) return error.data.detail.message;
    return fallback;
}

function validateGeneratedQuiz(quiz) {
    if (!quiz || typeof quiz !== 'object') {
        console.error('[Quiz] Invalid response received: response is not an object', quiz);
        throw new Error('Invalid response received.');
    }
    if (!quiz.id) {
        console.error('[Quiz] Invalid response received: missing quiz id', quiz);
        throw new Error('Invalid response received.');
    }
    if (!Array.isArray(quiz.questions) || quiz.questions.length === 0) {
        console.error('[Quiz] Invalid response received: missing questions', quiz);
        throw new Error('Invalid response received.');
    }
}

// Active Quiz Rendering & Interaction
function renderQuestion() {
    if (!currentQuiz || !currentQuiz.questions) return;

    const total = currentQuiz.questions.length;
    const question = currentQuiz.questions[currentQuestionIndex];
    const q_type = question.question_type || 'mcq';

    // Update progress
    document.getElementById('quizProgressFill').style.width =
        ((currentQuestionIndex + 1) / total * 100) + '%';
    const counterEl = document.getElementById('quizCounter');
    if (counterEl) {
        counterEl.textContent = `Question ${currentQuestionIndex + 1} of ${total}`;
    }

    // Update navigation buttons
    const prevBtn = document.getElementById('quizPrevBtn');
    const nextBtn = document.getElementById('quizNextBtn');

    prevBtn.disabled = currentQuestionIndex === 0;

    if (currentQuestionIndex === total - 1) {
        nextBtn.innerHTML = '<i class="fas fa-check"></i> Finish Quiz';
        nextBtn.onclick = submitQuizEarly;
    } else {
        nextBtn.innerHTML = 'Next <i class="fas fa-arrow-right"></i>';
        nextBtn.onclick = nextQuestion;
    }

    const answered = quizAnswered[question.id];
    const selectedAnswer = userAnswers[question.id];

    // Build Difficulty Tag
    const diff = question.difficulty_tag || currentQuiz.difficulty || 'medium';
    const diffClass = `tag-${diff.toLowerCase()}`;
    const diffTagHtml = `<span class="difficulty-tag ${diffClass}"><i class="fas fa-shield-halved"></i> ${diff}</span>`;

    let contentHtml = '';

    if (q_type === 'mcq' || q_type === 'true_false') {
        const optionKeys = q_type === 'mcq' ? ['A', 'B', 'C', 'D'] : ['A', 'B'];
        const optionsHtml = optionKeys.map(opt => {
            const optionText = question[`option_${opt.toLowerCase()}`];
            let extraClass = '';

            if (answered) {
                if (opt === answered.correct_answer) {
                    extraClass = 'correct';
                } else if (opt === selectedAnswer && !answered.is_correct && opt !== answered.correct_answer) {
                    extraClass = 'incorrect';
                }
            } else if (opt === selectedAnswer) {
                extraClass = 'selected';
            }

            const clickHandler = answered ? '' : `onclick="selectOption('${opt}', ${question.id})"`;

            return `
                <div class="quiz-option ${extraClass}" ${clickHandler}>
                    <div class="quiz-option-label">${opt}</div>
                    <span>${escapeHtml(optionText)}</span>
                </div>
            `;
        }).join('');

        let explanationHtml = '';
        if (answered) {
            const hintText = answered.tutor_hint || answered.explanation;
            if (hintText) {
                const label = answered.is_correct ? "Helena's Note" : "Helena's Explanation";
                explanationHtml = `
                    <div class="quiz-explanation show ${answered.is_correct ? '' : 'incorrect-feedback'}">
                        <strong>💡 ${label}:</strong> ${escapeHtml(hintText)}
                    </div>
                `;
            }
        }

        contentHtml = `
            ${diffTagHtml}
            <div class="quiz-question-text">${escapeHtml(question.question_text)}</div>
            <div class="quiz-options">${optionsHtml}</div>
            ${explanationHtml}
        `;

    } else if (q_type === 'short_answer') {
        // Conceptual Short Answer Question Format
        let saInputHtml = '';
        let saFeedbackHtml = '';

        if (answered) {
            const gradeClass = answered.is_correct ? 'correct' : 'incorrect';
            const gradeIcon = answered.is_correct ? 'fa-check-circle' : 'fa-triangle-exclamation';
            const gradeLabel = answered.is_correct ? 'Conceptually Correct' : 'Let\'s review this';

            saInputHtml = `
                <div class="sa-textarea-wrapper">
                    <textarea class="sa-textarea" disabled>${escapeHtml(selectedAnswer || '')}</textarea>
                </div>
            `;

            saFeedbackHtml = `
                <div style="margin-top: 18px; padding: 18px; background: rgba(30, 41, 59, 0.4); border: 1px solid rgba(255,255,255,0.06); border-radius: 12px;">
                    <div class="sa-eval-badge ${gradeClass}">
                        <i class="fas ${gradeIcon}"></i> ${gradeLabel}
                    </div>
                    <div class="sa-feedback-text" id="saTypewriterFeedback_${question.id}">${escapeHtml(answered.explanation)}</div>
                </div>
            `;
        } else {
            saInputHtml = `
                <div class="sa-textarea-wrapper">
                    <textarea class="sa-textarea" id="saInput_${question.id}" placeholder="Type your answer in detail. Cover core scientific concepts, formulas, or relationships..." oninput="updateSaTextareaLength(this, ${question.id})"></textarea>
                    <div class="sa-char-count" id="saCharCount_${question.id}">0 / 1000 characters</div>
                </div>
                <div style="margin-top: 14px; text-align: right;">
                    <button class="btn btn-primary" id="saSubmitBtn_${question.id}" onclick="submitShortAnswer(${question.id})" style="padding: 10px 24px;"><i class="fas fa-paper-plane"></i> Submit Answer</button>
                </div>
            `;
        }

        contentHtml = `
            ${diffTagHtml}
            <div class="quiz-question-text">${escapeHtml(question.question_text)}</div>
            ${saInputHtml}
            ${saFeedbackHtml}
        `;
    }

    document.getElementById('quizQuestionCard').innerHTML = contentHtml;
    
    // Auto-grade typewriter text effect
    if (answered && q_type === 'short_answer') {
        const textElement = document.getElementById(`saTypewriterFeedback_${question.id}`);
        if (textElement && !textElement.dataset.typewriterRun) {
            textElement.dataset.typewriterRun = "true";
            const rawText = answered.explanation;
            textElement.textContent = "";
            let idx = 0;
            
            function typeNext() {
                if (idx < rawText.length) {
                    textElement.textContent += rawText.charAt(idx);
                    idx++;
                    setTimeout(typeNext, 12);
                }
            }
            typeNext();
        }
    }
}

window.updateSaTextareaLength = updateSaTextareaLength;
window.submitShortAnswer = submitShortAnswer;

function updateSaTextareaLength(textarea, qId) {
    const len = textarea.value.length;
    const counter = document.getElementById(`saCharCount_${qId}`);
    if (counter) counter.textContent = `${len} / 1000 characters`;
}

async function selectOption(option, questionId) {
    if (quizAnswered[questionId]) return;
    userAnswers[questionId] = option;

    try {
        const result = await API.submitAnswer(currentAttemptId, questionId, option);
        quizAnswered[questionId] = result;
        if (result.session_difficulty) {
            sessionDifficulty = result.session_difficulty;
            updateAdaptiveBadge();
        }
        renderQuestion();
    } catch (error) {
        showToast('Failed to submit answer: ' + error.message, 'error');
    }
}

async function submitShortAnswer(questionId) {
    const textarea = document.getElementById(`saInput_${questionId}`);
    const btn = document.getElementById(`saSubmitBtn_${questionId}`);
    const textAnswer = textarea ? textarea.value.trim() : '';

    if (!textAnswer || textAnswer.length < 5) {
        showToast('Please write a slightly longer response to submit', 'error');
        return;
    }

    if (textarea) textarea.disabled = true;
    if (btn) {
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Helena is grading your response...';
    }

    try {
        userAnswers[questionId] = textAnswer;
        const result = await API.submitAnswer(currentAttemptId, questionId, null, textAnswer);
        quizAnswered[questionId] = result;
        if (result.session_difficulty) {
            sessionDifficulty = result.session_difficulty;
            updateAdaptiveBadge();
        }
        renderQuestion();
    } catch (error) {
        showToast('Grading request failed: ' + error.message, 'error');
        if (textarea) textarea.disabled = false;
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-paper-plane"></i> Submit Answer';
        }
    }
}

// Navigation Handlers
function nextQuestion() {
    if (!currentQuiz) return;
    const question = currentQuiz.questions[currentQuestionIndex];
    if (!userAnswers[question.id]) {
        showToast('Please select or submit an answer first', 'error');
        return;
    }
    if (currentQuestionIndex < currentQuiz.questions.length - 1) {
        currentQuestionIndex++;
        renderQuestion();
    }
}

function prevQuestion() {
    if (currentQuestionIndex > 0) {
        currentQuestionIndex--;
        renderQuestion();
    }
}

async function submitQuizEarly() {
    if (!currentQuiz || !currentQuiz.questions) return;
    
    const total = currentQuiz.questions.length;
    const answeredCount = Object.keys(userAnswers).length;
    
    if (answeredCount < total) {
        const confirmSubmit = confirm(`You have answered ${answeredCount} out of ${total} questions. Are you sure you want to finish the quiz?`);
        if (!confirmSubmit) return;
    }
    
    try {
        const btn = document.getElementById('quizSubmitBtn');
        if (btn) btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Submitting...';
        
        const results = await API.completeQuiz(currentAttemptId);
        
        if (typeof syncHelenaIntelligence === 'function') {
            syncHelenaIntelligence();
        }
        
        showQuizResults(results);
        loadQuizAnalytics();
    } catch (error) {
        showToast('Failed to complete quiz: ' + error.message, 'error');
        const btn = document.getElementById('quizSubmitBtn');
        if (btn) btn.innerHTML = '<i class="fas fa-check-circle"></i> Submit Quiz';
    }
}

// Show Quiz Results
async function showQuizResults(results) {
    document.getElementById('activeQuiz').style.display = 'none';
    document.getElementById('quizResults').style.display = 'block';

    const score = Math.round(results.score);
    let grade, iconClass, emoji;

    if (score >= 80) {
        grade = 'great';
        emoji = '🎉';
        iconClass = 'great';
    } else if (score >= 50) {
        grade = 'good';
        emoji = '👍';
        iconClass = 'good';
    } else {
        grade = 'poor';
        emoji = '💪';
        iconClass = 'poor';
    }

    const gradeIcon = score >= 80 ? 'fa-trophy' : score >= 50 ? 'fa-star' : 'fa-book';

    // Get Helena's personalized feedback
    let helenaFeedback = '';
    if (typeof getHelenaQuizFeedback === 'function') {
        try {
            const feedbackMsg = await getHelenaQuizFeedback(
                score,
                currentQuiz.topic || currentQuiz.subject,
                results.personalized_feedback
            );
            helenaFeedback = `
                <div style="margin-top: 24px; padding: 20px; background: rgba(99, 102, 241, 0.1); border: 1px solid rgba(99, 102, 241, 0.2); border-radius: 12px;">
                    <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
                        <div style="width: 40px; height: 40px; border-radius: 50%; background: linear-gradient(135deg, #6366f1, #a855f7); display: flex; align-items: center; justify-content: center; color: white; font-size: 18px;">
                            <i class="fas fa-graduation-cap"></i>
                        </div>
                        <div>
                            <div style="font-size: 14px; font-weight: 600; color: #f1f5f9;">Helena's Feedback</div>
                            <div style="font-size: 12px; color: #94a3b8;">Your AI Mentor</div>
                        </div>
                    </div>
                    <p style="margin: 0; color: #cbd5e1; font-size: 14px; line-height: 1.6;">${escapeHtml(feedbackMsg)}</p>
                </div>
            `;
        } catch (e) {
            console.warn('Could not load Helena feedback:', e);
        }
    }

    document.getElementById('quizResults').innerHTML = `
        <div class="results-card">
            <div class="results-icon ${iconClass}">
                <i class="fas ${gradeIcon}"></i>
            </div>
            <div class="results-score ${grade}">${score}%</div>
            <div class="results-label">${emoji} ${getScoreMessage(score)}</div>
            <div class="results-stats">
                <div class="results-stat">
                    <span class="results-stat-value" style="color: var(--success);">
                        ${results.correct_answers}
                    </span>
                    <div class="results-stat-label">Correct</div>
                </div>
                <div class="results-stat">
                    <span class="results-stat-value" style="color: var(--danger);">
                        ${results.total_questions - results.correct_answers}
                    </span>
                    <div class="results-stat-label">Incorrect</div>
                </div>
                <div class="results-stat">
                    <span class="results-stat-value">${results.total_questions}</span>
                    <div class="results-stat-label">Total</div>
                </div>
            </div>
            ${helenaFeedback}
            ${results.weak_subtopics && results.weak_subtopics.length ? `
                <div style="margin-top: 16px; padding: 14px; background: rgba(239,68,68,0.08); border: 1px solid rgba(239,68,68,0.2); border-radius: 10px;">
                    <div style="font-size: 13px; font-weight: 600; color: #fca5a5; margin-bottom: 8px;"><i class="fas fa-bullseye"></i> Topics to Review</div>
                    <div style="display: flex; flex-wrap: wrap; gap: 6px;">
                        ${results.weak_subtopics.map(t => `<span style="font-size: 12px; padding: 4px 10px; background: rgba(0,0,0,0.2); border-radius: 6px; color: #e2e8f0;">${escapeHtml(t)}</span>`).join('')}
                    </div>
                </div>
            ` : ''}
            <div class="results-actions">
                <button class="btn btn-primary" onclick="backToQuizGenerator()">
                    <i class="fas fa-plus"></i> New Quiz
                </button>
                <button class="btn btn-secondary" onclick="showSection('dashboard')">
                    <i class="fas fa-chart-line"></i> View Progress
                </button>
            </div>
        </div>
    `;
}

function getScoreMessage(score) {
    if (score >= 90) return 'Excellent! You\'re a master!';
    if (score >= 80) return 'Great job! Keep it up!';
    if (score >= 70) return 'Good work! Almost there!';
    if (score >= 50) return 'Nice try! Keep learning!';
    return 'Don\'t give up! Practice makes perfect!';
}

function backToQuizGenerator() {
    document.getElementById('quizGenerator').style.display = 'block';
    document.getElementById('activeQuiz').style.display = 'none';
    document.getElementById('quizResults').style.display = 'none';
    currentQuiz = null;
    currentAttemptId = null;
    sessionDifficulty = 'medium';
    isAdaptiveQuiz = false;
    initQuizWizard();
    loadQuizAnalytics();
}

async function loadQuizHistory() {
    try {
        const history = await API.getQuizHistory();
        renderQuizHistory(history);
    } catch (error) {
        console.error('Failed to load quiz history:', error);
    }
}

function renderQuizHistory(history) {
    const container = document.getElementById('quizHistoryList');

    if (!history || history.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-clipboard-list"></i>
                <p>No quiz attempts yet. Generate your first quiz!</p>
            </div>
        `;
        return;
    }

    container.innerHTML = history.map(item => {
        const score = Math.round(item.score);
        const scoreClass = score >= 80 ? 'high' : score >= 50 ? 'medium' : 'low';
        const date = new Date(item.completed_at).toLocaleDateString('en-US', {
            month: 'short', day: 'numeric', year: 'numeric'
        });

        return `
            <div class="quiz-history-item">
                <div class="quiz-info-left">
                    <span class="quiz-title">${escapeHtml(item.quiz_title)}</span>
                    <span class="quiz-date">${date} • ${item.correct_answers}/${item.total_questions} correct</span>
                </div>
                <span class="quiz-score-badge ${scoreClass}">${score}%</span>
            </div>
        `;
    }).join('');
}

// Conversational Typewriter & Message Append Helpers
function appendAssistantMessage(text) {
    const container = document.getElementById('wizardChatContainer');
    if (!container) return null;
    
    const msgId = 'assistant-msg-' + Math.random().toString(36).substr(2, 9);
    
    const messageDiv = document.createElement('div');
    messageDiv.className = 'wizard-message assistant';
    messageDiv.id = msgId;
    messageDiv.innerHTML = `
        <div class="wizard-avatar"><i class="fas fa-graduation-cap"></i></div>
        <div class="wizard-bubble-wrapper">
            <div class="wizard-bubble">
                ${text}
            </div>
        </div>
    `;
    
    container.appendChild(messageDiv);
    scrollWizardChatBottom();
    return msgId;
}

function appendUserMessage(text) {
    const container = document.getElementById('wizardChatContainer');
    if (!container) return;
    
    const messageDiv = document.createElement('div');
    messageDiv.className = 'wizard-message user';
    messageDiv.innerHTML = `
        <div class="wizard-avatar"><i class="fas fa-user"></i></div>
        <div class="wizard-bubble-wrapper">
            <div class="wizard-bubble">
                ${escapeHtml(text)}
            </div>
        </div>
    `;
    
    container.appendChild(messageDiv);
    scrollWizardChatBottom();
}

function scrollWizardChatBottom() {
    const container = document.getElementById('wizardChatContainer');
    if (container) {
        container.scrollTop = container.scrollHeight;
    }
}

function updateAdaptiveBadge() {
    const badge = document.getElementById('quizAdaptiveBadge');
    if (!badge) return;
    if (isAdaptiveQuiz) {
        badge.style.display = 'inline-flex';
        badge.innerHTML = `<i class="fas fa-brain"></i> Adaptive: <strong>${escapeHtml(sessionDifficulty)}</strong>`;
    } else {
        badge.style.display = 'none';
    }
}

async function loadQuizAnalytics() {
    const container = document.getElementById('quizAnalyticsPanel');
    if (!container) return;
    try {
        const data = await API.getQuizAnalytics();
        renderQuizAnalytics(data, container);
    } catch (error) {
        console.warn('Quiz analytics unavailable:', error);
    }
}

function renderQuizAnalytics(data, container) {
    if (!data || data.total_quizzes === 0) {
        container.innerHTML = `
            <p style="font-size: 13px; color: #94a3b8; margin: 0;">
                Complete a quiz to see topic-wise performance analytics here.
            </p>
        `;
        return;
    }

    const weakHtml = (data.weak_topics || []).slice(0, 5).map(t => `
        <div style="display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid rgba(255,255,255,0.05); font-size: 13px;">
            <span style="color: #e2e8f0;">${escapeHtml(t.topic)}</span>
            <span style="color: #f87171;">${Math.round(t.avg_score)}%</span>
        </div>
    `).join('') || '<p style="font-size: 12px; color: #64748b;">No weak areas yet — great job!</p>';

    const strongHtml = (data.strong_topics || []).slice(0, 3).map(t => `
        <span style="font-size: 12px; padding: 4px 10px; background: rgba(16,185,129,0.15); color: #6ee7b7; border-radius: 6px;">${escapeHtml(t.topic)}</span>
    `).join('') || '';

    container.innerHTML = `
        <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin-bottom: 14px;">
            <div style="padding: 12px; background: rgba(99,102,241,0.1); border-radius: 8px; text-align: center;">
                <div style="font-size: 22px; font-weight: 700; color: white;">${data.total_quizzes}</div>
                <div style="font-size: 11px; color: #94a3b8;">Quizzes Taken</div>
            </div>
            <div style="padding: 12px; background: rgba(16,185,129,0.1); border-radius: 8px; text-align: center;">
                <div style="font-size: 22px; font-weight: 700; color: #6ee7b7;">${Math.round(data.overall_avg_score)}%</div>
                <div style="font-size: 11px; color: #94a3b8;">Average Score</div>
            </div>
        </div>
        ${strongHtml ? `<div style="margin-bottom: 12px;"><div style="font-size: 12px; color: #94a3b8; margin-bottom: 6px;">Strong Topics</div><div style="display: flex; flex-wrap: wrap; gap: 6px;">${strongHtml}</div></div>` : ''}
        <div style="font-size: 12px; color: #94a3b8; margin-bottom: 6px;">Areas Needing Review</div>
        ${weakHtml}
    `;
}

function updateWizardProgress() {
    const fill = document.getElementById('wizardProgressFill');
    if (!fill) return;
    const progressWidth = (wizardState.step / 7) * 100;
    fill.style.width = Math.min(progressWidth, 100) + '%';
    
    // Highlight step indicators
    for (let i = 1; i <= 6; i++) {
        const dot = document.getElementById('stepIndicator' + i);
        if (dot) {
            if (i <= wizardState.step) {
                dot.style.color = 'var(--primary)';
                dot.classList.add('active');
            } else {
                dot.style.color = '#64748b';
                dot.classList.remove('active');
            }
        }
    }
}

// Utility Escape HTML
function escapeHtml(text) {
    if (!text) return '';
    return text
        .toString()
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}
