#!/usr/bin/env bash

if [[ -n "${TEMPLATE_COMMON_LOADED:-}" ]]; then
	return 0
fi
TEMPLATE_COMMON_LOADED=1

common::info() {
	printf 'info: %s\n' "$*"
}

common::success() {
	printf 'ok: %s\n' "$*"
}

common::warn() {
	printf 'warning: %s\n' "$*" >&2
}

common::error() {
	printf 'error: %s\n' "$*" >&2
}

common::die() {
	local message=$1
	local status=${2:-1}
	common::error "$message"
	exit "$status"
}

common::resolve_dir() {
	local requested=${1:-.}
	[[ -d "$requested" ]] || common::die "Directory does not exist: $requested"
	cd -- "$requested" && pwd -P
}

common::confirm() {
	local prompt=${1:-Continue?}
	local answer

	if [[ ! -t 0 ]]; then
		return 1
	fi

	read -r -p "$prompt [y/N] " answer
	[[ "$answer" =~ ^([yY]|[yY][eE][sS])$ ]]
}

common::require_command() {
	local command_name=$1
	command -v "$command_name" >/dev/null 2>&1 || common::die "Required command not found: $command_name"
}
