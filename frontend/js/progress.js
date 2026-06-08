// ===== DASHBOARD & PROGRESS =====

// Helena Insight Banner
function renderHelenaInsightBanner(helenaData) {
    if (!helenaData || !helenaData.profile) return '';
    
    const profile = helenaData.profile;
    const streak = profile.study_streak || 0;
    const engagement = profile.engagement_score || 0;
    const motivationMsg = profile.motivation_message || "Let's learn something new today!";
    
    let streakIcon = 'fa-fire';
    let streakColor = '#ef4444';
    if (streak >= 7) {
        streakIcon = 'fa-crown';
        streakColor = '#f59e0b';
    }
    
    let engagementColor = '#ef4444';
    if (engagement >= 70) engagementColor = '#10b981';
    else if (engagement >= 40) engagementColor = '#f59e0b';
    
    return `
        <div style="background: linear-gradient(135deg, rgba(99, 102, 241, 0.15), rgba(168, 85, 247, 0.15)); 
                    border: 1px solid rgba(99, 102, 241, 0.3); 
                    border-radius: 16px; 
                    padding: 24px; 
                    margin-bottom: 24px;
                    display: flex;
                    align-items: center;
                    gap: 20px;">
            <div style="width: 60px; 
                        height: 60px; 
                        border-radius: 50%; 
                        background: linear-gradient(135deg, #6366f1, #a855f7); 
                        display: flex; 
                        align-items: center; 
                        justify-content: center; 
                        font-size: 28px; 
                        color: white;
                        flex-shrink: 0;">
                <i class="fas fa-graduation-cap"></i>
            </div>
            <div style="flex: 1;">
                <h3 style="margin: 0 0 8px 0; font-size: 18px; color: #f1f5f9; display: flex; align-items: center; gap: 10px;">
                    <span>Helena's Message</span>
                    ${streak > 0 ? `<span style="display: inline-flex; align-items: center; gap: 6px; font-size: 14px; color: ${streakColor}; background: rgba(239, 68, 68, 0.1); padding: 4px 12px; border-radius: 20px;"><i class="fas ${streakIcon}"></i> ${streak} day streak!</span>` : ''}
                </h3>
                <p style="margin: 0; color: #cbd5e1; font-size: 15px; line-height: 1.5;">${escapeHtml(motivationMsg)}</p>
                <div style="display: flex; gap: 20px; margin-top: 12px; font-size: 13px;">
                    <span style="color: #94a3b8;">
                        <i class="fas fa-chart-line" style="color: ${engagementColor};"></i> 
                        Engagement: <strong style="color: ${engagementColor};">${engagement}%</strong>
                    </span>
                    <span style="color: #94a3b8;">
                        <i class="fas fa-brain" style="color: #818cf8;"></i> 
                        Level: <strong style="color: #818cf8;">${escapeHtml(profile.motivation_level || 'medium')}</strong>
                    </span>
                </div>
            </div>
            <button onclick="showSection('chat')" 
                    style="background: linear-gradient(135deg, #6366f1, #a855f7); 
                           border: none; 
                           color: white; 
                           padding: 12px 24px; 
                           border-radius: 10px; 
                           font-size: 14px; 
                           font-weight: 600; 
                           cursor: pointer; 
                           white-space: nowrap;
                           transition: transform 0.2s;">
                <i class="fas fa-comments"></i> Chat with Helena
            </button>
        </div>
    `;
}

