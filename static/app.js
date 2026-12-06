// Interface only. Validation, data processing and randomization run on the Python server.
document.querySelector('[data-menu-toggle]')?.addEventListener('click', () => document.body.classList.toggle('nav-open'));
document.querySelector('[data-menu-close]')?.addEventListener('click', () => document.body.classList.remove('nav-open'));
document.addEventListener('keydown', event => { if (event.key === 'Escape') document.body.classList.remove('nav-open'); });
document.querySelectorAll('form[method="post"]').forEach(form => {
  form.addEventListener('submit', () => {
    // Do not disable named submit buttons: their action value is part of the form data.
    form.setAttribute('aria-busy', 'true');
  });
});
