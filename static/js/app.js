document.addEventListener('DOMContentLoaded', () => {
  const saved = localStorage.getItem('pulseform-theme');
  if (saved === 'light') document.body.classList.add('light-theme');
  const toggle = document.getElementById('themeToggle');
  if (toggle) toggle.addEventListener('click', () => {
    document.body.classList.toggle('light-theme');
    localStorage.setItem('pulseform-theme', document.body.classList.contains('light-theme') ? 'light' : 'dark');
  });
  const observer = new IntersectionObserver(entries => entries.forEach(entry => {
    if (entry.isIntersecting) { entry.target.classList.add('visible'); observer.unobserve(entry.target); }
  }), {threshold: .12});
  document.querySelectorAll('.reveal').forEach(el => observer.observe(el));
  const form = document.getElementById('responseForm');
  if (form) {
    const fields = [...form.querySelectorAll('textarea[required]')];
    const bar = document.getElementById('progressBar'), text = document.getElementById('progressText');
    const update = () => {
      const done = fields.filter(f => f.value.trim()).length;
      const pct = fields.length ? done / fields.length * 100 : 0;
      bar.style.width = pct + '%';
      text.textContent = `${done} of ${fields.length} questions answered`;
    };
    fields.forEach(f => f.addEventListener('input', update)); update();
  }
});