// Helena Insight Cards
function renderHelenaInsightCards(helenaData) {
    if (!helenaData || !helenaData.profile) return '';
    
    const profile = helenaData.profile;
    const achievements = helenaData.achievements || [];
    const recommendations = helenaData.recommendations || [];
    const topicPerfs = helenaData.topic_performances || [];
    
    const weakTopics = profile.weak_topics || [];
    const strongTopics = profile.strong_topics || [];
    const masteredTopics = profile.mastered_topics || [];
    
    return `
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; margin-bottom: 30px;">
            <!-- Weak Topics Card -->
            ${weakTopics.length > 0 ? `
            <div style="background: rgba(239, 68, 68, 0.1); 
                        border: 1px solid rgba(239, 68, 68, 0.3); 
                        border-radius: 12px; 
                        padding: 20px;">
                <h4 style="margin: 0 0 12px 0; 
                           font-size: 15px; 
                           color: #fca5a5; 
                           display: flex; 
                           align-items: center; 
                           gap: 8px;">
                    <i class="fas fa-exclamation-triangle"></i> Needs Practice
                </h4>
                <div style="display: flex; flex-direction: column; gap: 8px;">
                    ${weakTopics.slice(0, 3).map(topic => `
                        <div style="display: flex; 
                                    align-items: center; 
                                    justify-content: space-between; 
                                    padding: 10px; 
                                    background: rgba(15, 23, 42, 0.5); 
                                    border-radius: 8px;">
                            <span style="color: #f1f5f9; font-size: 14px;">${escapeHtml(topic)}</span>
                            <button onclick="askAITutor('Help me improve in ${escapeJsStr(topic)}', 'Dashboard weak topic')" 
                                    style="background: rgba(99, 102, 241, 0.2); 
                                           border: 1px solid rgba(99, 102, 241, 0.4); 
                                           color: #818cf8; 
                                           padding: 4px 12px; 
                                           border-radius: 6px; 
                                           font-size: 12px; 
                                           cursor: pointer; 
                                           white-space: nowrap;">
                                <i class="fas fa-robot"></i> Practice
                            </button>
                        </div>
                    `).join('')}
                </div>
            </div>
            ` : ''}
            
            <!-- Mastered Topics Card -->
            ${masteredTopics.length > 0 ? `
            <div style="background: rgba(16, 185, 129, 0.1); 
                        border: 1px solid rgba(16, 185, 129, 0.3); 
                        border-radius: 12px; 
                        padding: 20px;">
                <h4 style="margin: 0 0 12px 0; 
                           font-size: 15px; 
                           color: #34d399; 
                           display: flex; 
                           align-items: center; 
                           gap: 8px;">
                    <i class="fas fa-trophy"></i> Mastered Topics
                </h4>
                <div style="display: flex; flex-wrap: wrap; gap: 8px;">
                    ${masteredTopics.slice(0, 5).map(topic => `
                        <span style="background: rgba(16, 185, 129, 0.15); 
                                     border: 1px solid rgba(16, 185, 129, 0.3); 
                                     color: #34d399; 
                                     padding: 6px 14px; 
                                     border-radius: 20px; 
                                     font-size: 13px; 
                                     display: inline-flex; 
                                     align-items: center; 
                                     gap: 6px;">
                            <i class="fas fa-check-circle"></i> ${escapeHtml(topic)}
                        </span>
                    `).join('')}
                </div>
            </div>
            ` : ''}
            
            <!-- Achievements Card -->
            ${achievements.length > 0 ? `
            <div style="background: rgba(245, 158, 11, 0.1); 
                        border: 1px solid rgba(245, 158, 11, 0.3); 
                        border-radius: 12px; 
                        padding: 20px;">
                <h4 style="margin: 0 0 12px 0; 
                           font-size: 15px; 
                           color: #fbbf24; 
                           display: flex; 
                           align-items: center; 
                           gap: 8px;">
                    <i class="fas fa-award"></i> Recent Achievements
                </h4>
                <div style="display: flex; flex-direction: column; gap: 10px;">
                    ${achievements.slice(0, 3).map(ach => `
                        <div style="display: flex; 
                                    align-items: center; 
                                    gap: 12px; 
                                    padding: 10px; 
                                    background: rgba(15, 23, 42, 0.5); 
                                    border-radius: 8px;">
                            <div style="width: 36px; 
                                        height: 36px; 
                                        border-radius: 50%; 
                                        background: ${ach.color || '#f59e0b'}; 
                                        display: flex; 
                                        align-items: center; 
                                        justify-content: center; 
                                        color: white; 
                                        font-size: 16px;">
                                <i class="fas ${ach.icon || 'fa-trophy'}"></i>
                            </div>
                            <div style="flex: 1;">
                                <div style="color: #f1f5f9; font-size: 14px; font-weight: 600;">${escapeHtml(ach.name)}</div>
                                <div style="color: #94a3b8; font-size: 12px;">${escapeHtml(ach.description)}</div>
                            </div>
                        </div>
                    `).join('')}
                </div>
            </div>
            ` : ''}
        </div>
        
        <!-- Recommendations Section -->
        ${recommendations.length > 0 ? `
        <div style="background: rgba(30, 41, 59, 0.8); 
                    border: 1px solid rgba(255, 255, 255, 0.08); 
                    border-radius: 12px; 
                    padding: 24px; 
                    margin-bottom: 30px;">
            <h3 style="margin: 0 0 16px 0; 
                       font-size: 18px; 
                       color: #f1f5f9; 
                       display: flex; 
                       align-items: center; 
                       gap: 10px;">
                <i class="fas fa-lightbulb" style="color: #fbbf24;"></i> Helena's Recommendations
            </h3>
            <div style="display: grid; gap: 12px;">
                ${recommendations.slice(0, 4).map(rec => {
                    const actionData = rec.action_data || {};
                    let actionButton = '';
                    
                    if (rec.type === 'quiz' && actionData.topic) {
                        actionButton = `<button onclick="showSection('quiz'); document.getElementById('quizTopic').value='${escapeJsStr(actionData.topic)}';" 
                                               style="background: rgba(99, 102, 241, 0.2); 
                                                      border: 1px solid rgba(99, 102, 241, 0.4); 
                                                      color: #818cf8; 
                                                      padding: 6px 16px; 
                                                      border-radius: 8px; 
                                                      font-size: 13px; 
                                                      cursor: pointer; 
                                                      white-space: nowrap;">
                                            <i class="fas fa-play"></i> Start Quiz
                                        </button>`;
                    } else if (rec.type === 'chat' || rec.type === 'topic_review') {
                        const question = actionData.topic ? `Teach me about ${actionData.topic}` : rec.title;
                        actionButton = `<button onclick="askAITutor('${escapeJsStr(question)}', 'Helena recommendation')" 
                                               style="background: rgba(139, 92, 246, 0.2); 
                                                      border: 1px solid rgba(139, 92, 246, 0.4); 
                                                      color: #a78bfa; 
                                                      padding: 6px 16px; 
                                                      border-radius: 8px; 
                                                      font-size: 13px; 
                                                      cursor: pointer; 
                                                      white-space: nowrap;">
                                            <i class="fas fa-comments"></i> Ask Helena
                                        </button>`;
                    }
                    
                    const priorityColor = rec.priority >= 3 ? '#ef4444' : (rec.priority >= 2 ? '#f59e0b' : '#6b7280');
                    
                    return `
                        <div style="display: flex; 
                                    align-items: center; 
                                    justify-content: space-between; 
                                    gap: 16px; 
                                    padding: 16px; 
                                    background: rgba(15, 23, 42, 0.6); 
                                    border-left: 3px solid ${priorityColor}; 
                                    border-radius: 8px;">
                            <div style="flex: 1;">
                                <div style="color: #f1f5f9; font-size: 15px; font-weight: 600; margin-bottom: 4px;">
                                    ${escapeHtml(rec.title)}
                                </div>
                                <div style="color: #94a3b8; font-size: 13px;">
                                    ${escapeHtml(rec.description)}
                                </div>
                            </div>
                            ${actionButton}
                        </div>
                    `;
                }).join('')}
            </div>
        </div>
        ` : ''}
    `;
}

/** Refresh dashboard if the user is currently viewing it (after quiz/chat). */
async function refreshDashboardIfVisible() {
    const section = document.getElementById('dashboardSection');
    if (section && section.style.display !== 'none') {
        await loadDashboard();
        return;
    }
    try {
        if (typeof API.syncDashboard === 'function') {
            await API.syncDashboard();
        }
    } catch (e) {
        console.warn('Background dashboard sync failed:', e);
    }
}
window.refreshDashboardIfVisible = refreshDashboardIfVisible;

