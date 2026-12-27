#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")"
case ${LABPLUS_ENV:-production} in
    production) service=labplus; port=8787; other=/opt/labplus-staging ;;
    staging) service=labplus-staging; port=8788; other=/opt/labplus ;;
    *) echo "Expected LABPLUS_ENV=staging or production" >&2; exit 1 ;;
esac
root=/opt/$service
render() {
    sed -e "s|/opt/labplus/|$root/|g" -e "s/8787/$port/g" -e "s/labplus.invalid/$domain/g" "$1"
}
panel=${LABPLUS_PANEL:-0}
action=${1:-verify}
domain=${2:-}
verify() {
    sha256sum --quiet -c SHA256SUMS
    # Prevent unlisted files (including additional snapshots) from being activated.
    test -z "$(find private public ! -type f ! -type d -print -quit)"
    diff -u <(cut -c67- SHA256SUMS | grep -E '^(private|public)/' | LC_ALL=C sort) \
        <(find private public -type f | LC_ALL=C sort)
    test -f public/wiki/index.html
    test -f public/docs/index.html
    test -s public/install/index.html
    test -s public/install/install.ps1
    test -s private/mcp/labplus.json
}
check() {
    local base="https://$domain" item snapshot response
    snapshot=$(sha256sum "$root/current/private/mcp/labplus.json" | cut -d' ' -f1) || return 1
    curl -fsS --max-time 10 --resolve "$domain:443:127.0.0.1" "$base/wiki/labplus.json" |
        sha256sum | grep -q "^$snapshot " || return 1
    for item in wiki/ docs/ install/ install/install.ps1 plugin/latest.json firmware/catalog.json; do
        curl -fsS --max-time 10 --resolve "$domain:443:127.0.0.1" "$base/$item" -o /dev/null || return 1
    done
    curl -fsS --max-time 10 --resolve "$domain:443:127.0.0.1" "$base/mcp" \
        -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
        --data '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | grep 'get_programming_guide' >/dev/null || return 1
    response=$(curl -fsS --max-time 10 --resolve "$domain:443:127.0.0.1" "$base/mcp" \
        -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
        --data '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"list_boards","arguments":{}}}') || return 1
    for item in "$root"/current/public/wiki/LABPLUS_*/standard/labplus.json; do
        snapshot=$(grep -oE '"snapshotVersion":"[0-9a-f]{64}"' "$item" | cut -d'"' -f4) || return 1
        [[ -n "$snapshot" && "$response" == *"$snapshot"* ]] || return 1
    done
}
if [[ "$action" == verify ]]; then verify; exit; fi
[[ "$domain" =~ ^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$ ]] || { echo 'Supply a DNS hostname'; exit 1; }
if [[ "$action" == render ]]; then
    for f in nginx.conf.in panel-nginx.conf labplus.service; do render "$f"; done
    exit
fi
if [[ "$action" == check ]]; then check; exit; fi
[[ "$action" =~ ^(install|update|rollback|promote)$ && $EUID == 0 ]]
node=/usr/bin/node
if [[ "$panel" == 1 ]]; then
    for candidate in /www/server/nodejs/v24.*/bin/node /www/server/nodejs/24.*/bin/node /usr/bin/node /usr/local/bin/node; do
        if [[ -x "$candidate" && $("$candidate" -p 'Number(process.versions.node.split(".")[0]) >= 24') == true ]]; then
            node=$candidate
            break
        fi
    done
fi
[[ -x "$node" && $("$node" -p 'Number(process.versions.node.split(".")[0]) >= 24') == true ]] || { echo 'Install Node.js 24'; exit 1; }
conf=/etc/nginx/conf.d/$service.conf
unit=/etc/systemd/system/$service.service
mkdir -p "$root/releases"
# Serialize both environments when checking the other vhost and promoting.
exec 9>/run/lock/labplus-deploy.lock
flock -n 9
old=$(readlink "$root/current" || true)
if [[ -e "$other/current/domain" && $(cat "$other/current/domain") == "$domain" ]]; then
    echo "Production and staging require different hostnames" >&2
    exit 1
