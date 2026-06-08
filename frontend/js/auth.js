// ===== AUTHENTICATION =====

function formatAuthError(error) {
    const msg = error?.message || 'Request failed. Please try again.';
    if (
        msg.includes('fetch') ||
        msg.includes('NetworkError') ||
        msg.includes('Cannot connect') ||
        msg.includes('Cannot reach')
    ) {
        return (
            'Server not reachable. Start the backend (cd backend -> python run.py), ' +
            'then open http://localhost:8000 and sign in again.'
        );
    }
    return msg;
}

async function checkAuthBackendStatus() {
    const ok = await API.checkBackendHealth();
    const errorEl = document.getElementById('authError');
    if (!ok && errorEl) {
        errorEl.textContent =
            'Backend is offline. Run: cd backend -> venv\\Scripts\\activate -> python run.py';
        errorEl.style.display = 'block';
    }
}

function showLogin() {
    document.getElementById('loginForm').style.display = 'block';
    document.getElementById('registerForm').style.display = 'none';
    document.getElementById('authError').style.display = 'none';
    checkAuthBackendStatus();
}

function showRegister() {
    document.getElementById('loginForm').style.display = 'none';
    document.getElementById('registerForm').style.display = 'block';
    document.getElementById('authError').style.display = 'none';
    checkAuthBackendStatus();
}

function showAuthError(message) {
    const errorEl = document.getElementById('authError');
    errorEl.textContent = message;
    errorEl.style.display = 'block';
    setTimeout(() => {
        errorEl.style.display = 'none';
    }, 5000);
}

async function handleLogin(event) {
    event.preventDefault();
    const btn = document.getElementById('loginBtn');
    const username = document.getElementById('loginUsername').value.trim();
    const password = document.getElementById('loginPassword').value;

    if (!username || !password) {
        showAuthError('Please fill in all fields');
        return;
    }

    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Signing In...';

    const loader = document.getElementById('loadingScreen');
    if (loader) {
        loader.style.display = 'flex';
        loader.style.opacity = '1';
    }

    try {
        const data = await API.login(username, password);
        localStorage.setItem('token', data.access_token);
        localStorage.setItem('user', JSON.stringify(data.user));
        showMainApp(data.user);
        if (loader) {
            setTimeout(() => {
                loader.style.opacity = '0';
                setTimeout(() => {
                    loader.style.display = 'none';
                    loader.style.opacity = '1';
                }, 500);
            }, 800);
        }
    } catch (error) {
        if (loader) loader.style.display = 'none';
        showAuthError(formatAuthError(error));
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<span>Sign In</span><i class="fas fa-arrow-right"></i>';
    }
}

async function handleRegister(event) {
    event.preventDefault();
    const btn = document.getElementById('registerBtn');
    const fullName = document.getElementById('regFullName').value.trim();
    const gradeClass = document.getElementById('regClass').value.trim();
    const favoriteSubject = document.getElementById('regSubject').value.trim();
    const username = document.getElementById('regUsername').value.trim();
    const email = document.getElementById('regEmail').value.trim();
    const password = document.getElementById('regPassword').value;

    if (!username || !email || !password || !gradeClass || !favoriteSubject) {
        showAuthError('Please fill in all required fields');
        return;
    }

    if (password.length < 6) {
        showAuthError('Password must be at least 6 characters');
        return;
    }

    btn.disabled = true;
    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Creating Account...';

    const loader = document.getElementById('loadingScreen');
    if (loader) {
        loader.style.display = 'flex';
        loader.style.opacity = '1';
    }

    try {
        const data = await API.register(username, email, password, fullName, gradeClass, favoriteSubject);
        localStorage.setItem('token', data.access_token);
        localStorage.setItem('user', JSON.stringify(data.user));
        showMainApp(data.user);
        showToast('Account created successfully!', 'success');
        if (loader) {
            setTimeout(() => {
                loader.style.opacity = '0';
                setTimeout(() => {
                    loader.style.display = 'none';
                    loader.style.opacity = '1';
                }, 500);
            }, 800);
        }
    } catch (error) {
        if (loader) loader.style.display = 'none';
        showAuthError(formatAuthError(error));
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<span>Create Account</span><i class="fas fa-arrow-right"></i>';
    }
}

function logout() {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    showLandingPage();
    showToast('Logged out successfully', 'info');
}

function showMainApp(user, initialSection = 'chat') {
    document.getElementById('landingPage').style.display = 'none';
    document.getElementById('authScreen').style.display = 'none';
    document.getElementById('mainApp').style.display = 'flex';
    document.body.classList.remove('landing-active');
    document.getElementById('userName').textContent = user.full_name || user.username;
    document.getElementById('userEmail').textContent = user.email;
    initApp(initialSection);
}
// ===== PROFILE SETTINGS =====

