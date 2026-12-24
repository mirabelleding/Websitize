const root = document.documentElement;
const systemTheme = matchMedia('(prefers-color-scheme: dark)');
const themeButton = document.querySelector('#theme');
const menu = document.querySelector('#menu');
const sidebar = document.querySelector('#sidebar');
const restrictNavigation = root.dataset.embeddingNavigation === 'true';
const enableZoom = root.dataset.embeddingZoom === 'true';
let mermaid;

if (window.self !== window.top) {
    const siteRoot = new URL(
        './',
        new URL(
            sidebar.querySelector('#search').dataset.index,
            location.href,
        ),
    );

    if (enableZoom) {
        let previewZoom = 1;

        window.addEventListener('wheel', event => {
            if (!event.ctrlKey || !event.cancelable) return;

            event.preventDefault();

            previewZoom = Math.min(
                2,
                Math.max(
                    1,
                    previewZoom * Math.exp(-event.deltaY * .01),
                ),
            );

            root.style.zoom = String(previewZoom);
        }, { passive: false });
    }

    document.addEventListener('click', event => {
        const link = event.target.closest('a[href]');
        if (!link) return;

        const target = new URL(link.href);

        if (
            restrictNavigation
            && (
                target.origin !== siteRoot.origin
                || !target.pathname.startsWith(siteRoot.pathname)
            )
        ) {
            event.preventDefault();
            return;
        }

        if (
            target.pathname === location.pathname
            && target.search === location.search
            && target.hash
        ) {
            const heading = document.getElementById(
                decodeURIComponent(target.hash.slice(1)),
            );

            if (!heading) return;

            event.preventDefault();

            const offset = parseFloat(
                getComputedStyle(root).scrollPaddingTop,
            ) || 0;

            history.replaceState(history.state, '', target.href);

            window.scrollTo({
                top: window.scrollY
                    + heading.getBoundingClientRect().top
                    - offset,
            });
        }
    }, true);
}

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
    document.querySelector('#highlight-dark').media =
        dark ? 'all' : 'not all';
    document.querySelector('#highlight-light').media =
        dark ? 'not all' : 'all';
    themeButton.innerHTML = dark ? sunIcon : moonIcon;
    themeButton.setAttribute(
        'aria-label',
        dark ? 'Switch to light theme' : 'Switch to dark theme'
    );
    themeButton.title = dark ? 'Light theme' : 'Dark theme';
}

try {
    const saved = localStorage.getItem('websitize-theme');

    if (['light', 'dark'].includes(saved)) root.dataset.theme = saved;
} catch {
    /* Storage may be unavailable. */
}

updateTheme();
themeButton.addEventListener('click', () => {
    root.dataset.theme = effectiveTheme() === 'dark' ? 'light' : 'dark';

    try {
        localStorage.setItem('websitize-theme', root.dataset.theme);
    } catch {
        /* The theme still applies to this page. */
    }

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

try {
    desktopOpen = localStorage.getItem(sidebarKey) !== 'closed';
} catch {
    /* Storage may be unavailable. */
}

function toggleMenu(open, persist = false) {
    root.dataset.sidebar = open ? 'open' : 'closed';
    menu.setAttribute('aria-expanded', String(open));
    menu.setAttribute(
        'aria-label', open ? 'Hide navigation' : 'Show navigation'
    );
    menu.title = open ? 'Hide navigation' : 'Show navigation';

    if (persist && !compactLayout.matches) {
        desktopOpen = open;

        try {
            localStorage.setItem(sidebarKey, root.dataset.sidebar);
        } catch {
            /* The preference still applies to this page. */
        }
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
    if (
        compactLayout.matches && root.dataset.sidebar === 'open'
    ) toggleMenu(false);
});
document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && root.dataset.sidebar === 'open') {
        toggleMenu(false, true);
        menu.focus();
    }
});

for (const toggle of sidebar.querySelectorAll(
    '.outline-toggle, .group-toggle'
)) {
    const panel = document.getElementById(
        toggle.getAttribute('aria-controls')
    );
    const icon = toggle.querySelector('.document-icon');

    toggle.addEventListener('click', () => {
        const expanded = toggle.getAttribute('aria-expanded') === 'true';
        toggle.setAttribute('aria-expanded', String(!expanded));
        icon.textContent = expanded ? '▸' : '▾';
        panel.hidden = expanded;
    });
}

