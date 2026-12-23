#!/usr/bin/env bash
# ==============================================================================
# CLP Helper - CloudPanel CLI Tool
# Module: 資料庫中的網址與網站路徑替換（site -clone-from／-migrate、restore -from-domain 共用）
# ==============================================================================

# _wp_replace_domain <site_user> <site_root> <source_domain> <target_domain> [<source_root>]
#   以 WP-CLI 替換資料庫中的網址與網站路徑（規則參考 UpdraftPlus 的遷移，計畫 52）；任何一次失敗回傳 1
#   - 只替換網址形式：http://、https://、//、JSON 跳脫的 \/\/，各含 www. 與不含 www.；裸網域與 email 不動
#   - www.來源 一律換成不含 www 的目標；http:// 與 https:// 都換成 https://目標（clp 寫入 wp-config.php 的 WP_HOME 固定為 https，
#     clone 也要求先有 SSL）；protocol-relative 與 JSON 保留原本的寫法
#   - 來源網域取 CloudPanel 的網域與資料庫中 home／siteurl 的主機（去掉 www.，長的先換，避免短的以前綴比對到長的）
#   - 先換成佔位字串，最後再換成目標：目標以來源開頭時（example.com → example.com.tw）後面的規則不會再比對到前面的結果
#   - 網站絕對路徑（<source_root> → <site_root>）一併替換；posts.guid 不替換
_wp_replace_domain() {
  local u="$1" root="$2" src="$3" dst="$4" src_root="${5:-}" rc=0 i h url host
  local -a wpsr=(search-replace --all-tables --skip-plugins --skip-themes --precise --skip-columns=guid --report-changed-only --path="$root")

  # 來源網站的 home／siteurl（clone／migrate 時目標資料庫仍是來源的內容）。直接查資料庫：
  # wp-config.php 的 WP_HOME／WP_SITEURL（clp 已改成目標網域）會讓 wp option get 讀到常數
  local -a hosts=("${src#www.}") urls=()
  local prefix
  prefix="$(sudo -H -u "$u" wp db prefix --skip-plugins --skip-themes --path="$root" 2>/dev/null || true)"
  if [[ "$prefix" =~ ^[A-Za-z0-9_]+$ ]]; then
    mapfile -t urls < <(sudo -H -u "$u" wp db query \
      "SELECT option_value FROM ${prefix}options WHERE option_name IN ('home','siteurl') ORDER BY option_name='siteurl'" \
      --skip-column-names --skip-plugins --skip-themes --path="$root" 2>/dev/null || true)
  fi
  for url in "${urls[@]}"; do
    if [[ "$url" =~ ^https?://([^/:?#]+) ]]; then
      host="${BASH_REMATCH[1],,}"
      host="${host#www.}"
      [[ " ${hosts[*]} " == *" ${host} "* ]] || hosts+=("$host")
    fi
  done
  if [[ "${#hosts[@]}" -gt 1 ]]; then
    mapfile -t hosts < <(printf '%s\n' "${hosts[@]}" | awk '{ print length($0) "\t" $0 }' | sort -rn | cut -f2-)
  fi

  local ph="clp-replace-${RANDOM}${RANDOM}.invalid"
  local -a from=() to=()
  for h in "${hosts[@]}"; do
    for i in "www.${h}" "$h"; do
      from+=("https://${i}" "http://${i}" "//${i}" '\/\/'"${i}")
      to+=("https://${ph}" "https://${ph}" "//${ph}" '\/\/'"${ph}")
    done
  done
  for i in "${!from[@]}"; do
    sudo -H -u "$u" wp "${wpsr[@]}" "${from[$i]}" "${to[$i]}" 2>&1 || rc=1
  done
  # 最後把佔位主機換成目標；失敗時資料庫中會留下佔位字串，明確告知以便手動處理
  if ! sudo -H -u "$u" wp "${wpsr[@]}" "$ph" "$dst" 2>&1; then
    log_error "$(_t "SITE_ERR_REPLACE_PLACEHOLDER_LEFT" "$ph" "$dst" "$ph" "$dst")"
    rc=1
  fi
  _wp_replace_path "$u" "$root" "$src_root" || rc=1
  return "$rc"
}

# _wp_replace_path <site_user> <site_root> <source_root>：資料庫中的網站絕對路徑換成新路徑（外掛存的檔案路徑）；
#   路徑相同或沒有來源路徑時不做事；失敗回傳 1
#   來源路徑必須是 CloudPanel 的網站路徑（/home/<使用者>/htdocs/<網域>），避免過短的路徑（例如 /home）換掉不相關的字串
_wp_replace_path() {
  local u="$1" root="$2" src_root="${3%/}" rc=0
  [[ -n "$src_root" && "$src_root" != "$root" ]] || return 0
  [[ "$src_root" =~ ^/home/[A-Za-z0-9._-]+/htdocs/[A-Za-z0-9.-]+$ ]] || return 0
  local -a wpsr=(search-replace --all-tables --skip-plugins --skip-themes --precise --skip-columns=guid --report-changed-only --path="$root")
  sudo -H -u "$u" wp "${wpsr[@]}" "$src_root" "$root" 2>&1 || rc=1
  # JSON 跳脫的路徑（\/home\/<使用者>\/…）
  sudo -H -u "$u" wp "${wpsr[@]}" "${src_root//\//\\/}" "${root//\//\\/}" 2>&1 || rc=1
  return "$rc"
}
