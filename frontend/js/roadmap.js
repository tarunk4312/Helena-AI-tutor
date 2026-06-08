// ===== ENHANCED ROADMAP SYSTEM =====

let currentRoadmap = null;
let allRoadmaps = [];
let roadmapCache = {
    current: null,
    all: null,
    timestamp: null
};
const CACHE_DURATION = 30000; // 30 seconds

// Initialize Roadmap Section
async function initRoadmap() {
    console.log('Initializing roadmap system...');
    
    // Show loading state
    const container = document.getElementById('roadmapContent');
    if (!container) {
        console.error('roadmapContent element not found');
        return;
    }

    container.innerHTML = `
        <div class="loading-spinner">
            <i class="fas fa-spinner fa-spin"></i>
            <p>Loading your learning roadmap...</p>
        </div>
    `;

    try {
        // Load with timeout
        await Promise.race([
            loadRoadmapData(),
            new Promise((_, reject) => 
                setTimeout(() => reject(new Error('Loading timeout')), 10000)
            )
        ]);
    } catch (error) {
        console.error('Failed to initialize roadmap:', error);
        showRoadmapError(error.message);
    }
}

// Load roadmap data with caching
async function loadRoadmapData() {
    const now = Date.now();
    
    // Check cache
    if (roadmapCache.timestamp && (now - roadmapCache.timestamp) < CACHE_DURATION) {
        console.log('Using cached roadmap data');
        if (roadmapCache.current) {
            renderRoadmapView(roadmapCache.current);
        } else {
            renderRoadmapCreationForm();
        }
        return;
    }

    // Load fresh data
    await loadAllRoadmaps();
    await loadCurrentRoadmap();
    
    // Update cache timestamp
    roadmapCache.timestamp = now;
}

// Load all roadmaps
async function loadAllRoadmaps() {
    try {
        console.log('Loading all roadmaps...');
        const data = await API.getAllRoadmaps();
        allRoadmaps = data.roadmaps || [];
        roadmapCache.all = allRoadmaps;
        console.log(`Loaded ${allRoadmaps.length} roadmaps`);
        renderRoadmapsList();
    } catch (error) {
        console.error('Failed to load roadmaps list:', error);
        // Non-critical, continue
    }
}

// Load current/latest roadmap
async function loadCurrentRoadmap() {
    const container = document.getElementById('roadmapContent');
    if (!container) return;

    try {
        console.log('Loading current roadmap...');
        const data = await API.getCurrentRoadmap();
        
        // Check if response indicates no roadmap
        if (!data || data.roadmap === null || !data.id) {
            console.log('No roadmap found, showing creation form');
            roadmapCache.current = null;
            renderRoadmapCreationForm();
        } else {
            console.log('Roadmap loaded successfully:', data.title || data.subject);
            currentRoadmap = data;
            roadmapCache.current = data;
            renderRoadmapView(data);
        }
    } catch (error) {
        console.error('Error loading current roadmap:', error);
        roadmapCache.current = null;
        
        // Show creation form instead of error
        renderRoadmapCreationForm();
    }
}

// Show error state
function showRoadmapError(message) {
    const container = document.getElementById('roadmapContent');
    if (!container) return;

    container.innerHTML = `
        <div class="empty-state error-state">
            <i class="fas fa-exclamation-triangle" style="color: #ef4444; opacity: 0.5;"></i>
            <h3>Unable to Load Roadmap</h3>
            <p>${escapeHtml(message || 'An error occurred while loading your roadmap')}</p>
            <div class="error-actions">
                <button class="btn btn-secondary" onclick="initRoadmap()">
                    <i class="fas fa-redo"></i> Try Again
                </button>
                <button class="btn btn-primary" onclick="renderRoadmapCreationForm()">
                    <i class="fas fa-plus"></i> Create New Roadmap
                </button>
            </div>
        </div>
    `;
}