async function loadDashboard() {
    const container = document.getElementById('dashboardContent');
    if (!container) return;
    
    container.innerHTML = `
        <div class="loading-spinner">
            <i class="fas fa-spinner fa-spin"></i>
            <p>Helena is gathering your learning insights...</p>
        </div>
    `;

    try {
        const dashboardData = await API.getDashboard();

        if (!dashboardData || !dashboardData.stats) {
            throw new Error("Invalid dashboard data received");
        }

        // Load Helena intelligence data
        let helenaData = null;
        try {
            helenaData = await API.getHelenaProfile();
        } catch (e) {
            console.warn('Helena profile not available:', e);
        }

        renderDashboard(dashboardData, null, helenaData);

        API.getAIAnalysis()
            .then(aiAnalysisData => {
                renderDashboard(dashboardData, aiAnalysisData, helenaData);
            })
            .catch(aiError => {
                console.warn('AI analysis not available:', aiError.message);
            });
    } catch (error) {
        const errorMsg = error.message;
        
        container.innerHTML = `
            <div class="empty-state">
                <i class="fas fa-chart-line" style="opacity: 0.2;"></i>
                <h3>Oops! Dashboard is sleeping</h3>
                <p>${errorMsg}</p>
                <button class="btn btn-primary" onclick="loadDashboard()" style="margin-top: 15px;">
                    <i class="fas fa-sync"></i> Try Again
                </button>
            </div>
        `;
    }
}

// escapeHtml is defined in app.js — only define here as fallback
if (typeof escapeHtml === 'undefined') {
    window.escapeHtml = function(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    };
}

