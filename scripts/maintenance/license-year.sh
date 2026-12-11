#!/usr/bin/env bash

set -Eeuo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=./scripts/lib/common.sh
source "$SCRIPT_DIR/../lib/common.sh"

usage() {
	cat <<'EOF'
Usage: license-year.sh [PROJECT_DIR] [OPTIONS]

Update the copyright year in LICENSE (or LICENSE.txt).

Options:
  -f, --file FILE   License file path (default: auto-detect)
  -y, --year YEAR   Override the current year (useful for tests)
  -n, --dry-run     Print the proposed change without writing
  -h, --help        Show this help

The first copyright year is preserved. A future-dated year is corrected.
EOF
}

project_input=""
license_input=""
year=$(date +%Y)
dry_run=false

while (($#)); do
	case "$1" in
		-f | --file)
			(($# >= 2)) || common::die "Missing value for $1"
			license_input=$2
			shift 2
			;;
		-y | --year)
			(($# >= 2)) || common::die "Missing value for $1"
			year=$2
			shift 2
			;;
		-n | --dry-run)
			dry_run=true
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

[[ "$year" =~ ^[0-9]{4}$ ]] || common::die "Year must contain four digits"
project_dir=$(common::resolve_dir "${project_input:-.}")

if [[ -z "$license_input" ]]; then
	if [[ -f "$project_dir/LICENSE" ]]; then
		license_file="$project_dir/LICENSE"
	elif [[ -f "$project_dir/LICENSE.txt" ]]; then
		license_file="$project_dir/LICENSE.txt"
	else
		common::die "No LICENSE or LICENSE.txt found in $project_dir"
	fi
elif [[ "$license_input" = /* ]]; then
	license_file=$license_input
else
	license_file="$project_dir/$license_input"
fi

[[ -f "$license_file" ]] || common::die "License file not found: $license_file"
if [[ "$dry_run" == true ]]; then
	temporary_file=$(mktemp "${TMPDIR:-/tmp}/license-year.XXXXXX")
else
	temporary_file=$(mktemp "$(dirname -- "$license_file")/.license-year.XXXXXX")
fi
trap 'rm -f -- "$temporary_file"' EXIT

changed=false
matched=false
while IFS= read -r line || [[ -n "$line" ]]; do
	if [[ "$line" == *"Carlos Lurqui"* && "$line" =~ ^([[:space:]]*Copyright([[:space:]]+\(c\))?[[:space:]]+)([0-9]{4})(-([0-9]{4}))?(.*)$ ]]; then
		matched=true
		prefix=${BASH_REMATCH[1]}
		first_year=${BASH_REMATCH[3]}
		last_year=${BASH_REMATCH[5]:-}
		suffix=${BASH_REMATCH[6]}

		if ((10#$first_year > 10#$year)); then
			updated_year=$year
		elif [[ -n "$last_year" ]]; then
			if ((10#$first_year >= 10#$year)); then
				updated_year=$first_year
			else
				updated_year="$first_year-$year"
			fi
		elif ((10#$first_year < 10#$year)); then
			updated_year="$first_year-$year"
		else
			updated_year=$year
		fi

		new_line="$prefix$updated_year$suffix"
		[[ "$new_line" == "$line" ]] || changed=true
		line=$new_line
	fi
	printf '%s\n' "$line"
done <"$license_file" >"$temporary_file"

if [[ "$matched" != true ]]; then
	common::die "No copyright line for Carlos Lurqui found in $license_file"
fi

if [[ "$changed" != true ]]; then
	common::success "Copyright year is already $year."
	exit 0
fi

if [[ "$dry_run" == true ]]; then
	printf 'Preview: %s\n' "$license_file"
	diff -u -- "$license_file" "$temporary_file" || [[ $? -eq 1 ]]
	exit 0
fi

chmod --reference="$license_file" "$temporary_file" 2>/dev/null || true
mv -- "$temporary_file" "$license_file"
common::success "Updated copyright year in $license_file"
