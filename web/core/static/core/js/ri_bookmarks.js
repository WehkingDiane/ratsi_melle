let openBookmark = null;

function closeBookmark(restoreFocus = false) {
  if (!openBookmark) return;
  const bookmark = openBookmark;
  openBookmark = null;
  const toggle = bookmark.querySelector('.ri-bookmark-toggle');
  toggle.setAttribute('aria-expanded', 'false');
  bookmark.querySelector('form').hidden = true;
  if (restoreFocus) toggle.focus();
}

document.addEventListener('click', event => {
  if (openBookmark && !openBookmark.contains(event.target)) closeBookmark();
});

document.querySelectorAll('.ri-bookmark').forEach(bookmark => {
  const toggle = bookmark.querySelector('.ri-bookmark-toggle');
  const form = bookmark.querySelector('form');
  const colors = [...form.querySelectorAll('button[aria-pressed]')];
  const label = toggle.querySelector('.ri-bookmark-label');
  const error = form.querySelector('[role=alert]');
  const saveError = 'Das Lesezeichen konnte nicht gespeichert werden. Bitte erneut versuchen.';

  toggle.addEventListener('click', () => {
    if (openBookmark === bookmark) {
      closeBookmark(true);
      return;
    }
    closeBookmark();
    openBookmark = bookmark;
    form.hidden = false;
    toggle.setAttribute('aria-expanded', 'true');
    const selected = colors.find(option => option.value === bookmark.dataset.bookmarkColor);
    (selected || colors[0]).focus();
  });

  bookmark.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || openBookmark !== bookmark) return;
    event.preventDefault();
    closeBookmark(true);
  });

  bookmark.addEventListener('focusout', event => {
    if (openBookmark === bookmark && event.relatedTarget && !bookmark.contains(event.relatedTarget)) {
      closeBookmark();
    }
  });

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (form.hasAttribute('aria-busy') || !event.submitter) return;
    form.setAttribute('aria-busy', 'true');
    error.hidden = true;
    const data = new FormData(form);
    data.set('color', event.submitter.value);
    try {
      const response = await fetch(form.action, {method: 'POST', body: data});
      const result = await response.json();
      if (!response.ok) {
        error.textContent = result.error || saveError;
        error.hidden = false;
        return;
      }

      bookmark.dataset.bookmarkColor = result.color;
      colors.forEach(option => option.setAttribute('aria-pressed', String(option.value === result.color)));
      const selected = colors.find(option => option.value === result.color);
      label.textContent = selected?.querySelector('.ri-bookmark-color-name').textContent || 'keine Markierung';
      if (openBookmark === bookmark) closeBookmark(true);
    } catch {
      error.textContent = saveError;
      error.hidden = false;
    } finally {
      form.removeAttribute('aria-busy');
    }
  });
});
