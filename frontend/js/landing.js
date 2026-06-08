// ===== LANDING PAGE =====

function initLanding() {
    initNavScroll();
    initSmoothScroll();
    initRevealAnimations();
    initCounterAnimation();
    initMobileNav();
}

// Navbar scroll effect
function initNavScroll() {
    const nav = document.querySelector('.landing-nav');
    if (!nav) return;
    window.addEventListener('scroll', () => {
        nav.classList.toggle('scrolled', window.scrollY > 50);
    });
}

// Smooth scroll for anchor links
function initSmoothScroll() {
    document.querySelectorAll('.landing-page a[href^="#"]').forEach(a => {
        a.addEventListener('click', e => {
            const href = a.getAttribute('href');
            if (href === '#') {
                e.preventDefault();
                window.scrollTo({ top: 0, behavior: 'smooth' });
                document.querySelector('.landing-nav')?.classList.remove('mobile-open');
                return;
            }

            e.preventDefault();
            const target = document.querySelector(href);
            if (target) {
                target.scrollIntoView({ behavior: 'smooth', block: 'start' });
                // close mobile nav
                document.querySelector('.landing-nav')?.classList.remove('mobile-open');
            }
        });
    });
}

// Reveal on scroll
function initRevealAnimations() {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('visible');
            }
        });
    }, { threshold: 0.12 });

    document.querySelectorAll('.reveal').forEach(el => observer.observe(el));
}

// Counter animation for hero stats
function initCounterAnimation() {
    const counters = document.querySelectorAll('.hero-stat-value[data-count]');
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                animateCounter(entry.target);
                observer.unobserve(entry.target);
            }
        });
    }, { threshold: 0.5 });

    counters.forEach(c => observer.observe(c));
}

function animateCounter(el) {
    const target = parseInt(el.dataset.count);
    const suffix = el.dataset.suffix || '';
    const duration = 2000;
    const start = performance.now();

    function update(now) {
        const progress = Math.min((now - start) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = Math.floor(eased * target).toLocaleString() + suffix;
        if (progress < 1) requestAnimationFrame(update);
    }
    requestAnimationFrame(update);
}

// Mobile nav toggle
function initMobileNav() {
    const toggle = document.querySelector('.mobile-toggle');
    if (!toggle) return;
    toggle.addEventListener('click', () => {
        document.querySelector('.landing-nav').classList.toggle('mobile-open');
    });
}

// Navigate from landing to auth
function goToSignIn() {
    document.getElementById('landingPage').style.display = 'none';
    document.getElementById('authScreen').style.display = 'flex';
    document.body.classList.remove('landing-active');
    showLogin();
}

function goToSignUp() {
    document.getElementById('landingPage').style.display = 'none';
    document.getElementById('authScreen').style.display = 'flex';
    document.body.classList.remove('landing-active');
    showRegister();
}

// Show landing page
function showLandingPage() {
    document.getElementById('landingPage').style.display = 'block';
    document.getElementById('authScreen').style.display = 'none';
    document.getElementById('mainApp').style.display = 'none';
    document.body.classList.add('landing-active');
    initLanding();
}

// Contact form handler
function handleContactForm(e) {
    e.preventDefault();
    showToast('Message sent successfully! We\'ll get back to you soon.', 'success');
    e.target.reset();
}

// Init on load
document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('landingPage')) {
        initLanding();
    }
});