// Render roadmap creation form
function renderRoadmapCreationForm() {
    const container = document.getElementById('roadmapContent');
    
    container.innerHTML = `
        <div class="roadmap-creation-container">
            <div class="roadmap-creation-header">
                <h2><i class="fas fa-route"></i> Create Your Learning Roadmap</h2>
                <p>Helena will analyze your syllabus and create a personalized study plan</p>
            </div>

            <form id="roadmapForm" class="roadmap-form">
                <div class="form-grid">
                    <div class="form-group">
                        <label for="roadmapSubject">
                            <i class="fas fa-book"></i> Subject *
                        </label>
                        <input type="text" id="roadmapSubject" required 
                               placeholder="e.g., Mathematics, Physics, Python Programming">
                    </div>

                    <div class="form-group">
                        <label for="roadmapGrade">
                            <i class="fas fa-graduation-cap"></i> Class/Grade *
                        </label>
                        <input type="text" id="roadmapGrade" required 
                               placeholder="e.g., Grade 10, College Freshman">
                    </div>

                    <div class="form-group">
                        <label for="roadmapLevel">
                            <i class="fas fa-signal"></i> Current Level
                        </label>
                        <select id="roadmapLevel">
                            <option value="Beginner">Beginner</option>
                            <option value="Intermediate" selected>Intermediate</option>
                            <option value="Advanced">Advanced</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label for="roadmapDailyHours">
                            <i class="fas fa-clock"></i> Daily Study Hours
                        </label>
                        <input type="number" id="roadmapDailyHours" min="1" max="12" value="2">
                    </div>

                    <div class="form-group">
                        <label for="roadmapExamDate">
                            <i class="fas fa-calendar-alt"></i> Exam Date (Optional)
                        </label>
                        <input type="date" id="roadmapExamDate">
                    </div>

                    <div class="form-group">
                        <label for="roadmapCompletionTime">
                            <i class="fas fa-hourglass-half"></i> Target Completion
                        </label>
                        <input type="text" id="roadmapCompletionTime" 
                               placeholder="e.g., 3 months, 12 weeks">
                    </div>
                </div>

                <div class="form-group full-width">
                    <label for="roadmapGoals">
                        <i class="fas fa-bullseye"></i> Learning Goals (Optional)
                    </label>
                    <textarea id="roadmapGoals" rows="2" 
                              placeholder="What do you want to achieve? e.g., Master calculus, Prepare for board exams"></textarea>
                </div>

                <div class="form-group full-width">
                    <label for="roadmapTopics">
                        <i class="fas fa-list"></i> Topics (Optional if uploading PDF)
                    </label>
                    <textarea id="roadmapTopics" rows="3" 
                              placeholder="Enter topics separated by commas, or upload a syllabus PDF below"></textarea>
                </div>

                <div class="pdf-upload-section">
                    <div class="upload-header">
                        <h3><i class="fas fa-file-pdf"></i> Upload Syllabus PDF</h3>
                        <p>Helena will analyze your syllabus and extract topics automatically</p>
                    </div>
                    
                    <div class="upload-area" id="pdfUploadArea">
                        <input type="file" id="roadmapPdfFile" accept=".pdf" style="display: none;">
                        <div class="upload-placeholder" onclick="document.getElementById('roadmapPdfFile').click()">
                            <i class="fas fa-cloud-upload-alt"></i>
                            <p>Click to upload or drag & drop</p>
                            <span>PDF files only (Max 10MB)</span>
                        </div>
                        <div class="upload-preview" id="pdfPreview" style="display: none;">
                            <i class="fas fa-file-pdf"></i>
                            <div class="file-info">
                                <span class="file-name" id="pdfFileName"></span>
                                <span class="file-size" id="pdfFileSize"></span>
                            </div>
                            <button type="button" class="btn-remove" onclick="removePdfFile()">
                                <i class="fas fa-times"></i>
                            </button>
                        </div>
                    </div>
                </div>

                <div class="form-actions">
                    <button type="button" class="btn btn-secondary" onclick="loadCurrentRoadmap()">
                        <i class="fas fa-times"></i> Cancel
                    </button>
                    <button type="submit" class="btn btn-primary" id="generateRoadmapBtn">
                        <i class="fas fa-magic"></i> Generate Roadmap
                    </button>
                </div>
            </form>
        </div>
    `;

    // Setup PDF file input handler
    const fileInput = document.getElementById('roadmapPdfFile');
    fileInput.addEventListener('change', handlePdfFileSelect);

    // Setup form submission
    document.getElementById('roadmapForm').addEventListener('submit', handleRoadmapSubmit);

    // Setup drag & drop
    setupDragAndDrop();
    renderRoadmapsList();
}

