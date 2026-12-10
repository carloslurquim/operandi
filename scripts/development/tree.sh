#!/usr/bin/env bash

set -Eeuo pipefail

usage() {
	cat <<'EOF'
Usage: tree.sh [PROJECT_DIR] [OPTIONS]

Options:
  -d, --depth N  Maximum depth (default: 3)
  -a, --all      Include hidden files
  -h, --help     Show this help
EOF
}

project_input="."
project_set=false
max_depth=3
show_hidden=false

while (($#)); do
	case "$1" in
		-d | --depth)
			(($# >= 2)) || {
				printf 'error: missing depth value\n' >&2
				exit 2
			}
			max_depth=$2
			shift 2
			;;
		-a | --all)
			show_hidden=true
			shift
			;;
		-h | --help)
			usage
			exit 0
			;;
		-*)
			printf 'error: unknown option: %s\n' "$1" >&2
			exit 2
			;;
		*)
			[[ "$project_set" == false ]] || {
				printf 'error: only one directory is accepted\n' >&2
				exit 2
			}
			project_input=$1
			project_set=true
			shift
			;;
	esac
done

[[ "$max_depth" =~ ^[1-9][0-9]*$ ]] || {
	printf 'error: depth must be a positive integer\n' >&2
	exit 2
}
[[ -d "$project_input" ]] || {
	printf 'error: directory not found: %s\n' "$project_input" >&2
	exit 1
}
project_dir=$(cd -- "$project_input" && pwd -P)
printf '%s/\n' "${project_dir##*/}"

find_args=("$project_dir" -mindepth 1 -maxdepth "$max_depth")
if [[ "$show_hidden" != true ]]; then
	find_args+=(-path "$project_dir/.*" -prune -o -print0)
else
	find_args+=(-print0)
fi

while IFS= read -r -d '' entry; do
	relative=${entry#"$project_dir"/}
	case "/$relative/" in
		*/.git/* | */node_modules/* | */.venv/* | */venv/* | */__pycache__/* | */.pytest_cache/* | */.mypy_cache/* | */.ruff_cache/* | */target/* | */dist/* | */build/* | */coverage/* | */.next/* | */.nuxt/* | */.turbo/*)
			continue
			;;
	esac
	depth=${relative//[^\/]/}
	level=$((${#depth} + 1))
	indent=$(printf '%*s' "$(((level - 1) * 2))" '')
	if [[ -d "$entry" ]]; then
		printf '%s├── %s/\n' "$indent" "${relative##*/}"
	else
		printf '%s├── %s\n' "$indent" "${relative##*/}"
	fi
done < <(find "${find_args[@]}" | sort -z)
