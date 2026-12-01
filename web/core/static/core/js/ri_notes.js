document.querySelectorAll('.ri-note-toggle').forEach(button => {
  const form = document.getElementById(button.getAttribute('aria-controls'));
  const field = form.elements.body;
  const cancel = form.querySelector('.note-cancel');
  const submit = form.querySelector('[type=submit]');
  const error = form.querySelector('[role=alert]');
  let original = field.value;

  function closeEditor() {
    field.value = original;
    form.hidden = true;
    error.hidden = true;
    button.setAttribute('aria-expanded', 'false');
    button.focus();
  }

  function cancelEdit() {
    if (field.value === original || window.confirm('Ungespeicherte Änderungen verwerfen?')) closeEditor();
  }

  button.addEventListener('click', () => {
    if (!form.hidden) return cancelEdit();
    form.hidden = false;
    button.setAttribute('aria-expanded', 'true');
    field.focus();
  });
  cancel.addEventListener('click', cancelEdit);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (submit.disabled) return;
    const data = new FormData(form);
    data.set('original', original);
    field.readOnly = submit.disabled = cancel.disabled = button.disabled = true;
    try {
      const response = await fetch(form.action, {method: 'POST', body: data});
      const result = await response.json();
      if (!response.ok || !result.saved) {
        error.textContent = result.error || 'Speichern fehlgeschlagen. Bitte erneut versuchen.';
        error.hidden = false;
        return;
      }
      original = field.value.trim() ? field.value : '';
      button.querySelector('.note-lines').style.display = original ? '' : 'none';
      const subject = button.dataset.subject === 'Sitzung' ? 'zur Sitzung' : 'zu ' + button.dataset.subject;
      button.querySelector('.note-tip').textContent = 'Notiz ' + subject + (original ? ' bearbeiten' : ' anlegen');
      button.disabled = false;
      closeEditor();
    } catch {
      error.textContent = 'Speichern fehlgeschlagen. Bitte erneut versuchen.';
      error.hidden = false;
    } finally {
      field.readOnly = submit.disabled = cancel.disabled = button.disabled = false;
    }
  });
});