// Handle PDF file selection
function handlePdfFileSelect(event) {
    const file = event.target.files[0];
    if (!file) return;

    if (!file.name.endsWith('.pdf')) {
        showToast('Please select a PDF file', 'error');
        return;
    }

    if (file.size > 10 * 1024 * 1024) {
        showToast('PDF file is too large (max 10MB)', 'error');
        return;
    }

    // Show preview
    document.querySelector('.upload-placeholder').style.display = 'none';
    document.getElementById('pdfPreview').style.display = 'flex';
    document.getElementById('pdfFileName').textContent = file.name;
    document.getElementById('pdfFileSize').textContent = formatFileSize(file.size);
}

// Remove PDF file
function removePdfFile() {
    document.getElementById('roadmapPdfFile').value = '';
    document.querySelector('.upload-placeholder').style.display = 'flex';
    document.getElementById('pdfPreview').style.display = 'none';
}

// Setup drag and drop
function setupDragAndDrop() {
    const uploadArea = document.getElementById('pdfUploadArea');
    
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        uploadArea.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }

    ['dragenter', 'dragover'].forEach(eventName => {
        uploadArea.addEventListener(eventName, () => {
            uploadArea.classList.add('drag-over');
        }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        uploadArea.addEventListener(eventName, () => {
            uploadArea.classList.remove('drag-over');
        }, false);
    });

    uploadArea.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        
        if (files.length > 0) {
            document.getElementById('roadmapPdfFile').files = files;
            handlePdfFileSelect({ target: { files } });
        }
    }, false);
}

// Handle roadmap form submission
async function handleRoadmapSubmit(event) {
    event.preventDefault();

    const subject = document.getElementById('roadmapSubject').value.trim();
    const grade = document.getElementById('roadmapGrade').value.trim();
    const level = document.getElementById('roadmapLevel').value;
    const dailyHours = parseInt(document.getElementById('roadmapDailyHours').value);
    const examDate = document.getElementById('roadmapExamDate').value;
    const completionTime = document.getElementById('roadmapCompletionTime').value.trim();
    const goals = document.getElementById('roadmapGoals').value.trim();
    const topics = document.getElementById('roadmapTopics').value.trim();
    const pdfFile = document.getElementById('roadmapPdfFile').files[0];

    if (!subject || !grade) {
        showToast('Please fill in required fields', 'error');
        return;
    }

    if (!topics && !pdfFile) {
        showToast('Please enter topics or upload a syllabus PDF', 'error');
        return;
    }

    const btn = document.getElementById('generateRoadmapBtn');
    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating...';

    try {
        let result;

        if (pdfFile) {
            // Create roadmap from PDF
            const formData = new FormData();
            formData.append('file', pdfFile);
            formData.append('subject', subject);
            formData.append('class_grade', grade);
            formData.append('topics', topics);
            formData.append('exam_date', examDate || '');
            formData.append('completion_time', completionTime || '');
            formData.append('current_level', level);
            formData.append('daily_hours', dailyHours.toString());
            formData.append('learning_goals', goals);

            result = await API.createRoadmapFromPDF(formData);
        } else {
            // Create roadmap without PDF
            result = await API.createRoadmap({
                subject,
                class_grade: grade,
                topics,
                exam_date: examDate || null,
                completion_time: completionTime || null,
                current_level: level,
                daily_hours: dailyHours,
                learning_goals: goals
            });
        }

        const total = result.total_roadmaps || allRoadmaps.length + 1;
        showToast(
            total > 1
                ? `Roadmap saved! You have ${total} roadmaps in your history.`
                : 'Roadmap created successfully!',
            'success'
        );
        currentRoadmap = result;
        roadmapCache.current = result;
        clearRoadmapCache();
        roadmapCache.current = result;
        await loadAllRoadmaps();
        renderRoadmapView(result);
    } catch (error) {
        showToast(error.message || 'Failed to create roadmap', 'error');
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-magic"></i> Generate Roadmap';
    }
}

