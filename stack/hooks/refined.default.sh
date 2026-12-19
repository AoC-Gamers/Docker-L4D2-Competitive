#!/bin/bash
# Install the public Refined runtime without distribution-specific plugin filters.
set -euo pipefail
source "$DIR_INSTALLER_LIB/tools_stack.sh"
source "$DIR_INSTALLER_LIB/stack_component_lib.sh"

stage="$(mktemp -d "${TMPDIR:-/tmp}/refined.XXXXXXXX")"
trap 'rm -rf -- "$stage"' EXIT
stack_prepare_refined "${1:?Refined release directory required}" "$stage"

stack_remove_files_if_present "$stage/cfg/server.cfg" "$stage/cfg/autoexec.cfg"
# Manual settings belong to the operator. Only supply missing defaults.
active_cfg="${STACK_ACTIVE_GAME_ROOT:-$DIR_LEFT4DEAD2}/cfg"
for name in confogl_personalize.cfg confogl_rates.cfg sharedplugins.cfg protectedplugins.cfg; do
    if [[ -e "$active_cfg/$name" || -L "$active_cfg/$name" ]]; then
        stack_remove_files_if_present "$stage/cfg/$name"
    fi
done

stack_install_addons_tree "$stage"
stack_install_cfg_tree "$stage"
stack_install_scripts_tree "$stage"
log "Installed Refined base and competitive runtime for Linux x86"
