#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=./scripts/lib/common.sh
source "$SCRIPT_DIR/../lib/common.sh"

usage() {
	cat <<'EOF'
Usage: gga.sh [PROJECT_DIR] [OPTIONS]

Generate a focused .gitattributes from files present in a project.

Options:
  -o, --output FILE   Output path (default: PROJECT_DIR/.gitattributes)
  -n, --dry-run       Print the generated file without writing it
  -y, --yes           Replace an existing output without asking
  -h, --help          Show this help

Git repositories are scanned using tracked and non-ignored untracked files.
Non-Git directories are scanned recursively, excluding common cache/build dirs.
Unknown file types are reported and are not guessed as text or binary.
EOF
}

project_input=""
output_input=""
dry_run=false
yes=false

while (($#)); do
	case "$1" in
		-o | --output)
			(($# >= 2)) || common::die "Missing value for $1"
			output_input=$2
			shift 2
			;;
		-n | --dry-run)
			dry_run=true
			shift
			;;
		-y | --yes)
			yes=true
			shift
			;;
		-h | --help)
			usage
			exit 0
			;;
		-*)
			common::die "Unknown option: $1"
			;;
		*)
			[[ -z "$project_input" ]] || common::die "Only one project directory may be supplied"
			project_input=$1
			shift
			;;
	esac
done

if [[ -z "$project_input" ]]; then
	if [[ -t 0 ]]; then
		read -r -p "Project directory: " project_input
	else
		project_input="."
	fi
fi

project_dir=$(common::resolve_dir "$project_input")
if git -C "$project_dir" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
	project_dir=$(git -C "$project_dir" rev-parse --show-toplevel)
fi
if [[ -z "$output_input" ]]; then
	output_file="$project_dir/.gitattributes"