// Render roadmap view
function renderRoadmapView(data) {
    const container = document.getElementById('roadmapContent');
    
    const progress = data.progress_percentage || 0;
    const completedTopics = data.completed_topics || 0;
    const totalTopics = data.total_topics || data.topics.length;
    const topics = data.topics || [];

    container.innerHTML = `
        <div class="roadmap-view-container">
            <div id="roadmapHistoryInline"></div>
            <!-- Header Cards -->
            <div class="roadmap-header-cards">
                <div class="header-card subject-card">
                    <div class="card-label">SUBJECT</div>
                    <div class="card-value">${escapeHtml(data.subject || 'General')}</div>
                    <div class="card-subtitle">Class/Grade: ${escapeHtml(data.class_grade || 'N/A')}</div>
                </div>
                
                <div class="header-card status-card">
                    <div class="card-label">STATUS</div>
                    <div class="card-value">${progress.toFixed(0)}% Complete</div>
                    <div class="card-subtitle">${completedTopics}/${totalTopics} topics done</div>
                </div>
                
                <div class="header-card timeline-card">
                    <div class="card-label">TIMELINE</div>
                    <div class="card-value">${escapeHtml(data.completion_time || '4 weeks')}</div>
                    <div class="card-subtitle">${data.exam_date ? 'Exam: ' + escapeHtml(data.exam_date) : 'Self-paced'}</div>
                </div>
                
                <div class="header-card level-card">
                    <div class="card-label">LEVEL</div>
                    <div class="card-value">${escapeHtml(data.current_level || 'Intermediate')}</div>
                    <div class="card-subtitle">${data.daily_hours || 2}h/day</div>
                </div>
            </div>

            <!-- Overall Progress -->
            <div class="overall-progress-section">
                <div class="progress-header">
                    <h3>Overall Roadmap Completion</h3>
                    <span class="progress-count">${completedTopics}/${totalTopics} Topics</span>
                </div>
                <div class="progress-bar-large">
                    <div class="progress-fill-large" style="width: ${progress}%"></div>
                </div>
            </div>

            <!-- Syllabus Tracker -->
            <div class="syllabus-tracker-section">
                <div class="tracker-header">
                    <h3><i class="fas fa-check-circle"></i> Syllabus Tracker</h3>
                    <div class="tracker-actions">
                        <button class="btn btn-secondary btn-sm" onclick="syncRoadmapWithQuiz(${data.id})">
                            <i class="fas fa-sync"></i> Sync with Quizzes
                        </button>
                        <button class="btn btn-primary btn-sm" onclick="renderRoadmapCreationForm()">
                            <i class="fas fa-plus"></i> New Roadmap
                        </button>
                        <button class="btn btn-danger btn-sm" onclick="deleteRoadmap(${data.id})">
                            <i class="fas fa-trash"></i> Delete
                        </button>
                    </div>
                </div>

                <!-- Topic List -->
                <div class="topic-list">
                    ${topics.map(topic => renderTopicItem(topic, data.id)).join('')}
                </div>
            </div>

            <!-- Detailed Roadmap (Collapsible) -->
            <div class="roadmap-markdown-section">
                <div class="markdown-header">
                    <h3><i class="fas fa-map"></i> Detailed Study Plan</h3>
                    <button class="btn btn-secondary btn-sm" onclick="toggleMarkdownView()">
                        <i class="fas fa-eye"></i> <span id="markdownToggleText">Show</span>
                    </button>
                </div>
                <div class="markdown-content" id="roadmapMarkdown" style="display: none;">
                    ${parseMarkdown(data.roadmap || '')}
                </div>
            </div>
        </div>
    `;
    renderRoadmapsList();
}

