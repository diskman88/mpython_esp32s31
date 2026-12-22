#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")"
root=/opt/labplus
panel=${LABPLUS_PANEL:-0}
action=${1:-verify}
domain=${2:-}
verify() {
    sha256sum --quiet -c SHA256SUMS
    test -f public/wiki/index.html
    test -f public/docs/index.html
    test -s public/install/index.html
    test -s public/install/install.ps1
    test -s private/mcp/labplus.json
}
check() {
    local base="https://$domain" item
    for item in wiki/ docs/ install/ install/install.ps1 plugin/latest.json firmware/catalog.json; do
        curl -fsS --max-time 10 --resolve "$domain:443:127.0.0.1" "$base/$item" -o /dev/null || return 1
    done
    curl -fsS --max-time 10 --resolve "$domain:443:127.0.0.1" "$base/mcp" \
        -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
        --data '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' | grep 'get_programming_guide' >/dev/null
}
if [[ "$action" == verify ]]; then verify; exit; fi
[[ "$domain" =~ ^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$ ]] || { echo 'Supply a DNS hostname'; exit 1; }
if [[ "$action" == check ]]; then check; exit; fi
[[ "$action" =~ ^(install|update|rollback)$ && $EUID == 0 ]]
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
conf=/etc/nginx/conf.d/labplus.conf
unit=/etc/systemd/system/labplus.service
mkdir -p "$root/releases"
exec 9>"$root/deploy.lock"
flock -n 9
old=$(readlink "$root/current" || true)
if [[ "$action" == install ]]; then
    [[ -z "$old" && ! -e "$unit" ]]
    [[ "$panel" == 1 || ( ! -e "$conf" && -s "/etc/letsencrypt/live/$domain/fullchain.pem" ) ]]
    if curl -s --max-time 2 http://127.0.0.1:8787/ -o /dev/null; then echo 'Port 8787 is busy'; exit 1; fi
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
    cp -R public private panel-nginx.conf "$next/"
    printf '%s\n' "$panel" > "$next/panel"
    sed "s|/usr/bin/node|$node|g" labplus.service > "$next/labplus.service"
    printf '%s\n' "$domain" > "$next/domain"
    sed "s/labplus.invalid/$domain/g" nginx.conf.in > "$next/nginx.conf"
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
    systemctl daemon-reload && systemctl restart labplus || return 1
    if [[ "$panel" != 1 ]]; then systemctl reload nginx || return 1; fi
}
ready() {
    if [[ "$panel" == 1 ]]; then
        curl -fsS --max-time 5 http://127.0.0.1:8787/mcp \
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
            systemctl enable labplus
            echo "Active $next"
            if [[ "$panel" == 1 ]]; then echo 'Local MCP ready. Add include /opt/labplus/current/panel-nginx.conf; in the site server block, then run panel.sh check with the hostname.'; fi
            exit 0
        fi
        sleep 1
    done
fi
echo 'Activation failed' >&2
if [[ -n "$old" ]]; then
    activate "$old"
else
    systemctl stop labplus || true
    unlink "$root/current"
    if [[ "$panel" != 1 && -f "$conf" ]]; then unlink "$conf"; fi
    if [[ -f "$unit" ]]; then unlink "$unit"; fi
    systemctl daemon-reload
    if [[ "$panel" != 1 ]]; then nginx -t && systemctl reload nginx; fi
fi
exit 1
