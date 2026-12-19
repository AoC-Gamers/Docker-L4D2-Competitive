#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
scripts=()
while IFS= read -r -d '' script; do
    [[ ! -f "$script" ]] || scripts+=("$script")
done < <(git ls-files -z --cached --others --exclude-standard -- '*.sh')
if ((${#scripts[@]})); then
    "${SHELLCHECK:-shellcheck}" --shell=bash --severity=warning -- "${scripts[@]}"
fi