// Render individual topic item (matching the image design)
function renderTopicItem(topic, roadmapId) {
    const completed = topic.completed;
    const status = completed ? 'Done' : 'Pending';
    const statusClass = completed ? 'status-done' : 'status-pending';
    const topicClass = completed ? 'topic-completed' : '';
    
    return `
        <div class="topic-item ${topicClass}" data-topic-id="${topic.id}">
            <div class="topic-checkbox-wrapper">
                <input type="checkbox" 
                       id="topic-${topic.id}" 
                       class="topic-checkbox"
                       ${completed ? 'checked' : ''}
                       onchange="toggleTopicCompletion(${topic.id}, this.checked)">
                <label for="topic-${topic.id}" class="checkbox-label"></label>
            </div>
            
            <div class="topic-content">
                <span class="topic-name ${completed ? 'strikethrough' : ''}">${escapeHtml(topic.name)}</span>
                ${topic.description ? `<span class="topic-description">${escapeHtml(topic.description)}</span>` : ''}
            </div>
            
            <div class="topic-actions-right">
                <button class="btn-explain" onclick="askHelenaAboutTopic('${escapeJsStr(topic.name)}')">
                    <i class="fas fa-lightbulb"></i> Explain
                </button>
                <span class="topic-status ${statusClass}">${status}</span>
            </div>
        </div>
    `;
}

// Toggle topic completion
async function toggleTopicCompletion(topicId, completed) {
    try {
        const result = await API.updateTopicStatus(topicId, { completed });
        
        // Update UI immediately
        const item = document.querySelector(`[data-topic-id="${topicId}"]`);
        if (item) {
            const topicName = item.querySelector('.topic-name');
            const statusBadge = item.querySelector('.topic-status');
            
            if (completed) {
                item.classList.add('topic-completed');
                if (topicName) topicName.classList.add('strikethrough');
                if (statusBadge) {
                    statusBadge.textContent = 'Done';
                    statusBadge.className = 'topic-status status-done';
                }
            } else {
                item.classList.remove('topic-completed');
                if (topicName) topicName.classList.remove('strikethrough');
                if (statusBadge) {
                    statusBadge.textContent = 'Pending';
                    statusBadge.className = 'topic-status status-pending';
                }
            }
        }

        // Update progress bars
        if (currentRoadmap) {
            const topic = currentRoadmap.topics.find(t => t.id === topicId);
            if (topic) {
                topic.completed = completed;
                topic.progress = completed ? 100 : topic.progress;
            }
            
            // Reload to update progress bars
            clearRoadmapCache(); // Clear cache to force reload
            await loadCurrentRoadmap();
        }

        showToast(completed ? 'Topic marked as complete! ✓' : 'Topic marked as incomplete', 'success');
    } catch (error) {
        showToast('Failed to update topic', 'error');
        // Revert checkbox
        const checkbox = document.getElementById(`topic-${topicId}`);
        if (checkbox) {
            checkbox.checked = !completed;
        }
    }
}

// Sync roadmap with quiz performance
async function syncRoadmapWithQuiz(roadmapId) {
    try {
        showToast('Syncing with quiz performance...', 'info');
        const result = await API.syncRoadmapWithQuiz(roadmapId);
        showToast(result.message || 'Sync complete!', 'success');
        clearRoadmapCache(); // Clear cache to force reload
        await loadCurrentRoadmap();
    } catch (error) {
        showToast('Failed to sync with quizzes', 'error');
    }
}