elif [[ "$output_input" = /* ]]; then
	output_file=$output_input
else
	output_file="$project_dir/$output_input"
fi

files=()
if git -C "$project_dir" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
	while IFS= read -r -d '' relative_path; do
		files+=("$relative_path")
	done < <(git -C "$project_dir" ls-files -z --cached --others --exclude-standard)
else
	while IFS= read -r -d '' absolute_path; do
		files+=("${absolute_path#"$project_dir"/}")
	done < <(find "$project_dir" \
		-type d \( -name .git -o -name node_modules -o -name .venv -o -name venv \
		-o -name __pycache__ -o -name .pytest_cache -o -name .mypy_cache \
		-o -name .ruff_cache -o -name target -o -name build -o -name dist \
		-o -name coverage -o -name .next -o -name .nuxt -o -name .turbo \) -prune \
		-o -type f -print0)
fi

text_rules=()
binary_rules=()
special_rules=()
unclassified=()
languages=()
declare -A language_counts=()
scanned_count=0

add_unique() {
	local -n target=$1
	local value=$2
	local existing
	for existing in "${target[@]:-}"; do
		[[ "$existing" == "$value" ]] && return 0
	done
	target+=("$value")
}

classify_extension() {
	local extension=$1
	case "$extension" in
		md | markdown)
			printf '%s\t%s\n' 'text diff=markdown' 'Markdown'
			;;
		py | pyi)
			printf '%s\t%s\n' 'text diff=python' 'Python'
			;;
		c | h | cc | cpp | cxx | hpp | hh | hxx)
			printf '%s\t%s\n' 'text diff=cpp' 'C / C++'
			;;
		m)
			printf '%s\t%s\n' 'text' 'Objective-C / MATLAB (.m)'
			;;
		mm)
			printf '%s\t%s\n' 'text diff=cpp' 'Objective-C++'
			;;
		cs)
			printf '%s\t%s\n' 'text' 'C#'
			;;
		java)
			printf '%s\t%s\n' 'text diff=java' 'Java'
			;;
		rb)
			printf '%s\t%s\n' 'text diff=ruby' 'Ruby'
			;;
		php)
			printf '%s\t%s\n' 'text diff=php' 'PHP'
			;;
		sh | bash)
			printf '%s\t%s\n' 'text eol=lf' 'Shell'
			;;
		bat | cmd | ps1)
			printf '%s\t%s\n' 'text eol=crlf' 'Windows scripts'
			;;
		png | jpg | jpeg | gif | webp | ico | bmp | tif | tiff | avif | heic | icns | cur | psd | xcf | blend | mp3 | wav | ogg | flac | aac | m4a | aiff | mp4 | mov | avi | mkv | webm | mpg | mpeg | woff | woff2 | ttf | ttc | otf | eot | pdf | zip | gz | bz2 | xz | 7z | rar | tar | dylib | dll | so | exe | class | jar | o | a | pyc | wasm | bin | db | sqlite | iso | dmg | deb | rpm)
			printf '%s\t%s\n' 'binary' 'Binary assets'
			;;
		css)
			printf '%s\t%s\n' 'text' 'CSS'
			;;
		scss)
			printf '%s\t%s\n' 'text' 'SCSS'
			;;
		sass)
			printf '%s\t%s\n' 'text' 'Sass'
			;;
		less)
			printf '%s\t%s\n' 'text' 'Less'
			;;
		js | mjs | cjs)
			printf '%s\t%s\n' 'text' 'JavaScript'
			;;
		jsx)
			printf '%s\t%s\n' 'text' 'JavaScript JSX'
			;;
		ts)
			printf '%s\t%s\n' 'text' 'TypeScript'
			;;
		tsx)
			printf '%s\t%s\n' 'text' 'TypeScript JSX'
			;;
		mdx)
			printf '%s\t%s\n' 'text' 'MDX'
			;;
		vue)
			printf '%s\t%s\n' 'text' 'Vue SFC'
			;;
		svelte)
			printf '%s\t%s\n' 'text' 'Svelte'
			;;
		astro)
			printf '%s\t%s\n' 'text' 'Astro'
			;;
		kt | kts)
			printf '%s\t%s\n' 'text' 'Kotlin'
			;;
		swift)
			printf '%s\t%s\n' 'text' 'Swift'
			;;
		scala)
			printf '%s\t%s\n' 'text' 'Scala'
			;;
		dart)
			printf '%s\t%s\n' 'text' 'Dart'
			;;
		lua)
			printf '%s\t%s\n' 'text' 'Lua'
			;;
		pl | pm)
			printf '%s\t%s\n' 'text diff=perl' 'Perl'
			;;
		r)
			printf '%s\t%s\n' 'text' 'R'
			;;
		ex | exs)
			printf '%s\t%s\n' 'text' 'Elixir'
			;;
		hs | lhs)
			printf '%s\t%s\n' 'text' 'Haskell'
			;;
		ml | mli)
			printf '%s\t%s\n' 'text' 'OCaml'
			;;
		svg)
			printf '%s\t%s\n' 'text' 'SVG'
			;;
		go)
			printf '%s\t%s\n' 'text' 'Go'
			;;
		rs)
			printf '%s\t%s\n' 'text' 'Rust'
			;;
		yml | yaml)
			printf '%s\t%s\n' 'text' 'YAML'
			;;
		json | jsonc)
			printf '%s\t%s\n' 'text' 'JSON'
			;;
		toml)
			printf '%s\t%s\n' 'text' 'TOML'
			;;
		xml)
			printf '%s\t%s\n' 'text' 'XML'
			;;
		html | htm)
			printf '%s\t%s\n' 'text' 'HTML'
			;;
		sql)
			printf '%s\t%s\n' 'text' 'SQL'
			;;
		graphql)
			printf '%s\t%s\n' 'text' 'GraphQL'
			;;
		proto)
			printf '%s\t%s\n' 'text' 'Protocol Buffers'
			;;
		ini | cfg | conf | properties)
			printf '%s\t%s\n' 'text' 'Configuration'
			;;
		txt | csv | tsv | rst | adoc | tex | lock)
			printf '%s\t%s\n' 'text' 'Text / data'
			;;
		*)
			return 1
			;;
	esac
}

for relative_path in "${files[@]}"; do
	[[ -n "$relative_path" ]] || continue
	((scanned_count += 1))
	base_name=${relative_path##*/}

	case "$base_name" in
		.editorconfig | .gitattributes | .gitignore | .gitmodules | .gitkeep | .npmrc | .nvmrc | .python-version | .ruby-version | Dockerfile | Containerfile | Makefile | GNUmakefile | Justfile | LICENSE | LICENSE.* | COPYING | CHANGELOG | README | CODEOWNERS)
			escaped_path=${relative_path//\\/\\\\}
			escaped_path=${escaped_path// /\\ }
			add_unique special_rules "$escaped_path text"
			continue
			;;
		*.env.example | *.env.sample | *.env.template)
			add_unique special_rules "${base_name} text"
			continue
			;;
	esac

	if [[ "$base_name" == *.* && "$base_name" != .* ]]; then
		extension=${base_name##*.}
		pattern="*.$extension"
		if classification=$(classify_extension "${extension,,}"); then
			attribute=${classification%%$'\t'*}
			language=${classification#*$'\t'}
			if [[ "$attribute" == binary ]]; then
				add_unique binary_rules "$pattern binary"
			else
				add_unique text_rules "$pattern $attribute"
			fi
			add_unique languages "$language"
			((language_counts["$language"] += 1))
			continue
		fi
	fi

	if command -v file >/dev/null 2>&1 && [[ -f "$project_dir/$relative_path" ]]; then
		mime_type=$(file --brief --mime-type -- "$project_dir/$relative_path" 2>/dev/null || true)
		case "$mime_type" in
			text/* | application/json | application/xml | application/javascript | image/svg+xml)
				if [[ "$base_name" == *.* ]]; then
					add_unique text_rules "*.${base_name##*.} text"
					add_unique languages "Other text"
					((language_counts["Other text"] += 1))
				else
					escaped_path=${relative_path//\\/\\\\}
					escaped_path=${escaped_path// /\\ }
					add_unique special_rules "$escaped_path text"
				fi
				;;
			image/* | audio/* | video/* | application/octet-stream | application/zip | application/pdf | application/x-* | font/*)
				if [[ "$base_name" == *.* ]]; then
					add_unique binary_rules "*.${base_name##*.} binary"
					add_unique languages "Binary assets"
					((language_counts["Binary assets"] += 1))
				else
					escaped_path=${relative_path//\\/\\\\}
					escaped_path=${escaped_path// /\\ }
					add_unique special_rules "$escaped_path binary"
				fi
				;;
			*)
				add_unique unclassified "$relative_path ($mime_type)"
				;;
		esac
	else
		add_unique unclassified "$relative_path"
	fi
done

sort_array() {
	local -n values=$1
	if ((${#values[@]})); then
		mapfile -t values < <(printf '%s\n' "${values[@]}" | LC_ALL=C sort -u)
	fi
}

if [[ "$output_file" == "$project_dir/.gitattributes" ]]; then
	add_unique special_rules ".gitattributes text"
fi

sort_array text_rules
sort_array binary_rules
sort_array special_rules
sort_array languages
sort_array unclassified

temporary_file=$(mktemp "${TMPDIR:-/tmp}/gga.XXXXXX")
trap 'rm -f -- "$temporary_file"' EXIT

{
	printf '# Generated by gga.sh. Review before committing.\n'
	printf '# Regenerate with: gga.sh <project-directory>\n\n'
	printf '# Normalize text files\n'
	printf '* text=auto eol=lf\n'
	if ((${#text_rules[@]})); then
		printf '\n# Text files\n'
		printf '%s\n' "${text_rules[@]}"
	fi
	if ((${#binary_rules[@]})); then
		printf '\n# Binary files\n'
		printf '%s\n' "${binary_rules[@]}"
	fi
	if ((${#special_rules[@]})); then
		printf '\n# Special files\n'
		printf '%s\n' "${special_rules[@]}"
	fi
} >"$temporary_file"

printf 'Git Attributes Generator\n'
printf 'Project: %s\n' "$project_dir"
printf 'Files scanned: %d\n' "$scanned_count"
if ((${#languages[@]})); then
	printf 'Detected file types:\n'
	for language in "${languages[@]}"; do
		printf '  %-24s %d file(s)\n' "$language" "${language_counts[$language]}"
	done
fi
if ((${#unclassified[@]})); then
	printf '\nUnclassified files (no rule generated):\n'
	printf '  %s\n' "${unclassified[@]}"
fi

if [[ "$dry_run" == true ]]; then
	printf '\nPreview: %s\n\n' "$output_file"
	cat -- "$temporary_file"
	exit 0
fi

if [[ -e "$output_file" && "$yes" != true ]]; then
	if ! common::confirm "Replace $output_file?"; then
		common::info 'No changes made.'
		exit 0
	fi
fi

if [[ -e "$output_file" ]] && cmp -s -- "$temporary_file" "$output_file"; then
	common::success '.gitattributes is already up to date.'
	exit 0
fi

output_dir=$(dirname -- "$output_file")
[[ -d "$output_dir" ]] || common::die "Output directory does not exist: $output_dir"
staged_output=$(mktemp "$output_dir/.gitattributes.XXXXXX")
trap 'rm -f -- "$temporary_file" "$staged_output"' EXIT
install -m 0644 -- "$temporary_file" "$staged_output"
mv -f -- "$staged_output" "$output_file"
common::success "Wrote $output_file"