function initSettings() {
    const user = JSON.parse(localStorage.getItem("user"));
    if (!user) return;

    document.getElementById("settingsFullName").value = user.full_name || "";
    document.getElementById("settingsEmail").value = user.email || "";
    document.getElementById("settingsGrade").value = user.grade_class || "";
    document.getElementById("settingsSubject").value = user.favorite_subject || "";
}

async function changePassword() {
    const currentPassword = prompt("Enter your current password:");
    if (!currentPassword) return;

    const newPassword = prompt("Enter a new password (at least 6 characters):");
    if (!newPassword) return;

    if (newPassword.length < 6) {
        showToast("New password must be at least 6 characters", "error");
        return;
    }

    try {
        await API.changePassword(currentPassword, newPassword);
        showToast("Password updated successfully", "success");
    } catch (error) {
        showToast(error.message || "Failed to update password", "error");
    }
}

async function updateProfile() {
    const fullName = document.getElementById("settingsFullName").value.trim();
    const gradeClass = document.getElementById("settingsGrade").value.trim();
    const favoriteSubject = document.getElementById("settingsSubject").value.trim();

    try {
        const response = await API.request("/auth/update", "POST", {
            full_name: fullName,
            grade_class: gradeClass,
            favorite_subject: favoriteSubject
        });

        const user = JSON.parse(localStorage.getItem("user"));
        const updatedUser = response.user || {
            ...user,
            full_name: fullName,
            grade_class: gradeClass,
            favorite_subject: favoriteSubject,
        };
        localStorage.setItem("user", JSON.stringify(updatedUser));
        
        // Update UI
        document.getElementById("userName").textContent = fullName || user.username;
        showToast("Profile updated successfully!", "success");
    } catch (error) {
        showToast(error.message || "Failed to update profile", "error");
    }
}

async function resetSettingsSection(section, label) {
    if (!confirm("Are you sure you want to reset this data?")) return;

    const button = document.querySelector(`[data-reset-section="${section}"]`);
    const originalHtml = button ? button.innerHTML : "";
    if (button) {
        button.disabled = true;
        button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Resetting...';
    }

    try {
        const result = await API.resetSettingsSection(section);
        applyResetFrontendState(section, result);
        showToast(`${label} reset successfully`, "success");
    } catch (error) {
        showToast(error.message || `Failed to reset ${label.toLowerCase()}`, "error");
    } finally {
        if (button) {
            button.disabled = false;
            button.innerHTML = originalHtml;
        }
    }
}

function applyResetFrontendState(section, result = {}) {
    const resetDashboard = section === "dashboard-analytics" ||
        section === "learning-progress" ||
        section === "performance-analytics" ||
        section === "everything";

    if (section === "quiz-history" || section === "everything") {
        if (typeof renderQuizHistory === "function") renderQuizHistory([]);
        if (typeof renderQuizAnalytics === "function") {
            const panel = document.getElementById("quizAnalyticsPanel");
            if (panel) renderQuizAnalytics({ total_quizzes: 0 }, panel);
        }
        if (typeof currentQuiz !== "undefined") currentQuiz = null;
        if (typeof currentAttemptId !== "undefined") currentAttemptId = null;
        const activeQuiz = document.getElementById("activeQuiz");
        const quizResults = document.getElementById("quizResults");
        if (activeQuiz) activeQuiz.style.display = "none";
        if (quizResults) quizResults.style.display = "none";
    }

    if (section === "chatbot-history" || section === "everything") {
        if (typeof currentConversationId !== "undefined") currentConversationId = null;
        if (typeof renderConversationList === "function") renderConversationList([]);
        if (typeof createNewConversation === "function") createNewConversation();
    }

    if (section === "roadmap-history" || section === "everything") {
        if (typeof currentRoadmap !== "undefined") currentRoadmap = null;
        if (typeof allRoadmaps !== "undefined") allRoadmaps = [];
        if (typeof clearRoadmapCache === "function") clearRoadmapCache();
        if (document.getElementById("roadmapContent") && typeof renderRoadmapCreationForm === "function") {
            renderRoadmapCreationForm();
        }
    }

    if (section === "user-preferences" || section === "everything") {
        localStorage.removeItem("theme");
        document.body.classList.remove("light-mode");
        if (typeof updateThemeButton === "function") updateThemeButton("dark");

        if (result.user) {
            localStorage.setItem("user", JSON.stringify(result.user));
            document.getElementById("userName").textContent = result.user.username;
            document.getElementById("userEmail").textContent = result.user.email;
        }
        initSettings();
    }

    if (resetDashboard && document.getElementById("dashboardContent") && typeof loadDashboard === "function") {
        loadDashboard();
    }
}