// Escape a string for safe use inside a JS string literal in an onclick attribute
function escapeJsStr(text) {
    return (text || '')
        .replace(/\\/g, '\\\\')
        .replace(/'/g, "\\'")
        .replace(/"/g, '\\"')
        .replace(/\n/g, ' ')
        .replace(/\r/g, '');
}

function renderDashboard(data, aiAnalysis, helenaData) {
    const container = document.getElementById('dashboardContent');
    const stats = data.stats;
    const analytics = data.analytics || {};

    if (!aiAnalysis && analytics.subject_breakdown && analytics.subject_breakdown.length > 0) {
        aiAnalysis = {
            subject_breakdown: analytics.subject_breakdown.map(s => ({
                subject: s.subject,
                average_score: s.average_score,
                quizzes_taken: s.quizzes_taken,
                trend: s.trend,
            })),
            performance_metrics: {
                average_score: stats.average_score,
                accuracy_rate: stats.accuracy_rate || analytics.accuracy_rate,
                subjects_studied: stats.subjects_studied || analytics.subjects_studied?.length || 0,
                total_quizzes: stats.total_quizzes,
            },
            ai_insights: {
                assessment: buildAnalyticsAssessment(analytics, stats),
                strengths: (analytics.strong_subjects || []).map(s => `Strong in ${s}`),
                weaknesses: (analytics.weak_subjects || []).map(s => `${s} needs more practice`),
                recommendations: analytics.recommended_topics || [],
                focus_areas: (analytics.weak_concepts || []).map(c => c.concept).slice(0, 5),
                strategies: analytics.recommended_topics || [],
                predictions: [`Learning progress: ${Math.round(analytics.learning_progress_pct || 0)}% overall`],
            },
        };
    }

    const statsHtml = `
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-card-icon purple"><i class="fas fa-comments"></i></div>
                <div class="stat-card-info">
                    <span class="stat-card-value">${stats.total_conversations}</span>
                    <span class="stat-card-label">Total Chats</span>
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-card-icon blue"><i class="fas fa-paper-plane"></i></div>
                <div class="stat-card-info">
                    <span class="stat-card-value">${stats.total_messages}</span>
                    <span class="stat-card-label">Messages</span>
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-card-icon green"><i class="fas fa-clipboard-check"></i></div>
                <div class="stat-card-info">
                    <span class="stat-card-value">${stats.total_quizzes}</span>
                    <span class="stat-card-label">Quizzes</span>
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-card-icon amber"><i class="fas fa-trophy"></i></div>
                <div class="stat-card-info">
                    <span class="stat-card-value">${stats.average_score}%</span>
                    <span class="stat-card-label">Avg. Score</span>
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-card-icon" style="background:rgba(16,185,129,0.15);color:#10b981;"><i class="fas fa-bullseye"></i></div>
                <div class="stat-card-info">
                    <span class="stat-card-value">${stats.accuracy_rate ?? analytics.accuracy_rate ?? 0}%</span>
                    <span class="stat-card-label">Accuracy</span>
                </div>
            </div>
            <div class="stat-card">
                <div class="stat-card-icon" style="background:rgba(99,102,241,0.15);color:#818cf8;"><i class="fas fa-chart-line"></i></div>
                <div class="stat-card-info">
                    <span class="stat-card-value">${Math.round(stats.learning_progress_pct ?? analytics.learning_progress_pct ?? 0)}%</span>
                    <span class="stat-card-label">Progress</span>
                </div>
            </div>
        </div>
        ${renderConnectedModulesPanel(analytics)}
    `;

    const subjects = data.subjects || [];
    const subjectsListHtml = subjects.length > 0
        ? subjects.map(s => {
            const maxCount = Math.max(...subjects.map(x => x.count), 1);
            const width = (s.count / maxCount * 100);
            return `
                <div class="subject-row">
                    <div class="subject-info">
                        <span class="subject-name">${escapeHtml(s.name)}</span>
                        <span class="subject-val">${s.count} sessions</span>
                    </div>
                    <div class="subject-progress"><div class="subject-progress-fill" style="width: ${width}%"></div></div>
                </div>
            `;
        }).join('')
        : `<div class="empty-state-mini">No subject data found</div>`;

    container.innerHTML = `
        ${renderHelenaInsightBanner(helenaData)}
        
        ${statsHtml}
        
        ${renderHelenaInsightCards(helenaData)}
        
        <div class="dashboard-grid">
            <div class="dashboard-card main-chart">
                <div class="card-header">
                    <h3><i class="fas fa-chart-line"></i> Learning Activity</h3>
                    <div class="card-actions">
                        <button class="btn-icon active">Week</button>
                        <button class="btn-icon">Month</button>
                    </div>
                </div>
                <div class="chart-container">
                    <canvas id="subjectsChart"></canvas>
                </div>
            </div>

            <div class="dashboard-card side-list">
                <div class="card-header">
                    <h3><i class="fas fa-book"></i> Focus Areas</h3>
                </div>
                <div class="subject-list">
                    ${subjectsListHtml}
                </div>
            </div>

            <div class="dashboard-card">
                <div class="card-header">
                    <h3><i class="fas fa-bullseye"></i> Proficiency Radar</h3>
                </div>
                <div class="chart-container-sm">
                    <canvas id="radarChart"></canvas>
                </div>
            </div>

            <div class="dashboard-card">
                <div class="card-header">
                    <h3><i class="fas fa-history"></i> Recent Performance</h3>
                </div>
                <div class="chart-container-sm">
                    <canvas id="scoresChart"></canvas>
                </div>
            </div>
        </div>

        ${renderPerformanceTrends(aiAnalysis)}

        <!-- AI Performance Analysis -->
        ${renderAIAnalysis(aiAnalysis)}
    `;

    setTimeout(() => {
        try {
            renderDashboardCharts(data, aiAnalysis);
        } catch (e) {
            console.error('Charts failed to render', e);
        }
    }, 100);
}

function renderDashboardCharts(data, aiAnalysis) {
    if (typeof Chart === 'undefined') return;
    window.__AITUTOR_CHART_INSTANCES = window.__AITUTOR_CHART_INSTANCES || {};

    const chartOptions = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                display: false
            }
        },
        scales: {
            y: {
                beginAtZero: true,
                grid: { color: 'rgba(255, 255, 255, 0.05)' },
                ticks: { color: '#94a3b8', font: { size: 10 } }
            },
            x: {
                grid: { display: false },
                ticks: { color: '#94a3b8', font: { size: 10 } }
            }
        }
    };

    // 1. Activity Bar Chart
    const subjects = data.subjects || [];
    const labels = subjects.map(s => s.name);
    const counts = subjects.map(s => s.count);
    
    const activityCtx = document.getElementById('subjectsChart');
    if (activityCtx) {
        if (window.__AITUTOR_CHART_INSTANCES.activity) window.__AITUTOR_CHART_INSTANCES.activity.destroy();
        window.__AITUTOR_CHART_INSTANCES.activity = new Chart(activityCtx, {
            type: 'bar',
            data: {
                labels,
                datasets: [{
                    label: 'Sessions',
                    data: counts,
                    backgroundColor: 'rgba(99, 102, 241, 0.5)',
                    borderColor: '#6366f1',
                    borderWidth: 2,
                    borderRadius: 5
                }]
            },
            options: chartOptions
        });
    }

    // 2. Proficiency Radar Chart
    const radarCtx = document.getElementById('radarChart');
    if (radarCtx && aiAnalysis && aiAnalysis.subject_breakdown) {
        const radarLabels = aiAnalysis.subject_breakdown.map(s => s.subject);
        const radarData = aiAnalysis.subject_breakdown.map(s => s.average_score);
        
        if (window.__AITUTOR_CHART_INSTANCES.radar) window.__AITUTOR_CHART_INSTANCES.radar.destroy();
        window.__AITUTOR_CHART_INSTANCES.radar = new Chart(radarCtx, {
            type: 'radar',
            data: {
                labels: radarLabels,
                datasets: [{
                    label: 'Score',
                    data: radarData,
                    backgroundColor: 'rgba(168, 85, 247, 0.2)',
                    borderColor: '#a855f7',
                    pointBackgroundColor: '#a855f7',
                    borderWidth: 2
                }]
            },
            options: {
                ...chartOptions,
                scales: {
                    r: {
                        angleLines: { color: 'rgba(255, 255, 255, 0.05)' },
                        grid: { color: 'rgba(255, 255, 255, 0.05)' },
                        pointLabels: { color: '#94a3b8', font: { size: 10 } },
                        ticks: { display: false },
                        suggestedMin: 0,
                        suggestedMax: 100
                    }
                }
            }
        });
    }

    // 3. Recent Performance Line Chart
    const scoresCtx = document.getElementById('scoresChart');
    if (scoresCtx && data.recent_quizzes) {
        const quizLabels = data.recent_quizzes.slice().reverse().map((_, i) => `Q${i+1}`);
        const quizScores = data.recent_quizzes.slice().reverse().map(q => q.score);
        
        if (window.__AITUTOR_CHART_INSTANCES.scores) window.__AITUTOR_CHART_INSTANCES.scores.destroy();
        window.__AITUTOR_CHART_INSTANCES.scores = new Chart(scoresCtx, {
            type: 'line',
            data: {
                labels: quizLabels,
                datasets: [{
                    label: 'Score',
                    data: quizScores,
                    borderColor: '#10b981',
                    backgroundColor: 'rgba(16, 185, 129, 0.1)',
                    fill: true,
                    tension: 0.4,
                    pointRadius: 4,
                    pointHoverRadius: 6
                }]
            },
            options: chartOptions
        });
    }
}

