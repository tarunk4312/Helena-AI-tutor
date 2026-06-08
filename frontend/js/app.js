// ===== MAIN APPLICATION =====

// Initialize on page load
document.addEventListener('DOMContentLoaded', bootstrapApp);

async function bootstrapApp() {
    const token = localStorage.getItem('token');
    const user = localStorage.getItem('user');

    if (token && user) {
        const loader = document.getElementById('loadingScreen');
        if (loader) {
            loader.style.display = 'flex';
            loader.style.opacity = '1';
        }
        try {
            JSON.parse(user);
            const userData = await API.getMe();
            localStorage.setItem('user', JSON.stringify(userData));
            const route = getInitialRoute();
            showMainApp(userData, route);
            
            if (loader) {
                setTimeout(() => {
                    loader.style.opacity = '0';
                    setTimeout(() => {
                        loader.style.display = 'none';
                        loader.style.opacity = '1';
                    }, 500);
                }, 800);
            }
        } catch {
            localStorage.removeItem('token');
            localStorage.removeItem('user');
            showLandingPage();
            if (loader) loader.style.display = 'none';
        }
    } else {
        showLandingPage();
    }
}

function getInitialRoute() {
    const route = window.location.hash ? window.location.hash.substring(1) : 'chat';
    const validSections = ['chat', 'quiz', 'dashboard', 'roadmap', 'settings'];
    return validSections.includes(route) ? route : 'chat';
}

function showAuthScreen() {
    document.getElementById('landingPage').style.display = 'none';
    document.getElementById('authScreen').style.display = 'flex';
    document.getElementById('mainApp').style.display = 'none';
    document.body.classList.remove('landing-active');
}

function initApp(initialSection = 'chat') {
    loadConversations();
    if (typeof loadChatProviders === 'function') loadChatProviders();
    if (typeof initHelenaFeatures === 'function') initHelenaFeatures();
    showSection(initialSection);
}

// Navigation
function showSection(section) {
    const sections = document.querySelectorAll('.section');
    const navItems = document.querySelectorAll('.nav-item');
    
    // Hide all sections with a fade-out effect (optional, here we use display)
    sections.forEach(el => {
        el.style.display = 'none';
        el.classList.remove('fade-in');
    });

    // Remove active class from all nav items
    navItems.forEach(el => {
        el.classList.remove('active');
    });

    // Show the targeted section
    const sectionEl = document.getElementById(section + 'Section');
    if (sectionEl) {
        sectionEl.style.display = 'flex';
        sectionEl.classList.add('fade-in');
        
        // Specific section focus
        if (section === 'chat') {
            document.getElementById('chatInput').focus();
        }
    }

    // Mark the nav item as active
    const navItem = document.querySelector(`[data-section="${section}"]`);
    if (navItem) {
        navItem.classList.add('active');
    }

    // Trigger data loading
    if (section === 'dashboard') {
        loadDashboard();
    } else if (section === 'quiz') {
        loadQuizHistory();
        if (typeof currentQuiz === 'undefined' || !currentQuiz) {
            if (typeof backToQuizGenerator === 'function') backToQuizGenerator();
        }
    } else if (section === 'roadmap') {
        // Initialize enhanced roadmap system
        if (typeof initRoadmap === 'function') {
            initRoadmap();
        }
    } else if (section === 'settings') {
        if (typeof initSettings === 'function') initSettings();
    }

    // Update URL hash without jumping
    if (window.location.hash !== `#${section}`) {
        window.history.replaceState(null, '', `#${section}`);
    }

    // Close sidebar on mobile after navigation
    if (window.innerWidth <= 768) {
        closeSidebar();
    }
}

// Sidebar Toggle
function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebarOverlay');
    if (window.innerWidth <= 768) {
        const isOpen = sidebar.classList.toggle('open');
        if (overlay) {
            if (isOpen) {
                overlay.classList.add('show');
                document.body.style.overflow = 'hidden';
            } else {
                overlay.classList.remove('show');
                document.body.style.overflow = '';
            }
        }
    } else {
        sidebar.classList.toggle('collapsed');
    }
}

function closeSidebar() {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebarOverlay');
    if (sidebar) sidebar.classList.remove('open');
    if (overlay) overlay.classList.remove('show');
    document.body.style.overflow = '';
}

// Toast Notifications
let _toastTimer = null;
function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    if (!toast) return;
    toast.textContent = message;
    toast.className = `toast ${type} show`;
    if (_toastTimer) clearTimeout(_toastTimer);
    _toastTimer = setTimeout(() => {
        toast.className = 'toast';
    }, 3500);
}

// Utility: escape HTML (shared across all modules - defined here as global)
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text || '';
    return div.innerHTML;
}

// ===== CONVERSATION SEARCH =====
let _allConversations = [];

// Override renderConversationList to cache conversations for search
const _origRenderConvList = typeof renderConversationList !== 'undefined' ? renderConversationList : null;

function filterConversations(query) {
    const container = document.getElementById('conversationItems');
    if (!container) return;
    const q = (query || '').toLowerCase().trim();
    const items = container.querySelectorAll('.conversation-item');
    items.forEach(item => {
        const text = item.querySelector('span')?.textContent?.toLowerCase() || '';
        item.style.display = (!q || text.includes(q)) ? '' : 'none';
    });
}

// ===== CHARACTER COUNTER =====
const MAX_CHAT_CHARS = 8000;
function updateCharCounter(textarea) {
    const counter = document.getElementById('charCounter');
    if (!counter) return;
    const len = textarea.value.length;
    if (len === 0) { counter.textContent = ''; counter.className = ''; return; }
    counter.textContent = `${len} / ${MAX_CHAT_CHARS}`;
    if (len > MAX_CHAT_CHARS * 0.9) counter.className = 'danger';
    else if (len > MAX_CHAT_CHARS * 0.75) counter.className = 'warn';
    else counter.className = '';
}
