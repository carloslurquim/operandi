// Small, dependency-free helpers shared by the browser and Node tests.
export function createClient(base, { fetcher = globalThis.fetch, storage, now = Date.now } = {}) {
	const memory = new Map();
	const pending = new Map();
	async function load(path, { fresh = false, body } = {}) {
		const url = new URL(path, `${base}/`).href;
		const key = `template-site:${url}:${body || ''}`;
		let saved = memory.get(key);
		try {
			saved ||= JSON.parse(storage?.getItem(key) || 'null');
		} catch {
			/* Cache is optional. */
		}
		if (!fresh && saved && now() - saved.time < 900000) return { ...saved, stale: false };
		try {
			const response = await fetcher(url, {
				method: body ? 'POST' : 'GET',
				headers: body
					? { Accept: 'text/html', 'Content-Type': 'application/json' }
					: { Accept: 'application/vnd.github+json' },
				...(body ? { body } : {}),
				signal: AbortSignal.timeout(12000),
			});
			if (!response.ok) {
				const error = new Error(`GitHub HTTP ${response.status}`);
				error.status = response.status;
				error.reset = Number(response.headers?.get('x-ratelimit-reset')) * 1000;
				throw error;
			}
			const result = { data: body ? await response.text() : await response.json(), time: now() };
			memory.set(key, result);
			try {
				storage?.setItem(key, JSON.stringify(result));
			} catch {
				/* Private mode or quota. */
			}
			return { ...result, stale: false };
		} catch (error) {
			if (saved && error.status !== 404) return { ...saved, stale: true };
			throw error;
		}
	}
	return function request(path, options = {}) {
		const key = `${path}:${options.body || ''}:${Boolean(options.fresh)}`;
		if (!pending.has(key)) {
			pending.set(
				key,
				load(path, options).finally(() => pending.delete(key)),
			);
		}
		return pending.get(key);
	};
}

export function decodeFile(file) {
	if (file.encoding !== 'base64' || typeof file.content !== 'string')
		throw new Error('Invalid file payload');
	return new TextDecoder().decode(
		Uint8Array.from(atob(file.content.replace(/\s/g, '')), (char) => char.charCodeAt(0)),
	);
}

export function documentPath(slug, language) {
	if (language === 'es') return `docs/es/${slug}.md`;
	return slug === 'overview' ? 'README.md' : `docs/${slug}.md`;
}

export function stableRelease(releases) {
	return releases
		.filter((item) => !item.draft && !item.prerelease)
		.sort((a, b) => new Date(b.published_at) - new Date(a.published_at))[0];
}

export function firstParagraph(markdown) {
	return (
		markdown
			.split(/\n\s*\n/)
			.find((part) => part.trim() && !part.startsWith('#'))
			?.replace(/[`*]/g, '')
			.replace(/\n/g, ' ') || ''
	);
}