// Generate quiz for topic
function generateQuizForTopic(topicName) {
    showSection('quiz');
    setTimeout(() => {
        const topicInput = document.getElementById('quizTopic');
        if (topicInput) {
            topicInput.value = topicName;
        }
    }, 100);
}

// Ask Helena about topic
function askHelenaAboutTopic(topicName) {
    showSection('chat');
    setTimeout(() => {
        const chatInput = document.getElementById('userMessage');
        if (chatInput) {
            chatInput.value = `Explain ${topicName} in detail`;
            chatInput.focus();
        }
    }, 100);
}

// Toggle markdown view
function toggleMarkdownView() {
    const markdown = document.getElementById('roadmapMarkdown');
    const toggleText = document.getElementById('markdownToggleText');
    
    if (markdown.style.display === 'none') {
        markdown.style.display = 'block';
        toggleText.textContent = 'Hide';
    } else {
        markdown.style.display = 'none';
        toggleText.textContent = 'Show';
    }
}

// Render roadmaps history (switch between saved roadmaps)
function renderRoadmapsList() {
    const target =
        document.getElementById('roadmapHistoryInline') ||
        ensureRoadmapHistoryBar();
    if (!target) return;

    if (!allRoadmaps || allRoadmaps.length === 0) {
        target.innerHTML = '';
        target.style.display = 'none';
        return;
    }

    const activeId = currentRoadmap && currentRoadmap.id;
    const items = allRoadmaps
        .map((r) => {
            const isActive = r.id === activeId;
            const status = r.status || roadmapStatusFromProgress(r.progress_percentage);
            const created = formatRoadmapDate(r.created_at);
            const progress = Number(r.progress_percentage || 0).toFixed(0);
            return `
                <div class="roadmap-history-item${isActive ? ' active' : ''}"
                     role="button"
                     tabindex="0"
                     onclick="switchToRoadmap(${r.id})"
                     onkeydown="handleRoadmapHistoryKey(event, ${r.id})"
                     title="${escapeHtml(r.title || r.subject)}">
                    <span class="roadmap-history-title">${escapeHtml(r.title || r.subject)}</span>
                    <span class="roadmap-history-meta">${escapeHtml(r.subject)} · ${created}</span>
                    <span class="roadmap-history-status status-${status}">${status.replace('_', ' ')} · ${progress}%</span>
                    <button type="button"
                            class="roadmap-history-delete"
                            onclick="deleteRoadmap(${r.id}, event)"
                            title="Delete roadmap"
                            aria-label="Delete roadmap">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            `;
        })
        .join('');

    target.style.display = 'block';
    target.innerHTML = `
        <div class="roadmap-history-bar">
            <div class="roadmap-history-header">
                <h4><i class="fas fa-history"></i> Your Roadmaps (${allRoadmaps.length})</h4>
                <span class="roadmap-history-hint">All roadmaps are saved — select one to view</span>
            </div>
            <div class="roadmap-history-scroll">${items}</div>
        </div>
    `;
}

function ensureRoadmapHistoryBar() {
    const section = document.getElementById('roadmapSection');
    const content = document.getElementById('roadmapContent');
    if (!section || !content) return null;

    let bar = document.getElementById('roadmapHistoryBar');
    if (!bar) {
        bar = document.createElement('div');
        bar.id = 'roadmapHistoryBar';
        bar.className = 'roadmap-history-host';
        section.insertBefore(bar, content);
    }
    return bar;
}

function handleRoadmapHistoryKey(event, roadmapId) {
    if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        switchToRoadmap(roadmapId);
    }
}

