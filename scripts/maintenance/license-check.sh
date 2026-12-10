#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=./scripts/lib/common.sh
source "$SCRIPT_DIR/../lib/common.sh"

usage() {
	cat <<'EOF'
Usage: license-check.sh [PROJECT_DIR] [--file FILE]

Check for an MIT license, the expected copyright holder and a non-future year.
EOF
}

project_input=""
file_input=""
while (($#)); do
	case "$1" in
		-f | --file)
			(($# >= 2)) || common::die "Missing value for $1"
			file_input=$2
			shift 2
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

project_dir=$(common::resolve_dir "${project_input:-.}")
if [[ -z "$file_input" ]]; then
	if [[ -f "$project_dir/LICENSE" ]]; then
		license_file="$project_dir/LICENSE"
	elif [[ -f "$project_dir/LICENSE.txt" ]]; then
		license_file="$project_dir/LICENSE.txt"
	else
		common::die "No LICENSE or LICENSE.txt found in $project_dir"
	fi
elif [[ "$file_input" = /* ]]; then
	license_file=$file_input
else
	license_file="$project_dir/$file_input"
fi

[[ -f "$license_file" ]] || common::die "License file not found: $license_file"
errors=0

if ! grep -Fq 'MIT License' "$license_file"; then
	common::error 'MIT license heading is missing.'
	((errors += 1))
fi

if ! grep -Fq 'Carlos Lurqui' "$license_file"; then
	common::error 'Copyright holder must be Carlos Lurqui.'
	((errors += 1))
fi

current_year=$(date +%Y)
if ! grep -Eq "^Copyright( \(c\))? [0-9]{4}(-[0-9]{4})? Carlos Lurqui$" "$license_file"; then
	common::error 'Expected a single copyright line for Carlos Lurqui.'
	((errors += 1))
else
	copyright_line=$(grep -E '^Copyright( \(c\))? [0-9]{4}(-[0-9]{4})? Carlos Lurqui$' "$license_file" | sed -n '1p')
	year_field=$(printf '%s\n' "$copyright_line" | awk '{ for (i = 1; i <= NF; i++) if ($i ~ /^[0-9]{4}(-[0-9]{4})?$/) { print $i; exit } }')
	copyright_end=${year_field##*-}
	if ((10#$copyright_end > 10#$current_year)); then
		common::error "Copyright year $copyright_end is in the future (current year: $current_year)."
		((errors += 1))
	fi
fi

if ((errors)); then
	common::error "License check failed with $errors issue(s)."
	exit 1
fi

common::success "MIT license and copyright metadata are valid: $license_file"
