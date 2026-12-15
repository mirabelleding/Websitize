const root = document.documentElement;
const systemTheme = matchMedia('(prefers-color-scheme: dark)');
const themeButton = document.querySelector('#theme');
const menu = document.querySelector('#menu');
const sidebar = document.querySelector('#sidebar');
let mermaid;

const sunIcon = `
  <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
    <path d="M12 3.25v2.1M12 18.65v2.1M5.81 5.81l1.49 1.49M16.7 16.7l1.49 1.49M3.25 12h2.1M18.65 12h2.1M5.81 18.19l1.49-1.49M16.7 7.3l1.49-1.49M12 8.1a3.9 3.9 0 1 0 0 7.8a3.9 3.9 0 0 0 0-7.8Z"
      fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"/>
  </svg>`;

const moonIcon = `
  <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">
    <path d="M15.25 3.8a8.75 8.75 0 1 0 4.95 15.9a8.95 8.95 0 0 1-11.43-11.4a8.72 8.72 0 0 1 6.48-4.5Z"
      fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"/>
  </svg>`;

function effectiveTheme() {
  return root.dataset.theme || (systemTheme.matches ? 'dark' : 'light');
}

function updateTheme() {
  const dark = effectiveTheme() === 'dark';
  document.querySelector('#highlight-dark').media = dark ? 'all' : 'not all';
  document.querySelector('#highlight-light').media = dark ? 'not all' : 'all';
  themeButton.innerHTML = dark ? sunIcon : moonIcon;
  themeButton.setAttribute(
    'aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme'
  );
  themeButton.title = dark ? 'Light theme' : 'Dark theme';
}

try {
  const saved = localStorage.getItem('websitize-theme');
  if (['light', 'dark'].includes(saved)) root.dataset.theme = saved;
} catch { /* Storage may be unavailable. */ }

updateTheme();
themeButton.addEventListener('click', () => {
  root.dataset.theme = effectiveTheme() === 'dark' ? 'light' : 'dark';
  try { localStorage.setItem('websitize-theme', root.dataset.theme); }
  catch { /* The theme still applies to this page. */ }
  updateTheme();
  renderDiagrams();
});
systemTheme.addEventListener('change', () => {
  updateTheme();
  renderDiagrams();
});

const compactLayout = matchMedia('(max-width: 1024px)');
const sidebarKey = `websitize-sidebar:${new URL(
  sidebar.querySelector('#search').dataset.index, location.href
).pathname}`;
let desktopOpen = true;
try { desktopOpen = localStorage.getItem(sidebarKey) !== 'closed'; }
catch { /* Storage may be unavailable. */ }

function toggleMenu(open, persist = false) {
  root.dataset.sidebar = open ? 'open' : 'closed';
  menu.setAttribute('aria-expanded', String(open));
  menu.setAttribute('aria-label', open ? 'Hide navigation' : 'Show navigation');
  menu.title = open ? 'Hide navigation' : 'Show navigation';
  if (persist && !compactLayout.matches) {
    desktopOpen = open;
    try { localStorage.setItem(sidebarKey, root.dataset.sidebar); }
    catch { /* The preference still applies to this page. */ }
  }
  requestAnimationFrame(updateOutline);
}
function syncLayout() {
  toggleMenu(!compactLayout.matches && desktopOpen);
}
syncLayout();
compactLayout.addEventListener('change', syncLayout);
menu.addEventListener('click', () => {
  toggleMenu(root.dataset.sidebar !== 'open', true);
});
sidebar.addEventListener('click', event => {
  if (compactLayout.matches && event.target.closest('a')) toggleMenu(false);
});
document.querySelector('#main').addEventListener('click', () => {
  if (compactLayout.matches && root.dataset.sidebar === 'open') toggleMenu(false);
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && root.dataset.sidebar === 'open') {
    toggleMenu(false, true);
    menu.focus();
  }
});

const outlineToggle = sidebar.querySelector('.outline-toggle');
const activeOutline = document.querySelector('#active-outline');
if (outlineToggle && activeOutline) {
  const icon = outlineToggle.querySelector('.document-icon');
  outlineToggle.addEventListener('click', () => {
    const expanded = outlineToggle.getAttribute('aria-expanded') === 'true';
    outlineToggle.setAttribute('aria-expanded', String(!expanded));
    icon.textContent = expanded ? '▸' : '▾';
    activeOutline.hidden = expanded;
  });
}