function renderAIAnalysis(aiAnalysis) {
    if (!aiAnalysis || !aiAnalysis.ai_insights) {
        return `
            <div class="ai-analysis-section">
                <div class="ai-analysis-header">
                    <h3><i class="fas fa-brain"></i> AI Performance Analysis</h3>
                    <div class="ai-insight-badge">
                        <i class="fas fa-robot"></i>
                        Powered by AI
                    </div>
                </div>
                <div class="ai-assessment-card">
                    <div class="assessment-header">
                        <h4><i class="fas fa-info-circle"></i> AI Analysis Unavailable</h4>
                    </div>
                    <p class="assessment-text">
                        Personalized AI insights are temporarily unavailable. Your core learning metrics, charts,
                        quiz history, and roadmap tracking are still available.
                    </p>
                    <div style="text-align: center; margin-top: 20px;">
                        <button class="btn btn-primary" onclick="loadDashboard()">
                            <i class="fas fa-sync"></i> Retry Analysis
                        </button>
                    </div>
                </div>
            </div>
        `;
    }

    const insights = aiAnalysis.ai_insights;
    const metrics = aiAnalysis.performance_metrics;
    const focusAreas = insights.focus_areas || insights.strategies || [];

    return `
        <div class="ai-analysis-section">
            <div class="ai-analysis-header">
                <h3><i class="fas fa-brain"></i> AI Performance Analysis</h3>
                <div class="ai-insight-badge">
                    <i class="fas fa-robot"></i>
                    Powered by AI
                </div>
            </div>

            <!-- Assessment Overview -->
            <div class="ai-assessment-card">
                <div class="assessment-header">
                    <h4><i class="fas fa-chart-line"></i> Performance Overview</h4>
                </div>
                <p class="assessment-text">${escapeHtml(insights.assessment || 'Analysis in progress...')}</p>

                <div class="metrics-grid">
                    <div class="metric-item">
                        <span class="metric-value">${metrics.average_score}%</span>
                        <span class="metric-label">Avg Score</span>
                    </div>
                    <div class="metric-item">
                        <span class="metric-value">${metrics.accuracy_rate}%</span>
                        <span class="metric-label">Accuracy</span>
                    </div>
                    <div class="metric-item">
                        <span class="metric-value">${metrics.subjects_studied}</span>
                        <span class="metric-label">Subjects</span>
                    </div>
                    <div class="metric-item">
                        <span class="metric-value">${metrics.total_quizzes}</span>
                        <span class="metric-label">Quizzes</span>
                    </div>
                </div>
            </div>

            <!-- Strengths & Weaknesses -->
            <div class="insights-grid">
                <div class="insight-card strengths">
                    <h4><i class="fas fa-star"></i> Strengths</h4>
                    <ul>
                        ${(insights.strengths || []).map(strength =>
                            `<li>${escapeHtml(strength)}</li>`
                        ).join('')}
                    </ul>
                </div>

                <div class="insight-card weaknesses">
                    <h4><i class="fas fa-exclamation-triangle"></i> Areas for Improvement</h4>
                    <ul>
                        ${(insights.weaknesses || []).map(weakness =>
                            `<li style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
                                <span>${escapeHtml(weakness)}</span>
                                <button onclick="askAITutor('Help me improve in: ${escapeJsStr(weakness)}', 'Dashboard weakness alert')" 
                                    style="background:rgba(99,102,241,0.15);border:1px solid rgba(99,102,241,0.3);color:#818cf8;border-radius:6px;padding:2px 8px;font-size:11px;cursor:pointer;white-space:nowrap;">
                                    <i class="fas fa-robot"></i> Ask AI
                                </button>
                            </li>`
                        ).join('')}
                    </ul>
                </div>
            </div>

            <!-- Recommendations -->
            <div class="recommendations-card">
                <h4><i class="fas fa-lightbulb"></i> AI Recommendations</h4>
                <div class="recommendations-list">
                    ${(insights.recommendations || []).map(rec =>
                        `<div class="recommendation-item" style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
                            <div style="display:flex;align-items:center;gap:10px;flex:1;">
                                <i class="fas fa-check-circle"></i>
                                <span>${escapeHtml(rec)}</span>
                            </div>
                            <button onclick="askAITutor('${escapeJsStr(rec)}', 'AI recommendation from dashboard')" 
                                style="background:rgba(16,185,129,0.15);border:1px solid rgba(16,185,129,0.3);color:#34d399;border-radius:6px;padding:3px 10px;font-size:11px;cursor:pointer;white-space:nowrap;">
                                <i class="fas fa-comments"></i> Start
                            </button>
                        </div>`
                    ).join('')}
                </div>
            </div>

            <!-- Focus Areas -->
            <div class="strategies-card">
                <h4><i class="fas fa-bullseye"></i> Topics to Focus On</h4>
                <div class="strategies-list">
                    ${focusAreas.map(item =>
                        `<div class="strategy-item" style="display:flex;align-items:center;justify-content:space-between;gap:12px;">
                            <div style="display:flex;align-items:center;gap:10px;flex:1;">
                                <i class="fas fa-book-open"></i>
                                <span>${escapeHtml(item)}</span>
                            </div>
                            <button onclick="askAITutor('Teach me about: ${escapeJsStr(item)}', 'Focus area from dashboard')" 
                                style="background:rgba(139,92,246,0.15);border:1px solid rgba(139,92,246,0.3);color:#a78bfa;border-radius:6px;padding:3px 10px;font-size:11px;cursor:pointer;white-space:nowrap;">
                                <i class="fas fa-graduation-cap"></i> Learn
                            </button>
                        </div>`
                    ).join('')}
                </div>
            </div>

            <!-- Future Predictions -->
            <div class="predictions-card">
                <h4><i class="fas fa-chart-line"></i> Predictions & Goals</h4>
                <div class="predictions-list">
                    ${(insights.predictions || []).map(prediction =>
                        `<div class="prediction-item">
                            <i class="fas fa-arrow-right"></i>
                            <span>${escapeHtml(prediction)}</span>
                        </div>`
                    ).join('')}
                </div>
            </div>

            <!-- AI Tutor Quick Start -->
            <div style="margin-top:20px;padding:18px;background:linear-gradient(135deg,rgba(99,102,241,0.1),rgba(168,85,247,0.1));border:1px solid rgba(99,102,241,0.2);border-radius:12px;text-align:center;">
                <p style="color:#94a3b8;font-size:14px;margin:0 0 12px;">Have a doubt about any topic? Your AI Teacher is ready!</p>
                <button onclick="showSection('chat')" 
                    style="background:linear-gradient(135deg,#6366f1,#a855f7);border:none;color:white;padding:10px 24px;border-radius:8px;font-size:14px;font-weight:600;cursor:pointer;display:inline-flex;align-items:center;gap:8px;">
                    <i class="fas fa-comments"></i> Open Chat with Helena
                </button>
            </div>
        </div>
    `;
}

function buildAnalyticsAssessment(analytics, stats) {
    const subjects = (analytics.subjects_studied || []).length;
    const quizzes = stats.total_quizzes || 0;
    const chats = stats.total_messages || 0;
    if (quizzes === 0 && chats === 0) {
        return 'Start chatting with Helena or take a quiz to build your personalized learning analytics.';
    }
    return `You have studied ${subjects} subject(s), completed ${quizzes} quiz(es) with ${stats.accuracy_rate || 0}% accuracy, and sent ${chats} chat messages. Overall learning progress is ${Math.round(analytics.learning_progress_pct || 0)}%.`;
}