async function switchToRoadmap(roadmapId) {
    if (currentRoadmap && currentRoadmap.id === roadmapId) return;

    const container = document.getElementById('roadmapContent');
    if (container) {
        container.innerHTML = `
            <div class="loading-spinner">
                <i class="fas fa-spinner fa-spin"></i>
                <p>Loading roadmap...</p>
            </div>
        `;
    }

    try {
        const data = await API.getProgressRoadmapById(roadmapId);
        currentRoadmap = data;
        roadmapCache.current = data;
        renderRoadmapView(data);
    } catch (error) {
        console.error('Failed to load roadmap:', error);
        showToast(error.message || 'Failed to load roadmap', 'error');
        if (currentRoadmap) {
            renderRoadmapView(currentRoadmap);
        } else {
            await loadCurrentRoadmap();
        }
    }
}

async function deleteRoadmap(roadmapId, event = null) {
    if (event) {
        event.preventDefault();
        event.stopPropagation();
    }

    if (!roadmapId) return;

    const confirmed = window.confirm('Are you sure you want to delete this roadmap?');
    if (!confirmed) return;

    const deleteButtons = document.querySelectorAll(
        `.roadmap-history-delete[onclick*="deleteRoadmap(${roadmapId}"], .tracker-actions button[onclick="deleteRoadmap(${roadmapId})"]`
    );
    deleteButtons.forEach((button) => {
        button.disabled = true;
        button.classList.add('is-loading');
    });

    const wasCurrent = currentRoadmap && currentRoadmap.id === roadmapId;

    try {
        await API.deleteRoadmap(roadmapId);

        allRoadmaps = allRoadmaps.filter((r) => r.id !== roadmapId);
        clearRoadmapCache();
        roadmapCache.all = allRoadmaps;

        showToast('Roadmap deleted successfully', 'success');

        if (wasCurrent) {
            currentRoadmap = null;
            roadmapCache.current = null;
            if (allRoadmaps.length > 0) {
                await switchToRoadmap(allRoadmaps[0].id);
            } else {
                renderRoadmapCreationForm();
            }
        } else {
            renderRoadmapsList();
        }
    } catch (error) {
        console.error('Failed to delete roadmap:', error);
        showToast(error.message || 'Failed to delete roadmap', 'error');
        deleteButtons.forEach((button) => {
            button.disabled = false;
            button.classList.remove('is-loading');
        });
    }
}

function roadmapStatusFromProgress(progress) {
    const p = Number(progress || 0);
    if (p >= 100) return 'completed';
    if (p > 0) return 'in_progress';
    return 'not_started';
}

function formatRoadmapDate(dateStr) {
    if (!dateStr) return 'Unknown date';
    try {
        const d = new Date(dateStr);
        if (Number.isNaN(d.getTime())) return String(dateStr).slice(0, 10);
        return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
    } catch {
        return String(dateStr).slice(0, 10);
    }
}

// Utility functions
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

function escapeJsStr(text) {
    return (text || '')
        .replace(/\\/g, '\\\\')
        .replace(/'/g, "\\'")
        .replace(/"/g, '\\"')
        .replace(/\n/g, ' ')
        .replace(/\r/g, '');
}

function parseMarkdown(text) {
    if (!text) return '';
    
    // Check if marked library is available
    if (typeof marked !== 'undefined' && marked.parse) {
        try {
            return marked.parse(text);
        } catch (error) {
            console.error('Markdown parsing error:', error);
            return escapeHtml(text).replace(/\n/g, '<br>');
        }
    }
    
    // Fallback: simple text with line breaks
    return escapeHtml(text).replace(/\n/g, '<br>');
}

// Clear roadmap cache
function clearRoadmapCache() {
    roadmapCache = {
        current: null,
        all: null,
        timestamp: null
    };
    console.log('Roadmap cache cleared');
}

// Initialize when section is shown
if (typeof window.sectionInitializers === 'undefined') {
    window.sectionInitializers = {};
}
window.sectionInitializers.roadmap = initRoadmap;
