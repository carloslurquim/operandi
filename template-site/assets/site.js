import {
	createClient,
	decodeFile,
	documentPath,
	stableRelease,
	firstParagraph,
} from './github.mjs';

const OWNER = 'carloslurquim';
const REPOSITORY = 'template';
const API = 'https://api.github.com';
const ROOT = `/repos/${OWNER}/${REPOSITORY}`;
const WEB = `https://github.com/${OWNER}/${REPOSITORY}`;
const PAGES = ['overview', 'architecture', 'conventions', 'scripts', 'structure'];
// English is canonical; Spanish documents are loaded live from docs/es.
const COPY = {
	en: {
		retryAt: 'Try again after',
		theme: 'Theme',
		auto: 'Auto',
		light: 'Light',
		dark: 'Dark',
		skip: 'Skip to content',
		repository: 'Source repository ↗',
		version: 'Version',
		stars: 'Stars',
		updated: 'Last push',
		versions: 'Tags & releases',
		documentation: 'Documentation',
		refresh: 'Refresh',
		source: 'View Markdown source ↗',
		api: 'Content from the GitHub API.',
		overview: 'Overview',
		architecture: 'Architecture',
		conventions: 'Conventions',
		scripts: 'Scripts',
		structure: 'Structure',
		loading: 'Loading from GitHub…',
		error: 'GitHub is unavailable or its request limit has been reached. Try Refresh later.',
		unreleased: 'Unreleased',
		unavailable: 'Unavailable',
		noTags: 'No tags published.',
		noReleases: 'No releases published.',
		saved: 'Saved copy — refresh failed.',
		fetched: 'Fetched',
		fallback: 'Spanish translation unavailable; showing the English source.',
		tag: 'tag only',
		more: 'Full history ↗',
		missing: 'Some metadata is unavailable.',
		original: 'Description shown in its original language.',
	},
	es: {
		retryAt: 'Reintenta a partir de',
		theme: 'Tema',
		auto: 'Auto',
		light: 'Claro',
		dark: 'Oscuro',
		skip: 'Saltar al contenido',
		repository: 'Repositorio original ↗',
		version: 'Versión',
		stars: 'Estrellas',
		updated: 'Último push',
		versions: 'Tags y releases',
		documentation: 'Documentación',
		refresh: 'Actualizar',
		source: 'Ver Markdown original ↗',
		api: 'Contenido desde la API de GitHub.',
		overview: 'Introducción',
		architecture: 'Arquitectura',
		conventions: 'Convenciones',
		scripts: 'Scripts',
		structure: 'Estructura',
		loading: 'Cargando desde GitHub…',
		error:
			'GitHub no está disponible o se ha alcanzado el límite de consultas. Prueba a actualizar más tarde.',
		unreleased: 'Sin publicar',
		unavailable: 'No disponible',
		noTags: 'No hay tags publicados.',
		noReleases: 'No hay releases publicadas.',
		saved: 'Copia guardada: no se pudo actualizar.',
		fetched: 'Consultado',
		fallback: 'Traducción española no disponible; se muestra el original inglés.',
		tag: 'solo tag',
		more: 'Historial completo ↗',
		missing: 'Algunos metadatos no están disponibles.',
		original: 'Descripción en su idioma original.',
	},
};
const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
let language = params.get('lang') === 'es' ? 'es' : 'en';
let active = PAGES.includes(params.get('doc')) ? params.get('doc') : 'overview';
let revision = 0;
let repository;
let metadata = [];
let summary = '';
let summaryResult;
let metadataBusy = true;
let documentStatus = '';
let descriptionNote = '';
let storage;
try {
	storage = localStorage;
} catch {
	/* Storage is optional. */
}
const request = createClient(API, { storage });
const text = (key) => COPY[language][key];
const element = (tag, content) => {
	const el = document.createElement(tag);
	el.textContent = content;
	return el;
};
function link(label, url) {
	const el = element('a', label);
	el.href = url;
	return el;
}
function date(value) {
	return new Intl.DateTimeFormat(language, { dateStyle: 'medium' }).format(new Date(value));
}
function retryNotice(error) {
	return error?.reset > Date.now()
		? `${text('retryAt')} ${new Date(error.reset).toLocaleTimeString(language)}`
		: '';
}
function status() {
	const results = metadata.filter((item) => item.status === 'fulfilled').map((item) => item.value);
	if (language === 'es' && summaryResult) results.push(summaryResult);
	const prefix = results.some((item) => item.stale) ? text('saved') : '';
	const reset = metadata.map((item) => retryNotice(item.reason)).find(Boolean);
	const missing = metadata.some((item) => item.status === 'rejected') ? text('missing') : '';
	$('api-status').textContent = [
		metadataBusy ? text('loading') : prefix,
		missing,
		reset,
		descriptionNote,
		documentStatus,
	]
		.filter(Boolean)
		.join(' · ');
}
function renderMetadata() {
	const data = metadata.map((item) => (item.status === 'fulfilled' ? item.value.data : null));
	const [repo, releases, tags] = data;
	const latest = releases ? stableRelease(releases) : null;
	$('stat-version').textContent =
		latest?.tag_name ||
		(tags?.[0]
			? `${tags[0].name} (${text('tag')})`
			: releases && tags
				? text('unreleased')
				: text('unavailable'));
	$('stat-stars').textContent = repo ? repo.stargazers_count.toLocaleString(language) : '—';
	$('stat-forks').textContent = repo ? repo.forks_count.toLocaleString(language) : '—';
	$('stat-updated').textContent = repo?.pushed_at ? date(repo.pushed_at) : '—';
	$('license').textContent = repo?.license?.spdx_id || '';
	$('repo-description').textContent =
		language === 'es' && summary
			? summary
			: repo?.description || text(metadataBusy ? 'loading' : 'unavailable');
	$('repo-description').lang = language === 'es' && summary ? 'es' : 'en';
	const container = $('versions-content');
	container.replaceChildren();
	for (const [items, heading, empty, url] of [
		[releases, 'Releases', 'noReleases', 'releases'],
		[tags, 'Tags', 'noTags', 'tags'],
	]) {
		container.append(element('strong', heading));
		if (!items?.length) container.append(element('p', text(items ? empty : 'unavailable')));
		for (const item of (items || []).slice(0, 10)) {
			const p = element('p', '');
			p.append(
				link(
					item.name || item.tag_name,
					item.html_url || `${WEB}/releases/tag/${encodeURIComponent(item.name)}`,
				),
			);
			if (item.published_at)
				p.append(
					element(
						'small',
						` · ${date(item.published_at)}${item.prerelease ? ' · prerelease' : ''}`,
					),
				);
			container.append(p);
		}
		container.append(link(text('more'), `${WEB}/${url}`));
	}
	status();
}
function renderControls() {
	document.documentElement.lang = language;
	$('theme').setAttribute('aria-label', text('theme'));
	document.title = `template · ${text('documentation')}`;
	for (const el of document.querySelectorAll('[data-copy]')) el.textContent = text(el.dataset.copy);
	for (const el of document.querySelectorAll('[data-language]')) {
		el.setAttribute('aria-current', String(el.dataset.language === language));
		el.href = `?lang=${el.dataset.language}&doc=${active}`;
	}
	$('document-navigation').setAttribute('aria-label', text('documentation'));
	$('document-navigation').replaceChildren(
		...PAGES.map((slug) => {
			const el = link(text(slug), `?lang=${language}&doc=${slug}`);
			el.dataset.document = slug;
			if (slug === active) el.setAttribute('aria-current', 'page');
			return el;
		}),
	);
	const url = new URL(location.href);
	url.searchParams.set('lang', language);
	url.searchParams.set('doc', active);
	history.replaceState(null, '', url);
	renderMetadata();
}
async function file(path, fresh) {
	const branch = encodeURIComponent(repository?.default_branch || 'main');
	return request(`${ROOT}/contents/${path}?ref=${branch}`, { fresh });
}
// GitHub renders GFM. Restrict the returned markup further to documentation elements.
function documentFragment(html, path) {
	const parsed = new DOMParser().parseFromString(html, 'text/html');
	const allowed = new Set(
		'P DIV SPAN H1 H2 H3 H4 H5 H6 A STRONG EM DEL UL OL LI PRE CODE BLOCKQUOTE TABLE THEAD TBODY TR TH TD HR BR DETAILS SUMMARY'.split(
			' ',
		),
	);
	for (const el of [...parsed.body.querySelectorAll('*')]) {
		if (!allowed.has(el.tagName)) {
			// GitHub wraps GFM tables in this custom accessibility element.
			if (['MARKDOWN-ACCESSIBILITY-TABLE', 'MARKDOWN-ACCESSIBLITY-TABLE'].includes(el.tagName))
				el.replaceWith(...el.childNodes);
			else el.remove();
			continue;
		}
		const href = el.getAttribute('href');
		for (const attr of [...el.attributes]) el.removeAttribute(attr.name);
		if (el.tagName === 'A' && href) {
			try {
				const url = new URL(
					href,
					`${WEB}/blob/${encodeURIComponent(repository?.default_branch || 'main')}/${path}`,
				);
				if (url.protocol === 'https:') {
					el.href = url.href;
					el.rel = 'noopener noreferrer';
				}
			} catch {
				/* Ignore malformed URLs. */
			}
		}
	}
	for (const table of parsed.body.querySelectorAll('table')) {
		const wrapper = document.createElement('div');
		wrapper.className = 'table-scroll';
		wrapper.tabIndex = 0;
		wrapper.setAttribute('role', 'region');
		wrapper.setAttribute(
			'aria-label',
			language === 'es' ? 'Tabla de documentación' : 'Documentation table',
		);
		table.replaceWith(wrapper);
		wrapper.append(table);
	}
	// The overview's title/intro already appears in the hero; keep the guide itself.
	if (active === 'overview') {
		const firstSection = parsed.body.querySelector('h2');
		if (firstSection?.parentElement === parsed.body) {
			while (parsed.body.firstChild !== firstSection) parsed.body.firstChild.remove();
		}
	}
	const fragment = document.createDocumentFragment();
	fragment.append(...parsed.body.childNodes);
	return fragment;
}
async function loadDocument(fresh = false) {
	const id = ++revision;
	const lang = language;
	let path = documentPath(active, lang);
	let fallback = false;
	$('document-content').textContent = text('loading');
	$('document-content').setAttribute('aria-busy', 'true');
	documentStatus = '';
	status();
	$('source-link').href =
		`${WEB}/blob/${encodeURIComponent(repository?.default_branch || 'main')}/${path}`;
	try {
		let result;
		try {
			result = await file(path, fresh);
		} catch (error) {
			if (lang !== 'es' || error.status !== 404) throw error;
			fallback = true;
			path = documentPath(active, 'en');
			result = await file(path, fresh);
		}
		if (id !== revision) return;
		const rendered = await request('/markdown', {
			fresh,
			body: JSON.stringify({
				text: decodeFile(result.data),
				mode: 'gfm',
				context: `${OWNER}/${REPOSITORY}`,
			}),
		});
		if (id !== revision) return;
		$('document-content').replaceChildren(documentFragment(rendered.data, path));
		$('document-content').lang = fallback ? 'en' : lang;
		$('source-link').href =
			`${WEB}/blob/${encodeURIComponent(repository?.default_branch || 'main')}/${path}`;
		documentStatus = [
			fallback ? text('fallback') : '',
			result.stale || rendered.stale ? text('saved') : '',
			`${text('fetched')} ${date(result.time)}`,
		]
			.filter(Boolean)
			.join(' · ');
	} catch (error) {
		if (id !== revision) return;
		$('document-content').textContent = text('error');
		documentStatus = [text('error'), retryNotice(error)].filter(Boolean).join(' · ');
	} finally {
		if (id === revision) {
			$('document-content').setAttribute('aria-busy', 'false');
			status();
		}
	}
}
async function loadSummary(fresh = false) {
	descriptionNote = '';
	if (language !== 'es') return;
	try {
		const result = await file('docs/es/overview.md', fresh);
		summary = firstParagraph(decodeFile(result.data));
		summaryResult = result;
	} catch {
		if (language === 'es') descriptionNote = text('original');
	}
	renderMetadata();
}
async function loadMetadata(fresh = false) {
	metadataBusy = true;
	status();
	metadata = await Promise.allSettled([
		request(ROOT, { fresh }),
		request(`${ROOT}/releases?per_page=100`, { fresh }),
		request(`${ROOT}/tags?per_page=100`, { fresh }),
	]);
	repository = metadata[0].status === 'fulfilled' ? metadata[0].value.data : null;
	metadataBusy = false;
	renderMetadata();
}
for (const el of document.querySelectorAll('[data-language]')) {
	el.addEventListener('click', (event) => {
		event.preventDefault();
		language = el.dataset.language;
		descriptionNote = '';
		renderControls();
		void loadSummary();
		void loadDocument();
	});
}
$('document-navigation').addEventListener('click', (event) => {
	const el = event.target.closest('a[data-document]');
	if (!el) return;
	event.preventDefault();
	active = el.dataset.document;
	renderControls();
	void loadDocument();
});
$('refresh').addEventListener('click', async () => {
	$('refresh').disabled = true;
	try {
		await loadMetadata(true);
		await Promise.all([loadSummary(true), loadDocument(true)]);
	} finally {
		$('refresh').disabled = false;
	}
});
renderControls();
await loadMetadata();
await Promise.all([loadSummary(), loadDocument()]);