function renderConnectedModulesPanel(analytics) {
    const frequent = analytics.frequent_chat_topics || [];
    const weak = analytics.weak_subjects || [];
    const strong = analytics.strong_subjects || [];
    const recommended = analytics.recommended_topics || [];

    if (!frequent.length && !weak.length && !strong.length) return '';

    return `
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px;margin-bottom:24px;">
            ${strong.length ? `
            <div style="background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.25);border-radius:12px;padding:16px;">
                <h4 style="margin:0 0 10px;color:#34d399;font-size:14px;"><i class="fas fa-star"></i> Strong Subjects</h4>
                <div style="display:flex;flex-wrap:wrap;gap:6px;">
                    ${strong.map(s => `<span style="font-size:12px;padding:4px 10px;background:rgba(16,185,129,0.15);color:#6ee7b7;border-radius:6px;">${escapeHtml(s)}</span>`).join('')}
                </div>
            </div>` : ''}
            ${weak.length ? `
            <div style="background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.25);border-radius:12px;padding:16px;">
                <h4 style="margin:0 0 10px;color:#fca5a5;font-size:14px;"><i class="fas fa-exclamation-circle"></i> Needs Improvement</h4>
                <div style="display:flex;flex-wrap:wrap;gap:6px;">
                    ${weak.map(s => `<span style="font-size:12px;padding:4px 10px;background:rgba(239,68,68,0.12);color:#fca5a5;border-radius:6px;">${escapeHtml(s)}</span>`).join('')}
                </div>
            </div>` : ''}
            ${frequent.length ? `
            <div style="background:rgba(6,182,212,0.08);border:1px solid rgba(6,182,212,0.25);border-radius:12px;padding:16px;">
                <h4 style="margin:0 0 10px;color:#67e8f9;font-size:14px;"><i class="fas fa-comments"></i> Frequent Chat Topics</h4>
                ${frequent.slice(0, 4).map(t => `
                    <div style="font-size:12px;color:#cbd5e1;margin-bottom:6px;display:flex;justify-content:space-between;">
                        <span>${escapeHtml(t.topic)}</span>
                        <span style="color:#94a3b8;">${t.count} msgs</span>
                    </div>
                `).join('')}
            </div>` : ''}
            ${recommended.length ? `
            <div style="background:rgba(99,102,241,0.08);border:1px solid rgba(99,102,241,0.25);border-radius:12px;padding:16px;">
                <h4 style="margin:0 0 10px;color:#a5b4fc;font-size:14px;"><i class="fas fa-lightbulb"></i> Study Next</h4>
                ${recommended.slice(0, 3).map(r => `
                    <div style="font-size:12px;color:#cbd5e1;margin-bottom:8px;">• ${escapeHtml(r)}</div>
                `).join('')}
                <div style="display:flex;gap:8px;margin-top:10px;">
                    <button onclick="showSection('quiz')" class="btn btn-primary" style="padding:6px 12px;font-size:12px;"><i class="fas fa-clipboard-check"></i> Quiz</button>
                    <button onclick="showSection('chat')" class="btn btn-secondary" style="padding:6px 12px;font-size:12px;"><i class="fas fa-comments"></i> Chat</button>
                </div>
            </div>` : ''}
        </div>
    `;
}

function renderPerformanceTrends(aiAnalysis) {
    if (!aiAnalysis || !aiAnalysis.subject_breakdown || aiAnalysis.subject_breakdown.length === 0) {
        return '';
    }

    const subjects = aiAnalysis.subject_breakdown;
    const maxScore = Math.max(...subjects.map(s => s.average_score), 100);

    return `
        <div class="performance-trends-section">
            <h3><i class="fas fa-chart-bar"></i> Subject Performance Trends</h3>
            <div class="trends-chart">
                ${subjects.map(subject => {
                    const percentage = (subject.average_score / maxScore) * 100;
                    const trendIcon = subject.trend === 'improving' ? 'fa-arrow-up' :
                                    subject.trend === 'declining' ? 'fa-arrow-down' : 'fa-minus';
                    const trendColor = subject.trend === 'improving' ? '#10b981' :
                                     subject.trend === 'declining' ? '#ef4444' : '#6b7280';

                    return `
                        <div class="trend-item">
                            <div class="trend-info">
                                <span class="trend-subject">${escapeHtml(subject.subject)}</span>
                                <div class="trend-meta">
                                    <span class="trend-score">${subject.average_score}%</span>
                                    <span class="trend-count">${subject.quizzes_taken} quizzes</span>
                                </div>
                            </div>
                            <div class="trend-bar-container">
                                <div class="trend-bar" style="width: ${percentage}%"></div>
                            </div>
                            <div class="trend-indicator">
                                <i class="fas ${trendIcon}" style="color: ${trendColor}"></i>
                            </div>
                        </div>
                    `;
                }).join('')}
            </div>
        </div>
    `;
}

// ===== AI ROADMAP =====

async function initRoadmap() {
    const generator = document.getElementById('roadmapGenerator');
    const content = document.getElementById('roadmapContent');
    
    // Default state: show form, hide content
    generator.style.display = 'block';
    content.style.display = 'none';

    try {
        const data = await API.getRoadmap();
        if (data && data.roadmap) {
            renderRoadmapDisplay(data);
        }
    } catch (error) {
        console.error("No existing roadmap found:", error);
    }
}


