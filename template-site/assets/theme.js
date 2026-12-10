// Run before styles load to avoid a flash of the wrong theme.
(() => {
	const media = matchMedia('(prefers-color-scheme: dark)');
	let preference = 'auto';
	try {
		const saved = localStorage.getItem('template-theme');
		if (['auto', 'light', 'dark'].includes(saved)) preference = saved;
	} catch {
		/* Storage is optional. */
	}
	function apply() {
		document.documentElement.dataset.theme =
			preference === 'auto' ? (media.matches ? 'dark' : 'light') : preference;
	}
	apply();
	media.addEventListener('change', apply);
	document.addEventListener('DOMContentLoaded', () => {
		const control = document.getElementById('theme');
		control.value = preference;
		control.addEventListener('change', () => {
			preference = control.value;
			try {
				localStorage.setItem('template-theme', preference);
			} catch {
				/* Private mode. */
			}
			apply();
		});
	});
})();
