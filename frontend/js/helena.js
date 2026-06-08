// ===== HELENA INTELLIGENCE INTEGRATION =====

// Load Helena study streak indicator for sidebar
async function loadHelenaStreakIndicator() {
    try {
        const motivation = await API.getHelenaMotivation();
        const streakContainer = document.getElementById('helenaStreakIndicator');
        if (!streakContainer) return;
        
        const streak = motivation.study_streak || 0;
        const level = motivation.motivation_level || 'medium';
        
        if (streak > 0) {
            const icon = streak >= 7 ? 'fa-crown' : 'fa-fire';
            const color = streak >= 7 ? '#f59e0b' : '#ef4444';
            
            streakContainer.innerHTML = `
                <div style="display: flex; align-items: center; gap: 10px; padding: 12px; background: rgba(99, 102, 241, 0.1); border-radius: 10px; margin: 12px; border: 1px solid rgba(99, 102, 241, 0.2);">
                    <div style="width: 40px; height: 40px; border-radius: 50%; background: ${color}; display: flex; align-items: center; justify-content: center; color: white; font-size: 18px;">
                        <i class="fas ${icon}"></i>
                    </div>
                    <div style="flex: 1;">
                        <div style="font-size: 13px; color: #94a3b8;">Study Streak</div>
                        <div style="font-size: 18px; font-weight: 700; color: ${color};">${streak} Days</div>
                    </div>
                </div>
            `;
        } else {
            streakContainer.innerHTML = `
                <div style="padding: 12px; margin: 12px; background: rgba(99, 102, 241, 0.05); border-radius: 10px; text-align: center; border: 1px solid rgba(99, 102, 241, 0.1);">
                    <div style="font-size: 12px; color: #64748b;">Start your study streak today!</div>
                </div>
            `;
        }
    } catch (error) {
        console.warn('Could not load Helena streak:', error);
    }
}

// Get Helena's adaptive difficulty recommendation
async function getHelenaAdaptiveDifficulty(topic) {
    try {
        const result = await API.getAdaptiveDifficulty(topic);
        return result.recommended_difficulty || 'medium';
    } catch (error) {
        console.warn('Could not get adaptive difficulty:', error);
        return 'medium';
    }
}

// Get Helena's personalized feedback after quiz (prefer server-generated feedback)
async function getHelenaQuizFeedback(score, topic, serverFeedback) {
    if (serverFeedback && serverFeedback.trim()) {
        return serverFeedback;
    }
    try {
        const motivation = await API.getHelenaMotivation();
        return motivation.message || "Great effort! Keep learning and you'll improve.";
    } catch (error) {
        console.warn('Could not load Helena feedback:', error);
        return "Great effort! Keep learning and you'll improve.";
    }
}

// Sync Helena intelligence after important events
async function syncHelenaIntelligence() {
    try {
        await API.syncHelena();
        console.log('Helena intelligence synced');
        loadHelenaStreakIndicator();
        if (typeof refreshDashboardIfVisible === 'function') {
            refreshDashboardIfVisible();
        }
    } catch (error) {
        console.warn('Helena sync failed:', error);
    }
}

// Initialize Helena features when app loads
function initHelenaFeatures() {
    loadHelenaStreakIndicator();
}