async function generateRoadmap(event) {
    event.preventDefault();
    const btn = document.getElementById('generateRoadmapBtn');
    const generator = document.getElementById('roadmapGenerator');
    const content = document.getElementById('roadmapContent');

    // Get form values
    const subject = document.getElementById('roadmapSubject').value;
    const classGrade = document.getElementById('roadmapClass').value.trim();
    const topics = document.getElementById('roadmapTopics').value.trim();
    const pdfFile = document.getElementById('roadmapPdf').files[0];
    const examDate = document.getElementById('roadmapExamDate').value || null;
    const completionTime = document.getElementById('roadmapCompletionTime').value.trim() || null;
    const currentLevel = document.getElementById('roadmapCurrentLevel').value || 'Intermediate';

    if (!subject || !classGrade) {
        showToast('Please fill in Subject and Class/Grade', 'error');
        return;
    }

    if (!pdfFile && !topics) {
        showToast('Please upload a syllabus PDF or enter topic keywords to create a roadmap', 'error');
        return;
    }

    btn.disabled = true;
    const originalText = btn.innerHTML;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Analyzing Syllabus...';
    
    generator.style.display = 'none';
    content.style.display = 'block';
    content.innerHTML = `
        <div style="text-align: center; padding: 50px;">
            <div class="loading-spinner">
                <i class="fas fa-brain fa-spin" style="font-size: 3rem; color: #818cf8; margin-bottom: 20px;"></i>
                <h3 style="color: #f1f5f9;">Helena is analyzing your syllabus...</h3>
                <p style="color: #94a3b8;">Creating a personalized roadmap from your syllabus and progress.</p>
            </div>
        </div>
    `;

    try {
        let data;
        if (pdfFile) {
            data = await API.createRoadmapFromPDF(pdfFile, subject, classGrade, topics, examDate, completionTime, currentLevel);
        } else {
            data = await API.createRoadmap(subject, topics, examDate, completionTime, currentLevel, classGrade);
        }
        renderRoadmapDisplay(data);
    } catch (error) {
        content.innerHTML = `
            <div style="padding: 20px; background: rgba(239, 68, 68, 0.1); border-left: 4px solid #ef4444; border-radius: 8px;">
                <p style="color: #ef4444; margin: 0;"><i class="fas fa-exclamation-triangle"></i> Failed to generate roadmap</p>
                <p style="color: #cbd5e1; font-size: 13px; margin-top: 8px;">${error.message}</p>
                <button onclick="goBackToRoadmapForm()" class="btn btn-secondary" style="margin-top: 15px;">Try Again</button>
            </div>
        `;
    } finally {
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
}

function renderRoadmapDisplay(data) {
    const generator = document.getElementById('roadmapGenerator');
    const content = document.getElementById('roadmapContent');
    const { roadmap, topics, subject, exam_date, completion_time, current_level } = data;

    generator.style.display = 'none';
    content.style.display = 'block';

    // Calculate progress
    const totalTopics = topics ? topics.length : 0;
    const completedTopics = topics ? topics.filter(t => t.completed).length : 0;
    const progressPercent = totalTopics > 0 ? Math.round((completedTopics / totalTopics) * 100) : 0;

    // Timeline calculation
    const daysLeft = exam_date ? Math.ceil((new Date(exam_date) - new Date()) / (1000 * 60 * 60 * 24)) : 60;
    const weeksLeft = Math.ceil(daysLeft / 7);

    // Markdown parsing
    let markdownHtml = "";
    if (typeof marked !== 'undefined') {
        markdownHtml = marked.parse(roadmap);
    } else {
        markdownHtml = parseSimpleMarkdown(roadmap);
    }

    let html = `
        <div class="roadmap-container">
            <!-- Header Stats -->
            <div class="roadmap-stats-row" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 15px; margin-bottom: 25px;">
                <div style="background: rgba(99, 102, 241, 0.1); padding: 15px; border-radius: 12px; border-top: 3px solid #818cf8;">
                    <div style="font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: #94a3b8;">Subject</div>
                    <div style="font-size: 16px; font-weight: 700; color: #f1f5f9; margin-top: 5px;">${escapeHtml(subject || 'Personalized')}</div>
                    ${data.class_grade ? `<div style="font-size: 12px; color: #cbd5e1; margin-top: 6px;">Class/Grade: ${escapeHtml(data.class_grade)}</div>` : ''}
                    ${data.exam_date ? `<div style="font-size: 12px; color: #cbd5e1; margin-top: 4px;">Exam Date: ${escapeHtml(data.exam_date)}</div>` : ''}
                </div>
                <div style="background: rgba(16, 185, 129, 0.1); padding: 15px; border-radius: 12px; border-top: 3px solid #34d399;">
                    <div style="font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: #94a3b8;">Status</div>
                    <div style="font-size: 16px; font-weight: 700; color: #f1f5f9; margin-top: 5px;">${progressPercent}% Complete</div>
                </div>
                <div style="background: rgba(245, 158, 11, 0.1); padding: 15px; border-radius: 12px; border-top: 3px solid #fbbf24;">
                    <div style="font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: #94a3b8;">Timeline</div>
                    <div style="font-size: 16px; font-weight: 700; color: #f1f5f9; margin-top: 5px;">${completion_time || (weeksLeft > 0 ? weeksLeft + ' weeks left' : 'Ongoing')}</div>
                </div>
                <div style="background: rgba(139, 92, 246, 0.1); padding: 15px; border-radius: 12px; border-top: 3px solid #a78bfa;">
                    <div style="font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: #94a3b8;">Level</div>
                    <div style="font-size: 16px; font-weight: 700; color: #f1f5f9; margin-top: 5px;">${escapeHtml(current_level || 'Intermediate')}</div>
                </div>
            </div>

            <!-- Overall Progress Bar -->
            <div style="background: rgba(30, 41, 59, 0.8); padding: 20px; border-radius: 12px; margin-bottom: 25px;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                    <h3 style="margin: 0; font-size: 14px; color: #f1f5f9;">Overall Roadmap Completion</h3>
                    <span style="font-size: 14px; font-weight: 600; color: #818cf8;">${completedTopics}/${totalTopics} Topics</span>
                </div>
                <div style="height: 10px; background: rgba(148, 163, 184, 0.1); border-radius: 10px; overflow: hidden;">
                    <div style="width: ${progressPercent}%; height: 100%; background: linear-gradient(90deg, #6366f1, #a855f7); transition: width 0.5s ease;"></div>
                </div>
            </div>

            <!-- Topics Tracking -->
            ${topics && topics.length > 0 ? `
            <div style="background: rgba(30, 41, 59, 0.8); padding: 20px; border-radius: 12px; margin-bottom: 25px;">
                <h3 style="color: #f8fafc; margin: 0 0 15px 0; display: flex; align-items: center; gap: 8px; font-size: 16px;">
                    <i class="fas fa-check-circle" style="color: #818cf8;"></i> Syllabus Tracker
                </h3>
                <div style="display: grid; gap: 10px;">
                    ${topics.map(topic => `
                        <div class="topic-item ${topic.completed ? 'completed' : ''}" 
                             style="background: rgba(15, 23, 42, 0.6); padding: 12px 15px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05); display: flex; align-items: center; gap: 15px; transition: all 0.3s;">
                            <input type="checkbox" 
                                   ${topic.completed ? 'checked' : ''} 
                                   onchange="toggleTopicStatus(${topic.id}, this.checked)"
                                   style="width: 18px; height: 18px; cursor: pointer; accent-color: #6366f1;">
                            <span style="flex: 1; color: ${topic.completed ? '#64748b' : '#f1f5f9'}; text-decoration: ${topic.completed ? 'line-through' : 'none'}; transition: all 0.3s;">
                                ${escapeHtml(topic.name)}
                            </span>
                            <button onclick="askAITutor('Explain this topic in detail: ${escapeJsStr(topic.name)}', 'Roadmap topic', '${escapeJsStr(subject || '')}')" 
                                title="Ask Helena to explain this topic"
                                style="background:rgba(99,102,241,0.15);border:1px solid rgba(99,102,241,0.25);color:#818cf8;border-radius:6px;padding:3px 9px;font-size:11px;cursor:pointer;white-space:nowrap;transition:all 0.2s;">
                                <i class="fas fa-robot"></i> Explain
                            </button>
                            ${topic.completed ? 
                                '<span style="font-size: 11px; color: #10b981; font-weight: 600;"><i class="fas fa-check"></i> Done</span>' : 
                                '<span style="font-size: 11px; color: #94a3b8;">Pending</span>'}
                        </div>
                    `).join('')}
                </div>
            </div>
            ` : ''}

            <!-- AI Content -->
            <div class="markdown-content" style="background: rgba(30, 41, 59, 0.8); padding: 25px; border-radius: 12px; border-left: 4px solid #818cf8;">
                ${markdownHtml}
            </div>

            <div style="margin-top: 25px; display: flex; gap: 10px;">
                <button class="btn btn-secondary" onclick="goBackToRoadmapForm()" style="flex: 1;">
                    <i class="fas fa-redo"></i> Create New Roadmap
                </button>
                <button class="btn btn-primary" onclick="window.print()" style="flex: 1;">
                    <i class="fas fa-print"></i> Print Roadmap
                </button>
            </div>
        </div>
    `;

    content.innerHTML = html;
    
    // Initialize animations after the content is in the DOM, scoped to this roadmap only.
    requestAnimationFrame(() => {
        initScrollReveal(content);
    });
}

function initScrollReveal(root = document) {
    const container = root instanceof Element ? root : document;
    const roadmapSection = document.getElementById('roadmapSection');
    const revealElements = container.querySelectorAll(
        '.roadmap-stats-row, .topic-item, .markdown-content > *, .roadmap-container > div'
    );

    if (!revealElements.length) return;

    if (typeof IntersectionObserver === 'undefined') {
        revealElements.forEach(el => el.classList.add('active'));
        return;
    }

    const isInRoadmapView = (el) => {
        const rect = el.getBoundingClientRect();
        const rootRect = roadmapSection
            ? roadmapSection.getBoundingClientRect()
            : { top: 0, bottom: window.innerHeight };

        return rect.top < rootRect.bottom && rect.bottom > rootRect.top;
    };

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('active');
                observer.unobserve(entry.target);
            }
        });
    }, {
        root: roadmapSection || null,
        threshold: 0.05,
        rootMargin: '0px 0px -5% 0px'
    });
    
    revealElements.forEach(el => {
        if (!el.classList.contains('roadmap-gen-card')) {
            el.classList.add('scroll-reveal');
            if (isInRoadmapView(el)) {
                el.classList.add('active');
            } else {
                observer.observe(el);
            }
        }
    });
}