const links = [...document.querySelectorAll('nav .outline a')];
const sections = links.map(link => document.getElementById(decodeURIComponent(link.hash.slice(1))));
let scheduled = false;

function updateOutline() {
  let active = -1;
  const offset = document.querySelector('.topbar').offsetHeight + 32;
  sections.forEach((heading, index) => {
    if (heading && heading.getBoundingClientRect().top <= offset) active = index;
  });
  links.forEach((link, index) => {
    link.classList.toggle('current', index === active);
    if (index === active) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  });
  scheduled = false;
}
window.addEventListener('scroll', () => {
  if (!scheduled) {
    scheduled = true;
    requestAnimationFrame(updateOutline);
  }
}, { passive: true });
window.addEventListener('resize', updateOutline);
window.addEventListener('load', updateOutline);
updateOutline();

const diagrams = [...document.querySelectorAll('pre > code.language-mermaid')]
  .map(code => ({ pre: code.parentElement, source: code.textContent }));
let renderQueue = Promise.resolve();
let renderVersion = 0;

function renderDiagrams() {
  if (!mermaid) return;
  renderQueue = renderQueue.then(async () => {
    mermaid.initialize({ startOnLoad: false, securityLevel: 'strict',
      theme: effectiveTheme() === 'dark' ? 'dark' : 'default' });
    const version = ++renderVersion;
    for (const [index, diagram] of diagrams.entries()) {
      try {
        const { svg } = await mermaid.render(`diagram-${version}-${index}`, diagram.source);
        let figure = diagram.pre.nextElementSibling;
        if (!figure?.classList.contains('mermaid')) {
          figure = document.createElement('div');
          figure.className = 'mermaid';
          diagram.pre.after(figure);
        }
        figure.innerHTML = svg;
        diagram.pre.hidden = true;
      } catch (error) {
        console.warn('Mermaid rendering failed', error);
      }
    }
    updateOutline();
  });
}

const copyIcon = `<svg viewBox="0 0 24 24" fill="none"
  stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
  stroke-linejoin="round" aria-hidden="true">
  <rect x="8" y="3" width="13" height="13" rx="2"/>
  <path d="M16 16v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2h3"/>
</svg>`;
const checkIcon = `<svg viewBox="0 0 24 24" fill="none"
  stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
  stroke-linejoin="round" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg>`;

function addCopyButtons() {
  for (const code of document.querySelectorAll('article pre > code:not(.language-mermaid)')) {
    const pre = code.parentElement;
    const wrapper = document.createElement('div');
    const button = document.createElement('button');
    let timer;
    wrapper.className = 'code-block';
    button.className = 'copy-button';
    button.type = 'button';
    function updateButton(icon, label) {
      button.innerHTML = icon;
      button.title = label;
      button.setAttribute('aria-label', label);
    }
    updateButton(copyIcon, 'Copy code');
    button.addEventListener('click', async () => {
      clearTimeout(timer);
      try {
        await navigator.clipboard.writeText(code.textContent);
        updateButton(checkIcon, 'Copied!');
        button.classList.add('copied');
      } catch {
        updateButton(copyIcon, 'Copy failed — select code manually');
        button.classList.remove('copied');
      }
      timer = setTimeout(() => {
        updateButton(copyIcon, 'Copy code');
        button.classList.remove('copied');
      }, 2000);
    });
    pre.before(wrapper);
    wrapper.append(pre, button);
  }
}
addCopyButtons();

function enhance() {
  if (window.katex) {
    for (const element of document.querySelectorAll('article .math')) {
      const block = element.tagName === 'DIV';
      const source = element.textContent.trim().slice(2, -2);
      window.katex.render(source, element, { displayMode: block, throwOnError: false });
    }
  }
  if (window.hljs) {
    document.querySelectorAll('pre > code:not(.language-mermaid)').forEach(
      element => window.hljs.highlightElement(element)
    );
  }
  if (diagrams.length) {
    import('https://cdn.jsdelivr.net/npm/mermaid@11.12.0/dist/mermaid.esm.min.mjs')
      .then(module => { mermaid = module.default; renderDiagrams(); })
      .catch(error => console.warn('Mermaid unavailable', error));
  }
  updateOutline();
}
if (document.readyState === 'complete') enhance();
else window.addEventListener('load', enhance, { once: true });

