#!/bin/bash

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

"$@"
rc=$?

if (( rc != 0 )); then
    mkdir -p "$DIR/retry"

    file=$(mktemp "$DIR/retry/.tmp.XXXXXXXX") || exit 1

    printf '%q ' "$DIR/gribs_retry.sh" "$@" > "$file"
    printf '\n' >> "$file"

    chmod +x "$file"
    touch -d '+30 minutes' "$file"

    mv "$file" "$DIR/retry/$(date +%s%N)-${file##*.}"

    echo "[$(date '+%F %T')] RETRY in 30 min: $* (exit $rc)" \
        >> "$DIR/retry.log"
fi

exit "$rc"
