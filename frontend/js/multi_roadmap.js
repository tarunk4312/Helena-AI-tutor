// ===== MULTI-ROADMAP SYSTEM =====

// State management
let currentRoadmapPage = 1;
let currentRoadmapId = null;
let roadmapCache = {};

// ─── Load Roadmap Cards (Main View) ─────────────────────────────────────────

async function loadRoadmapCards(page = 1) {
    const container = document.getElementById('roadmapCardsContainer');
    if (!container) return;
    
    currentRoadmapPage = page;
    
    container.innerHTML = `
        <div class="loading-spinner">
            <i class="fas fa-spinner fa-spin"></i>
            <p>Loading your roadmaps...</p>
        </div>
    `;
    
    try {
        const data = await API.getRoadmaps(page, 10, true);
        
        if (!data.roadmaps || data.roadmaps.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <i class="fas fa-map-marked-alt" style="opacity: 0.2;"></i>
                    <h3>No Roadmaps Yet</h3>
                    <p>Create your first learning roadmap to get started!</p>
                    <button class="btn btn-primary" onclick="showCreateRoadmapForm()">
                        <i class="fas fa-plus"></i> Create Roadmap
                    </button>
                </div>
            `;
            return;
        }
        
        // Render roadmap cards
        const cardsHtml = data.roadmaps.map(roadmap => renderRoadmapCard(roadmap)).join('');
        
        // Render pagination
        const paginationHtml = renderPagination(data.pagination);
        
        container.innerHTML = `
            <div class="roadmap-cards-grid">
                ${cardsHtml}
            </div>
            ${paginationHtml}
        `;
        
    } catch (error) {
        console.error('Failed to load roadmaps:', error);
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-exclamation-triangle" style="opacity: 0.2; color: #ef4444;"></i>
                <h3>Failed to Load Roadmaps</h3>
                <p>${error.message}</p>
                <button class="btn btn-primary" onclick="loadRoadmapCards(${page})">
                    <i class="fas fa-sync"></i> Retry
                </button>
            </div>
        `;
    }
}

// ─── Render Single Roadmap Card ─────────────────────────────────────────────

function renderRoadmapCard(roadmap) {
    const priorityClass = roadmap.priority === 1 ? 'high' : roadmap.priority === 2 ? 'medium' : 'low';
    const priorityLabel = roadmap.priority === 1 ? 'High Priority' : roadmap.priority === 2 ? 'Medium' : 'Low';
    
    const progressColor = roadmap.progress_percentage >= 70 ? '#10b981' : 
                         roadmap.progress_percentage >= 40 ? '#f59e0b' : '#6366f1';
    
    const examDateHtml = roadmap.exam_date ? `
        <div class="roadmap-stat">
            <i class="fas fa-calendar-alt"></i>
            <span>Exam: ${formatDate(roadmap.exam_date)}</span>
        </div>
    ` : '';
    
    return `
        <div class="roadmap-card" data-id="${roadmap.id}">
            <div class="roadmap-card-header">
                <div class="roadmap-title-section">
                    <h3 class="roadmap-title">${escapeHtml(roadmap.title)}</h3>
                    <span class="roadmap-subject">${escapeHtml(roadmap.subject)}</span>
                </div>
                <span class="priority-badge priority-${priorityClass}">
                    <i class="fas fa-flag"></i> ${priorityLabel}
                </span>
            </div>
            
            <div class="roadmap-progress-section">
                <div class="progress-bar-container">
                    <div class="progress-bar-fill" style="width: ${roadmap.progress_percentage}%; background: ${progressColor};"></div>
                </div>
                <div class="progress-info">
                    <span class="progress-percentage">${roadmap.progress_percentage.toFixed(1)}%</span>
                    <span class="progress-topics">${roadmap.completed_topics}/${roadmap.total_topics} topics</span>
                </div>
            </div>
            
            <div class="roadmap-stats-grid">
                <div class="roadmap-stat">
                    <i class="fas fa-check-circle"></i>
                    <span>${roadmap.completed_topics} Completed</span>
                </div>
                <div class="roadmap-stat">
                    <i class="fas fa-clock"></i>
                    <span>${roadmap.total_topics - roadmap.completed_topics} Remaining</span>
                </div>
                ${examDateHtml}
                <div class="roadmap-stat">
                    <i class="fas fa-tag"></i>
                    <span>${escapeHtml(roadmap.roadmap_type)}</span>
                </div>
            </div>
            
            <div class="roadmap-card-actions">
                <button class="btn-roadmap-primary" onclick="openRoadmapDetail(${roadmap.id})">
                    <i class="fas fa-play"></i> Continue Learning
                </button>
                <button class="btn-roadmap-secondary" onclick="viewRoadmapStats(${roadmap.id})">
                    <i class="fas fa-chart-bar"></i> Stats
                </button>
                <button class="btn-roadmap-icon" onclick="showRoadmapMenu(${roadmap.id}, event)" title="More options">
                    <i class="fas fa-ellipsis-v"></i>
                </button>
            </div>
        </div>
    `;
}

// ─── Render Pagination ──────────────────────────────────────────────────────

function renderPagination(pagination) {
    if (pagination.pages <= 1) return '';
    
    const pages = [];
    for (let i = 1; i <= pagination.pages; i++) {
        if (i === 1 || i === pagination.pages || (i >= pagination.page - 1 && i <= pagination.page + 1)) {
            pages.push(i);
        } else if (pages[pages.length - 1] !== '...') {
            pages.push('...');
        }
    }
    
    return `
        <div class="pagination-container">
            <button class="pagination-btn" 
                    onclick="loadRoadmapCards(${pagination.page - 1})" 
                    ${pagination.page === 1 ? 'disabled' : ''}>
                <i class="fas fa-chevron-left"></i> Previous
            </button>
            
            <div class="pagination-pages">
                ${pages.map(p => {
                    if (p === '...') {
                        return '<span class="pagination-ellipsis">...</span>';
                    }
                    return `
                        <button class="pagination-page ${p === pagination.page ? 'active' : ''}" 
                                onclick="loadRoadmapCards(${p})">
                            ${p}
                        </button>
                    `;
                }).join('')}
            </div>
            
            <button class="pagination-btn" 
                    onclick="loadRoadmapCards(${pagination.page + 1})" 
                    ${pagination.page === pagination.pages ? 'disabled' : ''}>
                Next <i class="fas fa-chevron-right"></i>
            </button>
        </div>
    `;
}

// ─── Open Roadmap Detail View ───────────────────────────────────────────────

async function openRoadmapDetail(roadmapId) {
    currentRoadmapId = roadmapId;
    const container = document.getElementById('roadmapDetailContainer');
    if (!container) return;
    
    // Show detail view, hide cards
    document.getElementById('roadmapCardsView').style.display = 'none';
    document.getElementById('roadmapDetailView').style.display = 'block';
    
    container.innerHTML = `
        <div class="loading-spinner">
            <i class="fas fa-spinner fa-spin"></i>
            <p>Loading roadmap details...</p>
        </div>
    `;
    
    try {
        // Check cache first
        let roadmap = roadmapCache[roadmapId];
        
        if (!roadmap) {
            roadmap = await API.getMultiRoadmapById(roadmapId, true);
            roadmapCache[roadmapId] = roadmap;
        }
        
        renderRoadmapDetail(roadmap);
        
    } catch (error) {
        console.error('Failed to load roadmap:', error);
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-exclamation-triangle" style="opacity: 0.2; color: #ef4444;"></i>
                <h3>Failed to Load Roadmap</h3>
                <p>${error.message}</p>
                <button class="btn btn-primary" onclick="openRoadmapDetail(${roadmapId})">
                    <i class="fas fa-sync"></i> Retry
                </button>
                <button class="btn btn-secondary" onclick="backToRoadmapCards()">
                    <i class="fas fa-arrow-left"></i> Back to Roadmaps
                </button>
            </div>
        `;
    }
}

// ─── Render Roadmap Detail ──────────────────────────────────────────────────

function renderRoadmapDetail(roadmap) {
    const container = document.getElementById('roadmapDetailContainer');
    
    // Group topics by week
    const topicsByWeek = {};
    (roadmap.topics || []).forEach(topic => {
        const week = topic.week_number || 0;
        if (!topicsByWeek[week]) topicsByWeek[week] = [];
        topicsByWeek[week].push(topic);
    });
    
    const weeksHtml = Object.keys(topicsByWeek).sort((a, b) => a - b).map(week => {
        const topics = topicsByWeek[week];
        const completedCount = topics.filter(t => t.is_completed).length;
        const weekProgress = (completedCount / topics.length * 100).toFixed(1);
        
        return `
            <div class="roadmap-week-section">
                <div class="week-header">
                    <h3>
                        <i class="fas fa-calendar-week"></i> 
                        Week ${week}
                        <span class="week-progress">${completedCount}/${topics.length} completed</span>
                    </h3>
                    <div class="week-progress-bar">
                        <div class="week-progress-fill" style="width: ${weekProgress}%"></div>
                    </div>
                </div>
                
                <div class="topics-grid">
                    ${topics.map(topic => renderTopicCard(roadmap.id, topic)).join('')}
                </div>
            </div>
        `;
    }).join('');
    
    container.innerHTML = `
        <div class="roadmap-detail-header">
            <button class="btn-back" onclick="backToRoadmapCards()">
                <i class="fas fa-arrow-left"></i> Back to Roadmaps
            </button>
            
            <div class="roadmap-detail-title">
                <h2>${escapeHtml(roadmap.title)}</h2>
                <p>${escapeHtml(roadmap.subject)}</p>
            </div>
            
            <div class="roadmap-detail-actions">
                <button class="btn btn-secondary" onclick="viewRoadmapStats(${roadmap.id})">
                    <i class="fas fa-chart-bar"></i> Statistics
                </button>
                <button class="btn btn-secondary" onclick="editRoadmap(${roadmap.id})">
                    <i class="fas fa-edit"></i> Edit
                </button>
            </div>
        </div>
        
        <div class="roadmap-detail-overview">
            <div class="overview-stat">
                <div class="overview-stat-icon" style="background: rgba(99, 102, 241, 0.15); color: #818cf8;">
                    <i class="fas fa-tasks"></i>
                </div>
                <div class="overview-stat-info">
                    <span class="overview-stat-value">${roadmap.progress_percentage.toFixed(1)}%</span>
                    <span class="overview-stat-label">Progress</span>
                </div>
            </div>
            
            <div class="overview-stat">
                <div class="overview-stat-icon" style="background: rgba(16, 185, 129, 0.15); color: #34d399;">
                    <i class="fas fa-check-circle"></i>
                </div>
                <div class="overview-stat-info">
                    <span class="overview-stat-value">${roadmap.completed_topics}/${roadmap.total_topics}</span>
                    <span class="overview-stat-label">Topics</span>
                </div>
            </div>
            
            <div class="overview-stat">
                <div class="overview-stat-icon" style="background: rgba(245, 158, 11, 0.15); color: #fbbf24;">
                    <i class="fas fa-clock"></i>
                </div>
                <div class="overview-stat-info">
                    <span class="overview-stat-value">${roadmap.hours_spent || 0}h</span>
                    <span class="overview-stat-label">Time Spent</span>
                </div>
            </div>
            
            <div class="overview-stat">
                <div class="overview-stat-icon" style="background: rgba(139, 92, 246, 0.15); color: #a78bfa;">
                    <i class="fas fa-calendar-alt"></i>
                </div>
                <div class="overview-stat-info">
                    <span class="overview-stat-value">${roadmap.exam_date ? formatDate(roadmap.exam_date) : 'Flexible'}</span>
                    <span class="overview-stat-label">Target Date</span>
                </div>
            </div>
        </div>
        
        <div class="roadmap-weeks-container">
            ${weeksHtml}
        </div>
    `;
}

// ─── Render Topic Card ──────────────────────────────────────────────────────

function renderTopicCard(roadmapId, topic) {
    const statusClass = topic.is_completed ? 'completed' : topic.progress_percentage > 0 ? 'in-progress' : 'not-started';
    const statusIcon = topic.is_completed ? 'fa-check-circle' : topic.progress_percentage > 0 ? 'fa-spinner' : 'fa-circle';
    const statusColor = topic.is_completed ? '#10b981' : topic.progress_percentage > 0 ? '#f59e0b' : '#64748b';
    
    const difficultyColors = {
        'easy': '#10b981',
        'medium': '#f59e0b',
        'hard': '#ef4444'
    };
    const difficultyColor = difficultyColors[topic.difficulty_level] || '#6366f1';
    
    return `
        <div class="topic-card ${statusClass}" data-topic-id="${topic.id}">
            <div class="topic-card-header">
                <div class="topic-status-icon" style="color: ${statusColor};">
                    <i class="fas ${statusIcon}"></i>
                </div>
                <div class="topic-info">
                    <h4 class="topic-name">${escapeHtml(topic.topic_name)}</h4>
                    ${topic.description ? `<p class="topic-description">${escapeHtml(topic.description)}</p>` : ''}
                </div>
            </div>
            
            <div class="topic-meta">
                <span class="topic-meta-item" style="color: ${difficultyColor};">
                    <i class="fas fa-signal"></i> ${escapeHtml(topic.difficulty_level || 'medium')}
                </span>
                ${topic.estimated_hours ? `
                    <span class="topic-meta-item">
                        <i class="fas fa-clock"></i> ${topic.estimated_hours}h
                    </span>
                ` : ''}
                ${topic.day_number ? `
                    <span class="topic-meta-item">
                        <i class="fas fa-calendar-day"></i> Day ${topic.day_number}
                    </span>
                ` : ''}
            </div>
            
            ${!topic.is_completed ? `
                <div class="topic-progress-bar">
                    <div class="topic-progress-fill" style="width: ${topic.progress_percentage}%"></div>
                </div>
            ` : ''}
            
            <div class="topic-actions">
                ${!topic.is_completed ? `
                    <button class="btn-topic-action" onclick="markTopicComplete(${roadmapId}, ${topic.id})">
                        <i class="fas fa-check"></i> Mark Complete
                    </button>
                ` : `
                    <button class="btn-topic-action completed" onclick="markTopicIncomplete(${roadmapId}, ${topic.id})">
                        <i class="fas fa-undo"></i> Undo
                    </button>
                `}
                <button class="btn-topic-action" onclick="askHelenaAboutTopic('${escapeJsStr(topic.topic_name)}')">
                    <i class="fas fa-robot"></i> Ask Helena
                </button>
            </div>
        </div>
    `;
}

// ─── Mark Topic Complete ────────────────────────────────────────────────────

async function markTopicComplete(roadmapId, topicId) {
    try {
        await API.updateRoadmapTopic(roadmapId, topicId, {
            is_completed: true,
            time_spent_minutes: 30 // Default time
        });
        
        // Invalidate cache
        delete roadmapCache[roadmapId];
        
        // Reload detail view
        await openRoadmapDetail(roadmapId);
        
        if (typeof showToast === 'function') {
            showToast('Topic marked as complete! 🎉', 'success');
        }
        
    } catch (error) {
        console.error('Failed to mark topic complete:', error);
        if (typeof showToast === 'function') {
            showToast('Failed to update topic: ' + error.message, 'error');
        }
    }
}

async function markTopicIncomplete(roadmapId, topicId) {
    try {
        await API.updateRoadmapTopic(roadmapId, topicId, {
            is_completed: false
        });
        
        delete roadmapCache[roadmapId];
        await openRoadmapDetail(roadmapId);
        
        if (typeof showToast === 'function') {
            showToast('Topic marked as incomplete', 'info');
        }
        
    } catch (error) {
        console.error('Failed to mark topic incomplete:', error);
        if (typeof showToast === 'function') {
            showToast('Failed to update topic: ' + error.message, 'error');
        }
    }
}

// ─── View Roadmap Statistics ────────────────────────────────────────────────

async function viewRoadmapStats(roadmapId) {
    try {
        const stats = await API.getRoadmapStatistics(roadmapId);
        
        const modalHtml = `
            <div class="modal-overlay" onclick="closeModal()">
                <div class="modal-content stats-modal" onclick="event.stopPropagation()">
                    <div class="modal-header">
                        <h2><i class="fas fa-chart-bar"></i> Roadmap Statistics</h2>
                        <button class="modal-close" onclick="closeModal()">
                            <i class="fas fa-times"></i>
                        </button>
                    </div>
                    
                    <div class="stats-grid">
                        <div class="stat-box">
                            <div class="stat-icon" style="background: rgba(99, 102, 241, 0.15); color: #818cf8;">
                                <i class="fas fa-tasks"></i>
                            </div>
                            <div class="stat-content">
                                <span class="stat-value">${stats.total_topics}</span>
                                <span class="stat-label">Total Topics</span>
                            </div>
                        </div>
                        
                        <div class="stat-box">
                            <div class="stat-icon" style="background: rgba(16, 185, 129, 0.15); color: #34d399;">
                                <i class="fas fa-check-circle"></i>
                            </div>
                            <div class="stat-content">
                                <span class="stat-value">${stats.completed_topics}</span>
                                <span class="stat-label">Completed</span>
                            </div>
                        </div>
                        
                        <div class="stat-box">
                            <div class="stat-icon" style="background: rgba(245, 158, 11, 0.15); color: #fbbf24;">
                                <i class="fas fa-spinner"></i>
                            </div>
                            <div class="stat-content">
                                <span class="stat-value">${stats.in_progress_topics}</span>
                                <span class="stat-label">In Progress</span>
                            </div>
                        </div>
                        
                        <div class="stat-box">
                            <div class="stat-icon" style="background: rgba(100, 116, 139, 0.15); color: #94a3b8;">
                                <i class="fas fa-circle"></i>
                            </div>
                            <div class="stat-content">
                                <span class="stat-value">${stats.not_started_topics}</span>
                                <span class="stat-label">Not Started</span>
                            </div>
                        </div>
                        
                        <div class="stat-box">
                            <div class="stat-icon" style="background: rgba(139, 92, 246, 0.15); color: #a78bfa;">
                                <i class="fas fa-clock"></i>
                            </div>
                            <div class="stat-content">
                                <span class="stat-value">${stats.total_spent_hours.toFixed(1)}h</span>
                                <span class="stat-label">Time Spent</span>
                            </div>
                        </div>
                        
                        <div class="stat-box">
                            <div class="stat-icon" style="background: rgba(236, 72, 153, 0.15); color: #f472b6;">
                                <i class="fas fa-hourglass-half"></i>
                            </div>
                            <div class="stat-content">
                                <span class="stat-value">${stats.total_estimated_hours.toFixed(1)}h</span>
                                <span class="stat-label">Estimated</span>
                            </div>
                        </div>
                    </div>
                    
                    ${stats.average_quiz_score ? `
                        <div class="stats-section">
                            <h3><i class="fas fa-trophy"></i> Quiz Performance</h3>
                            <div class="quiz-score-display">
                                <div class="quiz-score-circle">
                                    <span class="quiz-score-value">${stats.average_quiz_score.toFixed(1)}%</span>
                                </div>
                                <p>Average Quiz Score</p>
                            </div>
                        </div>
                    ` : ''}
                    
                    <div class="stats-section">
                        <h3><i class="fas fa-signal"></i> Difficulty Breakdown</h3>
                        <div class="difficulty-bars">
                            <div class="difficulty-bar">
                                <span class="difficulty-label">Easy</span>
                                <div class="difficulty-progress">
                                    <div class="difficulty-fill" style="width: ${stats.difficulty_breakdown.easy / stats.total_topics * 100}%; background: #10b981;"></div>
                                </div>
                                <span class="difficulty-count">${stats.difficulty_breakdown.easy}</span>
                            </div>
                            <div class="difficulty-bar">
                                <span class="difficulty-label">Medium</span>
                                <div class="difficulty-progress">
                                    <div class="difficulty-fill" style="width: ${stats.difficulty_breakdown.medium / stats.total_topics * 100}%; background: #f59e0b;"></div>
                                </div>
                                <span class="difficulty-count">${stats.difficulty_breakdown.medium}</span>
                            </div>
                            <div class="difficulty-bar">
                                <span class="difficulty-label">Hard</span>
                                <div class="difficulty-progress">
                                    <div class="difficulty-fill" style="width: ${stats.difficulty_breakdown.hard / stats.total_topics * 100}%; background: #ef4444;"></div>
                                </div>
                                <span class="difficulty-count">${stats.difficulty_breakdown.hard}</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        document.body.insertAdjacentHTML('beforeend', modalHtml);
        
    } catch (error) {
        console.error('Failed to load stats:', error);
        if (typeof showToast === 'function') {
            showToast('Failed to load statistics: ' + error.message, 'error');
        }
    }
}

// ─── Helper Functions ───────────────────────────────────────────────────────

function backToRoadmapCards() {
    document.getElementById('roadmapCardsView').style.display = 'block';
    document.getElementById('roadmapDetailView').style.display = 'none';
    document.getElementById('roadmapFormContainer').style.display = 'none';
    currentRoadmapId = null;
}

function showCreateRoadmapForm() {
    document.getElementById('roadmapCardsView').style.display = 'none';
    document.getElementById('roadmapDetailView').style.display = 'none';
    document.getElementById('roadmapFormContainer').style.display = 'flex';
    
    // Populate the form if it exists
    const formContainer = document.getElementById('roadmapGenerator');
    if (formContainer && !formContainer.innerHTML.trim()) {
        formContainer.innerHTML = `
            <div class="roadmap-gen-header">
                <i class="fas fa-magic"></i>
                <h3>Create Your Learning Roadmap</h3>
                <p>AI will analyze your syllabus and create a personalized study plan</p>
            </div>
            <form onsubmit="generateRoadmap(event)">
                <div class="form-row-3">
                    <div class="form-group">
                        <label><i class="fas fa-book"></i> Subject</label>
                        <input id="roadmapSubject" type="text" placeholder="e.g., Physics, Computer Science" required>
                    </div>
                    <div class="form-group">
                        <label><i class="fas fa-graduation-cap"></i> Class / Grade</label>
                        <input id="roadmapClass" type="text" placeholder="e.g., 10th Grade, B.Tech 2nd Year" required>
                    </div>
                    <div class="form-group">
                        <label><i class="fas fa-clock"></i> Completion Time</label>
                        <input id="roadmapCompletionTime" type="text" placeholder="e.g., 4 weeks, 3 months" required>
                    </div>
                </div>

                <div class="form-row-2">
                    <div class="form-group">
                        <label><i class="fas fa-calendar-alt"></i> Exam Date (Optional)</label>
                        <input id="roadmapExamDate" type="date">
                    </div>
                    <div class="form-group">
                        <label><i class="fas fa-signal"></i> Current Knowledge Level</label>
                        <select id="roadmapCurrentLevel">
                            <option value="Beginner">Beginner - Just starting</option>
                            <option value="Intermediate" selected>Intermediate - Know the basics</option>
                            <option value="Advanced">Advanced - Looking for mastery</option>
                        </select>
                    </div>
                </div>

                <div class="form-group">
                    <label><i class="fas fa-list-ul"></i> Syllabus Topics (Keywords)</label>
                    <textarea id="roadmapTopics" placeholder="Enter topics separated by commas (e.g., Mechanics, Optics, Thermodynamics)" rows="3"></textarea>
                </div>

                <div class="form-group">
                    <label><i class="fas fa-file-pdf"></i> Upload Syllabus PDF (Recommended)</label>
                    <div class="file-upload-wrapper">
                        <input id="roadmapPdf" type="file" accept="application/pdf" class="file-input">
                        <div class="file-upload-design">
                            <i class="fas fa-cloud-upload-alt"></i>
                            <span>Click to upload or drag and drop</span>
                            <p>PDF only (max 10MB)</p>
                        </div>
                    </div>
                </div>

                <div class="roadmap-actions">
                    <button id="generateRoadmapBtn" class="btn btn-primary" type="submit">
                        <i class="fas fa-sparkles"></i> Generate AI Roadmap
                    </button>
                    <button type="button" class="btn btn-secondary" onclick="backToRoadmapCards()">
                        <i class="fas fa-arrow-left"></i> Back to Roadmaps
                    </button>
                </div>
            </form>
        `;
    }
}

function goBackToRoadmapForm() {
    showCreateRoadmapForm();
}

async function generateRoadmap(event) {
    event.preventDefault();
    
    const subject = document.getElementById('roadmapSubject').value.trim();
    const classGrade = document.getElementById('roadmapClass').value.trim();
    const completionTime = document.getElementById('roadmapCompletionTime').value.trim();
    const examDate = document.getElementById('roadmapExamDate').value;
    const currentLevel = document.getElementById('roadmapCurrentLevel').value;
    const topicsText = document.getElementById('roadmapTopics').value.trim();
    const pdfFile = document.getElementById('roadmapPdf').files[0];
    
    const topics = topicsText ? topicsText.split(',').map(t => t.trim()).filter(t => t) : [];
    
    const btn = document.getElementById('generateRoadmapBtn');
    const originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating...';
    
    try {
        const data = {
            subject,
            title: `${subject} Learning Path`,
            class_grade: classGrade,
            completion_time: completionTime,
            exam_date: examDate || null,
            current_level: currentLevel,
            topics,
            priority: 2,
            roadmap_type: 'general'
        };
        
        const result = await API.createMultiRoadmap(data);
        
        if (typeof showToast === 'function') {
            showToast('Roadmap created successfully! 🎉', 'success');
        }
        
        // Clear cache and reload
        roadmapCache = {};
        
        // Go back to cards view and reload
        backToRoadmapCards();
        await loadRoadmapCards(1);
        
        // Open the newly created roadmap
        if (result.id) {
            setTimeout(() => openRoadmapDetail(result.id), 500);
        }
        
    } catch (error) {
        console.error('Failed to create roadmap:', error);
        if (typeof showToast === 'function') {
            showToast('Failed to create roadmap: ' + error.message, 'error');
        }
    } finally {
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
}

function showCreateRoadmapForm() {
    // This will be handled by existing roadmap creation flow
    showSection('roadmap');
    if (typeof goBackToRoadmapForm === 'function') {
        goBackToRoadmapForm();
    }
}

function askHelenaAboutTopic(topicName) {
    if (typeof showSection === 'function' && typeof askAITutor === 'function') {
        showSection('chat');
        askAITutor(`Teach me about ${topicName}`, 'Roadmap topic');
    }
}

function formatDate(dateStr) {
    if (!dateStr) return 'N/A';
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

function closeModal() {
    const modal = document.querySelector('.modal-overlay');
    if (modal) modal.remove();
}

// Escape functions (fallback if not defined globally)
if (typeof escapeHtml === 'undefined') {
    window.escapeHtml = function(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    };
}

if (typeof escapeJsStr === 'undefined') {
    window.escapeJsStr = function(text) {
        return (text || '')
            .replace(/\\/g, '\\\\')
            .replace(/'/g, "\\'")
            .replace(/"/g, '\\"')
            .replace(/\n/g, ' ')
            .replace(/\r/g, '');
    };
}

// Initialize on page load
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        if (document.getElementById('roadmapCardsContainer')) {
            loadRoadmapCards(1);
        }
    });
} else {
    if (document.getElementById('roadmapCardsContainer')) {
        loadRoadmapCards(1);
    }
}
