// Keep the guide readable without JavaScript and add a copy action when available.
const guide = document.querySelector('.guide-body');
const labels = guide.dataset;
const languages = { 'language-shell': 'Shell', 'language-sql': 'SQL', 'language-python': 'Python' };

for (const pre of guide.querySelectorAll('pre')) {
  const code = pre.querySelector('code');
  const box = document.createElement('figure');
  box.className = 'guide-snippet';
  const caption = document.createElement('figcaption');
  caption.textContent = languages[code.className];
  const copy = document.createElement('button');
  copy.type = 'button';
  copy.textContent = labels.copy;
  copy.setAttribute('aria-live', 'polite');
  let reset;
  copy.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(code.textContent);
      copy.textContent = labels.copied;
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      copy.textContent = labels.selected;
    }
    clearTimeout(reset);
    reset = setTimeout(() => { copy.textContent = labels.copy; }, 2500);
  });
  caption.append(copy);
  pre.replaceWith(box);
  box.append(caption, pre);
}

const languageLink = document.querySelector('.language-switch');
function syncSection() {
  languageLink.hash = location.hash;
}
syncSection();
window.addEventListener('hashchange', syncSection);
