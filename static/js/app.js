(function () {
  function applyThemeUI(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('kc-theme', theme);
    const iconEl = document.getElementById('kc-theme-icon');
    const textEl = document.getElementById('kc-theme-text');
    if (iconEl && textEl) {
      if (theme === 'dark') {
        iconEl.textContent = '☀️';
        textEl.textContent = 'Light';
      } else {
        iconEl.textContent = '🌙';
        textEl.textContent = 'Dark';
      }
    }
    window.dispatchEvent(new CustomEvent('kc:theme-changed', { detail: { theme } }));
  }

  document.addEventListener('DOMContentLoaded', function () {
    const current = document.documentElement.getAttribute('data-theme') || 'light';
    applyThemeUI(current);

    const toggleBtn = document.getElementById('kc-theme-toggle');
    if (toggleBtn) {
      toggleBtn.addEventListener('click', function () {
        const now = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
        applyThemeUI(now);
      });
    }

    const mobileBtn = document.getElementById('kc-mobile-toggle');
    const navLinks = document.getElementById('kc-nav-links');
    if (mobileBtn && navLinks) {
      mobileBtn.addEventListener('click', function () {
        navLinks.classList.toggle('open');
      });
    }

    // Auto-dismiss info/success alerts after 6 seconds
    document.querySelectorAll('.kc-alert[data-auto-dismiss]').forEach(function (el) {
      setTimeout(function () {
        el.style.opacity = '0';
        el.style.transition = 'opacity 0.3s ease';
        setTimeout(function () { el.remove(); }, 300);
      }, 6000);
    });

    // Quick-fill demo credentials on Login page
    document.querySelectorAll('[data-demo-user]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const userInput = document.getElementById('id_username');
        const passInput = document.getElementById('id_password');
        if (userInput && passInput) {
          userInput.value = btn.getAttribute('data-demo-user');
          passInput.value = btn.getAttribute('data-demo-pass');
          userInput.focus();
        }
      });
    });
  });
})();
