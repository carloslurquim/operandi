#!/usr/bin/env bash

assert::pass() {
	printf '  ok   %s\n' "$1"
}

assert::fail() {
	printf '  FAIL %s\n' "$1" >&2
	exit 1
}

assert::contains() {
	local haystack=$1
	local needle=$2
	local description=$3
	[[ "$haystack" == *"$needle"* ]] || assert::fail "$description"
	assert::pass "$description"
}

assert::not_contains() {
	local haystack=$1
	local needle=$2
	local description=$3
	[[ "$haystack" != *"$needle"* ]] || assert::fail "$description"
	assert::pass "$description"
}

assert::file_contains() {
	local file=$1
	local needle=$2
	local description=$3
	grep -Fq -- "$needle" "$file" || assert::fail "$description"
	assert::pass "$description"
}

assert::file_not_contains() {
	local file=$1
	local needle=$2
	local description=$3
	if grep -Fq -- "$needle" "$file"; then
		assert::fail "$description"
	fi
	assert::pass "$description"
}
