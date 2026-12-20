#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")"
root=/opt/labplus
action=${1:-verify}
domain=${2:-}
verify() {
    sha256sum --quiet -c SHA256SUMS
    test -f public/wiki/index.html && test -f public/docs/index.html
    test -s private/mcp/labplus.json
}
check() {
    local base="https://$domain" item
    for item in wiki/ docs/ plugin/latest.json firmware/catalog.json; do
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
[[ -x /usr/bin/node && $(/usr/bin/node -p 'Number(process.versions.node.split(".")[0]) >= 24') == true ]]
conf=/etc/nginx/conf.d/labplus.conf
unit=/etc/systemd/system/labplus.service
mkdir -p "$root/releases"
exec 9>"$root/deploy.lock"
flock -n 9
old=$(readlink "$root/current" || true)
if [[ "$action" == install ]]; then
    [[ -z "$old" && ! -e "$conf" && ! -e "$unit" && -s "/etc/letsencrypt/live/$domain/fullchain.pem" ]]
else
    [[ "$old" == "$root/releases/"* && $(cat "$old/domain") == "$domain" ]]
fi
if [[ "$action" == rollback ]]; then
    next=$(readlink "$root/previous")
    [[ "$next" == "$root/releases/"* && $(cat "$next/domain") == "$domain" ]]
else
    verify
    next=$(mktemp -d "$root/releases/release.XXXXXXXX")
    cp -R public private labplus.service "$next/"
    printf '%s\n' "$domain" > "$next/domain"
    sed "s/labplus.invalid/$domain/g" nginx.conf.in > "$next/nginx.conf"
    sed -i "s/labplus.invalid/$domain/g" "$next/public/firmware/catalog.json"
    if [[ -n "$old" ]]; then /usr/bin/node retain.mjs "$old" "$next"; fi
    chmod -R u=rwX,go=rX "$next"
fi
link_release() {
    ln -s "$1" "$root/.$2.$$" && mv -Tf "$root/.$2.$$" "$root/$2"
}
activate() {
    link_release "$1" current &&
        install -m644 "$1/labplus.service" "$unit" &&
        install -m644 "$1/nginx.conf" "$conf" &&
        nginx -t && systemctl daemon-reload && systemctl restart labplus &&
        systemctl reload nginx
}
if activate "$next"; then
    for attempt in {1..10}; do
        if check; then
            if [[ -n "$old" ]]; then link_release "$old" previous; fi
            systemctl enable labplus
            echo "Active $next"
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
    if [[ -f "$conf" ]]; then unlink "$conf"; fi
    if [[ -f "$unit" ]]; then unlink "$unit"; fi
    systemctl daemon-reload
    nginx -t && systemctl reload nginx
fi
exit 1