async function toggleTopicStatus(topicId, isCompleted) {
    try {
        await API.updateTopicStatus(topicId, isCompleted);
        const data = await API.getRoadmap();
        renderRoadmapDisplay(data);
        showToast(`Topic marked as ${isCompleted ? 'completed' : 'incomplete'}`, 'success');
    } catch (error) {
        showToast('Failed to update topic status', 'error');
    }
}

function goBackToRoadmapForm() {
    document.getElementById('roadmapGenerator').style.display = 'block';
    document.getElementById('roadmapContent').style.display = 'none';
}

function resetRoadmapForm() {
    document.getElementById('roadmapSubject').value = '';
    document.getElementById('roadmapClass').value = '';
    document.getElementById('roadmapTopics').value = '';
    document.getElementById('roadmapPdf').value = '';
    document.getElementById('roadmapExamDate').value = '';
    document.getElementById('roadmapCompletionTime').value = '';
    document.getElementById('roadmapCurrentLevel').value = 'Intermediate';
}

function parseSimpleMarkdown(text) {
    if (!text) return '';
    let html = text
        .replace(/^### (.*$)/gim, '<h4 style="margin-top: 15px; margin-bottom: 10px; color: #e2e8f0;">$1</h4>')
        .replace(/^## (.*$)/gim, '<h3 style="margin-top: 20px; margin-bottom: 12px; color: #f8fafc;">$1</h3>')
        .replace(/^# (.*$)/gim, '<h2 style="margin-top: 25px; margin-bottom: 15px; color: #a855f7;">$1</h2>')
        .replace(/\*\*(.*?)\*\*/gim, '<strong style="color: #f1f5f9;">$1</strong>')
        .replace(/\*(.*?)\*/gim, '<em>$1</em>')
        .replace(/^[\*-]\s+(.*)/gim, '<li style="margin-left: 20px; margin-bottom: 5px;">$1</li>')
        .replace(/^\d+\.\s+(.*)/gim, '<li style="margin-left: 20px; margin-bottom: 5px;">$1</li>')
        .replace(/`(.*?)`/gim, '<code style="background: rgba(0,0,0,0.3); padding: 2px 5px; border-radius: 4px; font-family: monospace; color: #818cf8;">$1</code>')
        .replace(/\n\n/gim, '<br><br>');
        
    return html;
}
