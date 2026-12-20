#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Use the panel for the vhost, certificates and Nginx reloads.
set -euo pipefail
cd "$(dirname "$0")"
export LABPLUS_PANEL=1
exec bash deploy.sh "$@"
