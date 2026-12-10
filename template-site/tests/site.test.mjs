import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import test from 'node:test';

const siteDirectory = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const rootDirectory = path.dirname(siteDirectory);
const readSiteFile = (name) => readFile(path.join(siteDirectory, name), 'utf8');

const html = await readSiteFile('index.html');
const script = await readSiteFile('assets/site.js');
const css = await readSiteFile('assets/site.css');

test('the site includes its local stylesheet and module script', () => {
	assert.match(html, /\.\/assets\/site\.css/);
	assert.match(html, /\.\/assets\/site\.js/);
});

test('local Tacit stylesheet matches its declared integrity', async () => {
	const stylesheet = html.match(/<link\b[^>]*href="\.\/assets\/vendor\/tacit-css\.min\.css"[^>]*>/);

	assert.ok(stylesheet, 'The local Tacit stylesheet link is missing');

	const integrity = stylesheet[0].match(/integrity="([^"]+)"/);

	assert.ok(integrity, 'The stylesheet integrity attribute is missing');

	const css = await readFile(path.join(siteDirectory, 'assets/vendor/tacit-css.min.css'));

	const expected = 'sha384-' + createHash('sha384').update(css).digest('base64');

	assert.equal(integrity[1], expected);
});

test('the website reads repository data and Markdown from the public GitHub API', () => {
	assert.match(script, /https:\/\/api\.github\.com/);
	assert.match(script, /\/markdown/);
	assert.match(script, /mode: 'gfm'/);
	assert.doesNotMatch(script, /Authorization\s*:/i);
});

test('English and Spanish documentation sources exist', async () => {
	for (const name of [
		'docs/architecture.md',
		'docs/conventions.md',
		'docs/scripts.md',
		'docs/structure.md',
		'docs/es/overview.md',
		'docs/es/architecture.md',
		'docs/es/conventions.md',
		'docs/es/scripts.md',
		'docs/es/structure.md',
	]) {
		await assert.doesNotReject(readFile(path.join(rootDirectory, name), 'utf8'));
	}
});

test('the layout has a responsive breakpoint', () => {
	assert.match(css, /@media\s*\((?:max-width:|width\s*<=)/);
});