fi
if [[ "$action" == promote ]]; then
    [[ "$service" == labplus && -n ${3:-} && -f "$other/current/release-id" ]]
    verify
    "$node" approval.mjs . "$3" "$other/current/release-id"
    LABPLUS_ENV=staging bash deploy.sh check "$(cat "$other/current/domain")"
    if [[ -n "$old" ]]; then action=update; else action=install; fi
fi
if [[ "$action" == install ]]; then
    [[ -z "$old" && ! -e "$unit" ]]
    [[ "$panel" == 1 || ( ! -e "$conf" && -s "/etc/letsencrypt/live/$domain/fullchain.pem" ) ]]
    if curl -s --max-time 2 http://127.0.0.1:$port/ -o /dev/null; then echo "Port $port is busy"; exit 1; fi
else
    [[ "$old" == "$root/releases/"* && $(cat "$old/domain") == "$domain" ]]
    [[ $(cat "$old/panel") == "$panel" ]]
fi
if [[ "$action" == rollback ]]; then
    next=$(readlink "$root/previous")
    [[ "$next" == "$root/releases/"* && $(cat "$next/domain") == "$domain" ]]
else
    verify
    next=$(mktemp -d "$root/releases/release.XXXXXXXX")
    cp -R public private "$next/"
    sha256sum SHA256SUMS | cut -d' ' -f1 > "$next/release-id"
    render panel-nginx.conf > "$next/panel-nginx.conf"
    printf '%s\n' "$panel" > "$next/panel"
    render labplus.service | sed "s|/usr/bin/node|$node|g" > "$next/labplus.service"
    printf '%s\n' "$domain" > "$next/domain"
    render nginx.conf.in > "$next/nginx.conf"
    sed -i "s/labplus.invalid/$domain/g" "$next/public/firmware/catalog.json"
    if [[ -f "$next/public/assets/catalog.json" ]]; then
        sed -i "s/labplus.invalid/$domain/g" "$next/public/assets/catalog.json"
    fi
    if [[ -n "$old" ]]; then "$node" retain.mjs "$old" "$next"; fi
    chmod -R u=rwX,go=rX "$next"
fi
link_release() {
    ln -s "$1" "$root/.$2.$$" && mv -Tf "$root/.$2.$$" "$root/$2"
}
activate() {
    link_release "$1" current || return 1
    install -m644 "$1/labplus.service" "$unit" || return 1
    if [[ "$panel" != 1 ]]; then
        install -m644 "$1/nginx.conf" "$conf" && nginx -t || return 1
    fi
    systemctl daemon-reload && systemctl restart "$service" || return 1
    if [[ "$panel" != 1 ]]; then systemctl reload nginx || return 1; fi
}
ready() {
    if [[ "$panel" == 1 ]]; then
        curl -fsS --max-time 5 http://127.0.0.1:$port/mcp \
            -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
            --data '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | grep 'get_programming_guide' >/dev/null
    else
        check
    fi
}
if activate "$next"; then
    for attempt in {1..10}; do
        if ready; then
            if [[ -n "$old" ]]; then link_release "$old" previous; fi
            systemctl enable "$service"
            echo "Active $next"
            if [[ "$panel" == 1 ]]; then echo "Local MCP ready. Include $root/current/panel-nginx.conf in the HTTPS server block, then run LABPLUS_ENV=${LABPLUS_ENV:-production} bash panel.sh check $domain."; fi
            exit 0
        fi
        sleep 1
    done
fi
echo 'Activation failed' >&2
if [[ -n "$old" ]]; then
    activate "$old"
else
    systemctl stop "$service" || true
    unlink "$root/current"
    if [[ "$panel" != 1 && -f "$conf" ]]; then unlink "$conf"; fi
    if [[ -f "$unit" ]]; then unlink "$unit"; fi
    systemctl daemon-reload
    if [[ "$panel" != 1 ]]; then nginx -t && systemctl reload nginx; fi
fi
exit 1