const links = [...document.querySelectorAll('nav .outline a')];
const sections = links.map(link =>
    document.getElementById(decodeURIComponent(link.hash.slice(1)))
);
let scheduled = false;

function updateOutline() {
    let active = -1;
    const offset = document.querySelector('.topbar').offsetHeight + 32;

    sections.forEach((heading, index) => {
        if (
            heading && heading.getBoundingClientRect().top <= offset
        ) active = index;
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
    .map(code => ({
        pre: code.parentElement,
        source: code.textContent
    }));
let renderQueue = Promise.resolve();
let renderVersion = 0;

function enableDiagramViewer(figure, diagram) {
    const svg = figure.querySelector('svg');
    const copyBar = document.createElement('div');
    const copy = document.createElement('button');

    copyBar.className = 'mermaid-copy-bar';
    copy.className = 'mermaid-copy icon-button';

    const disposeCopy = bindCopyButton(
        copy, () => diagram.source,
        'Copy Mermaid source', 'Copy failed',
    );
    copyBar.append(copy);
    figure.prepend(copyBar);
    diagram.dispose = disposeCopy;

    if (!svg?.hasAttribute('viewBox')) return;

    const { x, y, width, height } = svg.viewBox.baseVal;

    if (width <= 0 || height <= 0) return;

    const bounds = { x, y, width, height };
    const view = diagram.view ??= { zoom: 1, x: 0, y: 0 };
    const maxZoom = 8;
    let fit = bounds;
    const toolbar = document.createElement('div');
    const viewport = document.createElement('div');

    toolbar.className = 'mermaid-toolbar';
    toolbar.setAttribute('role', 'group');
    toolbar.setAttribute('aria-label', 'Diagram zoom controls');

    viewport.className = 'mermaid-viewport';
    viewport.tabIndex = 0;
    viewport.setAttribute('role', 'group');
    viewport.setAttribute('aria-label', 'Mermaid diagram');
    svg.style.aspectRatio = `${width} / ${height}`;
    viewport.append(svg);
    figure.replaceChildren(copyBar, viewport, toolbar);

    function button(label, title, action) {
        const element = document.createElement('button');
        element.type = 'button';
        element.textContent = label;
        element.title = title;
        element.setAttribute('aria-label', title);
        element.addEventListener('click', action);
        toolbar.append(element);

        return element;
    }

    const plus = button('+', 'Zoom in', () => zoomBy(1.25));
    const minus = button('−', 'Zoom out', () => zoomBy(1 / 1.25));

    function updateView() {
        const limit = 1 - 1 / view.zoom;
        view.x = Math.max(0, Math.min(limit, view.x));
        view.y = Math.max(0, Math.min(limit, view.y));
        svg.setAttribute('viewBox', [
            fit.x + view.x * fit.width,
            fit.y + view.y * fit.height,
            fit.width / view.zoom,
            fit.height / view.zoom,
        ].join(' '));
        viewport.dataset.zoomed = String(view.zoom > 1);
        minus.disabled = view.zoom <= 1;
        plus.disabled = view.zoom >= maxZoom;
    }

    function fitViewport() {
        const rect = svg.getBoundingClientRect();

        if (!rect.width || !rect.height) return;

        const ratio = rect.width / rect.height;
        const w = Math.max(bounds.width, bounds.height * ratio);
        const h = w / ratio;
        fit = {
            x: bounds.x + (bounds.width - w) / 2,
            y: bounds.y + (bounds.height - h) / 2,
            width: w,
            height: h,
        };
        updateView();
    }

    function resetView() {
        Object.assign(view, { zoom: 1, x: 0, y: 0 });
        updateView();
    }

    function center() {
        const rect = svg.getBoundingClientRect();

        return {
            x: rect.left + rect.width / 2,
            y: rect.top + rect.height / 2
        };
    }

    function transform(zoom, from, to = from) {
        const matrix = svg.getScreenCTM();

        if (!matrix) return;

        const inverse = matrix.inverse();
        const a = new DOMPoint(from.x, from.y)
            .matrixTransform(inverse);
        const b = new DOMPoint(to.x, to.y)
            .matrixTransform(inverse);
        const next = Math.max(1, Math.min(maxZoom, zoom));
        const ratio = view.zoom / next;
        const left = fit.x + view.x * fit.width;
        const top = fit.y + view.y * fit.height;

        view.x = (a.x - fit.x - (b.x - left) * ratio) / fit.width;
        view.y = (a.y - fit.y - (b.y - top) * ratio) / fit.height;
        view.zoom = next;
        updateView();
    }

    function zoomBy(factor, point = center()) {
        transform(view.zoom * factor, point);
    }

    function point(event) {
        return { x: event.clientX, y: event.clientY };
    }

    viewport.addEventListener('wheel', event => {
        // Ordinary wheel scrolling remains available for reading the page.
        if (!event.ctrlKey && !event.metaKey) return;

        event.preventDefault();

        const unit = event.deltaMode === 1
            ? 16
            : event.deltaMode === 2
                ? viewport.clientHeight
                : 1;

        zoomBy(Math.exp(-event.deltaY * unit * .002), point(event));
    }, { passive: false });

    const pointers = new Map();

    function midpoint(a, b) {
        return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
    }

    function distance(a, b) {
        return Math.hypot(a.x - b.x, a.y - b.y);
    }

    viewport.addEventListener('pointerdown', event => {
        if (event.pointerType === 'mouse' && event.button !== 0) return;
        if (event.pointerType === 'mouse' && view.zoom === 1) return;
        if (pointers.size >= 2) return;

        pointers.set(event.pointerId, point(event));
        viewport.setPointerCapture(event.pointerId);

        if (event.pointerType === 'mouse') {
            viewport.focus({ preventScroll: true });
            event.preventDefault();
        }

        if (view.zoom > 1 || pointers.size === 2) {
            viewport.classList.add('is-dragging');
        }
    });

    viewport.addEventListener('dragstart', event => {
        if (view.zoom > 1) event.preventDefault();
    });

    viewport.addEventListener('pointermove', event => {
        if (!pointers.has(event.pointerId)) return;

        const before = [...pointers.values()];
        pointers.set(event.pointerId, point(event));
        const after = [...pointers.values()];

        if (after.length === 2) {
            const previousDistance = distance(...before);

            if (previousDistance > 0) {
                const zoom = view.zoom * distance(...after)
                    / previousDistance;
                transform(zoom, midpoint(...before), midpoint(...after));
            }
        } else if (view.zoom > 1) {
            transform(view.zoom, before[0], after[0]);
        }
    });

    function endPointer(event) {
        pointers.delete(event.pointerId);

        if (!pointers.size) viewport.classList.remove('is-dragging');
    }

    for (const name of ['pointerup', 'pointercancel', 'lostpointercapture']) {
        viewport.addEventListener(name, endPointer);
    }

    viewport.addEventListener('keydown', event => {
        if (event.ctrlKey || event.metaKey || event.altKey) return;
        if (view.zoom === 1 && event.key.startsWith('Arrow')) return;

        const step = .1 / view.zoom;

        switch (event.key) {
            case '+':
            case '=':
                zoomBy(1.25);
                break;

            case '-':
                zoomBy(1 / 1.25);
                break;

            case '0':
            case 'Home':
                resetView();
                break;

            case 'ArrowLeft':
                view.x -= step;
                updateView();
                break;

            case 'ArrowRight':
                view.x += step;
                updateView();
                break;

            case 'ArrowUp':
                view.y -= step;
                updateView();
                break;

            case 'ArrowDown':
                view.y += step;
                updateView();
                break;

            default:
                return;
        }

        event.preventDefault();
    });

    fitViewport();
    const observer = new ResizeObserver(fitViewport);
    observer.observe(svg);
    const disposeExpandedView = enableExpandedView(
        figure, copyBar, viewport, toolbar,
    );
    diagram.dispose = () => {
        observer.disconnect();
        disposeExpandedView();
        disposeCopy();
    };
}

function enableExpandedView(figure, copyBar, viewport, toolbar) {
    const dialog = document.createElement('dialog');
    const content = document.createElement('div');
    const expand = document.createElement('button');
    const expandIcon = `<svg viewBox="0 0 24 24" fill="none"
    stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
    stroke-linejoin="round" aria-hidden="true">
    <path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5"/>
  </svg>`;
    const closeIcon = `<svg viewBox="0 0 24 24" fill="none"
    stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
    aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg>`;
    let expanded = false;
    let previousMinHeight;

    dialog.className = 'mermaid-dialog';
    dialog.setAttribute('aria-label', 'Expanded Mermaid diagram');
    content.className = 'mermaid-dialog-content';

    expand.className = 'mermaid-copy mermaid-expand icon-button';
    expand.type = 'button';
    expand.setAttribute('aria-haspopup', 'dialog');
    dialog.append(content);
    figure.append(dialog);
    copyBar.append(expand);

    function updateButton(open) {
        const label = open ? 'Close expanded diagram' : 'Expand diagram';
        expand.innerHTML = open ? closeIcon : expandIcon;
        expand.title = label;
        expand.setAttribute('aria-label', label);
    }

    function restore(focus = true) {
        if (!expanded) return;

        expanded = false;
        dialog.before(copyBar, viewport, toolbar);
        figure.style.minHeight = previousMinHeight;
        updateButton(false);

        if (focus) expand.focus({ preventScroll: true });
    }

    function close() {
        if (dialog.open) dialog.close();

        restore();
    }

    function open() {
        if (expanded) return;

        previousMinHeight = figure.style.minHeight;
        const height = figure.getBoundingClientRect().height;
        dialog.showModal();
        figure.style.minHeight = `${height}px`;
        expanded = true;
        content.append(copyBar, viewport, toolbar);
        updateButton(true);
        expand.focus({ preventScroll: true });
    }

    updateButton(false);
    expand.addEventListener('click', () => expanded ? close() : open());
    viewport.addEventListener('dblclick', event => {
        event.preventDefault();

        if (!expanded) open();
    });
    dialog.addEventListener('close', () => restore());
    dialog.addEventListener('keydown', event => {
        if (event.key === 'Escape') event.stopPropagation();
    });
    dialog.addEventListener('click', event => {
        if (event.target !== dialog) return;

        const rect = dialog.getBoundingClientRect();

        if (
            event.clientX < rect.left
            || event.clientX > rect.right
            || event.clientY < rect.top
            || event.clientY > rect.bottom
        ) {
            close();
        }
    });

    return () => {
        if (dialog.open) dialog.close();
        restore(false);
        dialog.remove();
    };
}

function diagramTheme() {
    const style = getComputedStyle(root);
    const token = name => style.getPropertyValue(name).trim();
    const dark = effectiveTheme() === 'dark';
    const config = {
        startOnLoad: false,
        securityLevel: 'strict',
        theme: token('--mermaid-theme') || (dark ? 'dark' : 'default'),
    };

    if (config.theme === 'base') {
        config.themeVariables = {
            darkMode: dark,
            background: token('--bg'),
            primaryColor: token('--mermaid-node-fill') || token('--selected'),
            primaryTextColor: token('--mermaid-node-text') || token('--text'),
            primaryBorderColor:
                token('--mermaid-node-stroke') || token('--accent'),
            secondaryColor: token('--panel'),
            tertiaryColor: token('--code'),
            lineColor: token('--muted'),
            textColor: token('--text'),
            titleColor: token('--text'),
            clusterBkg: token('--panel'),
            clusterBorder: token('--outline-line'),
            edgeLabelBackground: token('--bg'),
            fontFamily: 'system-ui, sans-serif',
            fontSize: '14px',
        };
        config.flowchart = {
            nodeSpacing: 24,
            rankSpacing: 28
        };
    }

    const classes = new Map(
        token('--mermaid-classes')
            .split(/\s+/)
            .filter(Boolean)
            .map(name => [
                name,
                token(`--mermaid-class-${name}`).replace(/\s+/g, ''),
            ])
            .filter(([, definition]) => definition),
    );

    return { config, classes };
}

function diagramDefinition(source, classes) {
    if (
        !classes.size
        || !mermaid.detectType(source).startsWith('flowchart')
    ) {
        return source;
    }

    // Preserve explicit class definitions in the authored diagram.
    const declared = new Set();
    const pattern = /(?:^|[;\n])\s*classDef\s+([\w-]+(?:\s*,\s*[\w-]+)*)\s+/g;

    for (const match of source.matchAll(pattern)) {
        for (const name of match[1].split(','))
            declared.add(name.trim());
    }

    const definitions = [...classes]
        .filter(([name]) => !declared.has(name))
        .map(([name, definition]) => `    classDef ${name} ${definition}`)
        .join('\n');

    return definitions ? `${source.trimEnd()}\n\n${definitions}\n` : source;
}

function renderDiagrams() {
    if (!mermaid) return;

    renderQueue = renderQueue.then(async () => {
        const { config, classes } = diagramTheme();
        mermaid.initialize(config);
        const version = ++renderVersion;

        for (const [index, diagram] of diagrams.entries()) {
            try {
                const { svg } = await mermaid.render(
                    `diagram-${version}-${index}`,
                    diagramDefinition(diagram.source, classes),
                );
                let figure = diagram.pre.nextElementSibling;

                if (!figure?.classList.contains('mermaid')) {
                    figure = document.createElement('div');
                    figure.className = 'mermaid';
                    diagram.pre.after(figure);
                }

                diagram.dispose?.();
                figure.innerHTML = svg;
                enableDiagramViewer(figure, diagram);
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

function bindCopyButton(button, getText, label, failureLabel) {
    let timer;
    let disposed = false;
    button.type = 'button';

    function updateButton(icon, title) {
        button.innerHTML = icon;
        button.title = title;
        button.setAttribute('aria-label', title);
    }

    function resetButton() {
        updateButton(copyIcon, label);
        button.classList.remove('copied');
    }

    resetButton();
    button.addEventListener('click', async () => {
        clearTimeout(timer);
        let copied = false;

        try {
            await navigator.clipboard.writeText(getText());
            copied = true;
        } catch {
            /* Clipboard access may be denied. */
        }

        if (disposed) return;

        updateButton(
            copied ? checkIcon : copyIcon,
            copied ? 'Copied!' : failureLabel
        );
        button.classList.toggle('copied', copied);
        clearTimeout(timer);
        timer = setTimeout(resetButton, 2000);
    });

    return () => {
        disposed = true;
        clearTimeout(timer);
    };
}

function addCopyButtons() {
    for (const code of document.querySelectorAll(
        'article pre > code:not(.language-mermaid)'
    )) {
        const pre = code.parentElement;
        const wrapper = document.createElement('div');
        const button = document.createElement('button');

        wrapper.className = 'code-block';
        button.className = 'copy-button';
        bindCopyButton(
            button, () => code.textContent,
            'Copy code', 'Copy failed — select code manually',
        );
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

            window.katex.render(source, element, {
                displayMode: block,
                throwOnError: false
            });
        }
    }

    if (window.hljs) {
        document.querySelectorAll('pre > code:not(.language-mermaid)')
            .forEach(element => window.hljs.highlightElement(element));
    }

    if (diagrams.length) {
        import(
            'https://cdn.jsdelivr.net/npm/mermaid@11.12.0/dist/mermaid.esm.min.mjs'
        )
            .then(module => {
                mermaid = module.default;
                renderDiagrams();
            })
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
            matches.push({
                doc,
                heading: doc.title,
                url: doc.url,
                text: '',
                score: 4
            });
        }

        for (const section of doc.sections) {
            const heading = section.heading.toLowerCase();
            const body = section.text.toLowerCase();
            const sectionText = `${heading} ${body}`;

            if (!containsAll(`${identity} ${sectionText}`)) continue;
            if (titleMatch && !containsAll(sectionText)) continue;
            if (
                titleMatch
                && heading === doc.title.toLowerCase()
                && !containsAll(body)
            ) continue;

            const score = containsAll(heading)
                ? 3
                : containsAll(sectionText) ? 2 : 1;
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

    return `${
        start ? '…' : ''
    }${text.slice(start, end)}${
        end < text.length ? '…' : ''
    }`;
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
            appendHighlighted(
                snippet, excerpt(match.text, pattern), pattern
            );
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
            searchIndex = fetch(indexUrl)
                .then(response => {
                    if (!response.ok)
                        throw new Error('Search index unavailable');

                    return response.json();
                })
                .catch(error => {
                    searchIndex = undefined;
                    throw error;
                });
        }

        const documents = await searchIndex;

        if (version !== searchVersion) return;

        renderSearch(findMatches(documents, query), query, indexUrl);
    } catch {
        if (version === searchVersion)
            results.textContent = 'Search unavailable.';
    }
});