const search = document.querySelector('#search');
const results = document.querySelector('#search-results');
const navigation = sidebar.querySelector('nav');
let searchIndex;
let searchVersion = 0;

const resultLimit = 50;

function findMatches(documents, query) {
  const terms = query.toLowerCase().split(/\s+/);
  const containsAll = text => terms.every(term => text.includes(term));
  const matches = [];
  for (const doc of documents) {
    const identity = `${doc.title} ${doc.source}`.toLowerCase();
    const titleMatch = containsAll(identity);
    if (titleMatch) {
      matches.push({ doc, heading: doc.title, url: doc.url,
        text: '', score: 4 });
    }
    for (const section of doc.sections) {
      const heading = section.heading.toLowerCase();
      const body = section.text.toLowerCase();
      const sectionText = `${heading} ${body}`;
      if (!containsAll(`${identity} ${sectionText}`)) continue;
      if (titleMatch && !containsAll(sectionText)) continue;
      if (titleMatch && heading === doc.title.toLowerCase() && !containsAll(body)) continue;
      const score = containsAll(heading) ? 3 : containsAll(sectionText) ? 2 : 1;
      matches.push({ doc, ...section, score });
    }
  }
  return matches.sort((a, b) => b.score - a.score);
}

function queryPattern(query) {
  const terms = [...new Set(query.split(/\s+/))];
  const escaped = terms.sort((a, b) => b.length - a.length)
    .map(term => term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  return new RegExp(escaped.join('|'), 'giu');
}

function appendHighlighted(element, text, pattern) {
  let cursor = 0;
  for (const match of text.matchAll(pattern)) {
    element.append(text.slice(cursor, match.index));
    const mark = document.createElement('mark');
    mark.textContent = match[0];
    element.append(mark);
    cursor = match.index + match[0].length;
  }
  element.append(text.slice(cursor));
}

function excerpt(text, pattern) {
  const match = text.matchAll(pattern).next().value;
  const start = Math.max(0, (match?.index ?? 0) - 45);
  const end = Math.min(text.length, start + 170);
  return `${start ? '…' : ''}${text.slice(start, end)}${end < text.length ? '…' : ''}`;
}

function renderSearch(matches, query, indexUrl) {
  if (!matches.length) {
    results.textContent = 'No matching results.';
    return;
  }
  const count = document.createElement('p');
  count.className = 'search-count';
  count.textContent = matches.length > resultLimit
    ? `Showing ${resultLimit} of ${matches.length} results`
    : `${matches.length} ${matches.length === 1 ? 'result' : 'results'}`;
  results.append(count);
  const pattern = queryPattern(query);
  for (const match of matches.slice(0, resultLimit)) {
    const link = document.createElement('a');
    link.href = new URL(match.url, indexUrl);
    const title = document.createElement('span');
    title.className = 'search-title';
    appendHighlighted(title, match.heading, pattern);
    const source = document.createElement('span');
    source.className = 'search-source';
    source.textContent = `${match.doc.title} · ${match.doc.source}`;
    link.append(title, source);
    if (match.text) {
      const snippet = document.createElement('span');
      snippet.className = 'search-snippet';
      appendHighlighted(snippet, excerpt(match.text, pattern), pattern);
      link.append(snippet);
    }
    results.append(link);
  }
}

search.addEventListener('input', async () => {
  const version = ++searchVersion;
  const query = search.value.trim();
  results.replaceChildren();
  results.hidden = !query;
  navigation.hidden = Boolean(query);
  if (!query) return;

  try {
    const indexUrl = new URL(search.dataset.index, location.href);
    if (!searchIndex) {
      searchIndex = fetch(indexUrl).then(response => {
        if (!response.ok) throw new Error('Search index unavailable');
        return response.json();
      }).catch(error => { searchIndex = undefined; throw error; });
    }
    const documents = await searchIndex;
    if (version !== searchVersion) return;
    renderSearch(findMatches(documents, query), query, indexUrl);
  } catch {
    if (version === searchVersion) results.textContent = 'Search unavailable.';
  }
});
