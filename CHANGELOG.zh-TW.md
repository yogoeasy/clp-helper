# 更新紀錄

[English](CHANGELOG.md) | **繁體中文**

CLP Helper 各版本的變更，新的在前。更新方式是重新執行安裝指令（見[安裝說明](README.zh-TW.md#三安裝與快速開始-quick-start)），完成後用 `clp -v` 確認版本。

一次跨越多個版本時，請把中間每一版的「更新後要做的事」和「行為變更」都看過。

## 1.6.2 — 2026-12-25

**更新後要做的事**

- 沒有 `/var/log/auth.log` 的主機（Debian 12、13，以及其他沒有 rsyslog 的系統），以前用 clp 設定的 Fail2ban 其實沒有在執行。請用 `systemctl is-active fail2ban` 檢查，不是 `active` 的話，更新後執行 `clp server -harden`。這個指令也會套用其他安全設定，可以先加 `-dry-run` 查看內容。

**修正**

- 沒有 `auth.log` 時，Fail2ban 改讀 systemd 日誌。以前它一啟動就停止，clp 卻顯示成功。`jail.local` 中自訂的紀錄來源不會被更動。
- 重新啟動 Fail2ban 後，會確認它持續執行。
- 設定 Fail2ban、自動安全更新、SMTP 和 CloudPanel 前置套件時，套件安裝失敗會報錯並停止。
- Debian 13：內建的資料庫引擎清單加入 MySQL 8.0。

**行為變更**

- 使用 `-y` 時，缺少 rclone 或 WP-CLI 會直接安裝，不再詢問。

## 1.6.1 — 2026-12-24

**修正**

- `clp site -vhost=status|diff|update` 能辨識 CloudPanel 的 www 轉址區塊，主網域網站不會再一律顯示為「已自訂」。
- 還原 archive 備份時，保留網站根目錄、`wp-content` 和 `uploads` 的權限。
- 備份和還原在中斷或發生錯誤時，會清除暫存目錄。
- `clp site -ssl=on` 先確認有可用的 Cloudflare token，才安裝 certbot。
- 還原匯入失敗時顯示真正的原因；錯誤訊息不再顯示 SQL 片段或重複的資料值。
- `clp config` 一律完整遮蔽機密值。

## 1.6.0 — 2026-12-23

**行為變更**

- `clp restore` 會拒絕其他網域的資料庫備份。

**新增**

- `clp restore <網域> -file=<備份檔> -from-domain=<來源網域>`：匯入其他網域的資料庫備份，並替換網址。

## 1.5.2 — 2026-12-23

**修正**

- `wp-content/uploads` 第一層的項目很多時，compact、archive 備份和 archive 還原不再出現「Argument list too long」而失敗。

## 1.5.1 — 2026-12-22

**新增**

- `clp httpauth <網域> -exclude=<路徑開頭>[,<路徑開頭>...]`：指定不需要密碼的路徑，例如使用 WordPress 應用程式密碼的端點。`-exclude=none` 清除清單。需要先啟用 nginx hooks。

## 1.5.0 — 2026-12-21

**新增**

- `clp site <網域> -varnish=on|off`：開關網站的 Varnish 快取，並保留 vhost 的其他修改。`clp site -varnish=off -all` 可關閉所有網站的 Varnish。

**行為變更**

- `clp httpauth -wp-admin` 不再擋住 `/wp-admin/admin-ajax.php`。

## 1.4.1 — 2026-11-22

**安全性**

- 不再顯示密碼和 token，包括新 WordPress 網站的管理員密碼，以及參數錯誤訊息中的值。

**修正**

- `-nginx-hooks=on` 略過網站時，會說明原因和所在行號。

## 1.4.0 — 2026-11-19

**行為變更**

- `clp restore` 不再先建立快照，失敗時也不會自動復原。還原前請先執行 `clp backup <網域> -type=full`。`-no-snapshot` 仍可使用，但沒有作用。
- 還原、刪除網站和取代網站時，會提醒先做完整備份。

**新增**

- 有多個 Cloudflare token 檔案時，複製網站、建立網站和 `-ssl` 可以選擇要用哪一個。

**修正**

- nginx hooks 只略過 CloudPanel 的 www 轉址區塊，不再略過整個網站。

## 1.3.9 — 2026-11-13

**行為變更**

- 取代既有網站前會先詢問。在沒有終端機的環境使用 `-force-replace` 時，必須加上 `-y`。

**修正**

- 刪除或取代網站時，會等到舊的網站使用者和家目錄真的移除後才繼續。

## 1.3.8 — 2026-11-11

**修正**

- `clp site -migrate` 在刪除或建立任何東西之前先檢查磁碟空間，並先把檔案收到只有 root 能存取的暫存目錄。
- 傳輸途中消失的檔案只會顯示警告。
- 目標網域和 SSH 主機名稱相同時，不再被忽略。

## 1.3.7 — 2026-11-11

**新增**

- `clp site -migrate` 找不到符合網域的 Cloudflare token 時，可以從清單選擇。使用 `-y` 或沒有終端機時，請加上 `-api=<名稱>`。

**修正**

- `clp server install` 可以在 Debian 13 上執行。

## 1.3.6 — 2026-10-28

**修正**

- 還原時找不到指定類型的備份，會說明缺少哪一種，並列出現有的類型。

## 1.3.5 — 2026-10-27

**新增**

- `clp restore <網域> -file=a,b,c`：一次還原 db、compact 和 archive 備份。

## 1.3.4 — 2026-10-27

**新增**

- `php-max-children=auto`：依主機記憶體設定 `pm.max_children`。

**修正**

- 主機上裝有另一個 `sshd` 時，不再誤報「密碼登入仍啟用」。

## 1.3.3 — 2026-10-27

**修正**

- `clp site -ssl=off` 也會在 CloudPanel 中把自簽憑證設為使用中。

## 1.3.2 — 2026-10-26

**更新後要做的事**

- `clp httpauth` 開始需要 nginx hooks。請執行 `clp server -nginx-hooks=on` 啟用，既有的防護會移到 hook 檔案中。

**新增**

- `clp server -nginx-hooks=on|off|status`：hook 檔案中的設定，在 CloudPanel 儲存 vhost 後仍會保留。

**安全性**

- 在 CloudPanel 封鎖的 IP，即使列在白名單或輸入正確密碼，仍然會被擋下。
- 匯入 SQL 時，阻擋其中的 MySQL 用戶端指令。

**行為變更**

- 網站已啟用 CloudPanel 內建的 Basic Auth 時，`clp httpauth` 會拒絕執行。

## 1.3.1 — 2026-10-26

**行為變更**

- 複製和搬移網站時，只用新網站的資料庫帳號匯入；加上 `-db-root` 才會使用 MySQL root。

**修正**

- 顯示遠端網站的名稱前，先移除其中的控制字元。

## 1.3.0 — 2026-10-25

**安全性**

- root 不再以路徑直接寫入、變更擁有者或刪除網站家目錄中的檔案。
- 備份檔只有 root 可以讀取。
- 資料庫密碼改用環境變數傳給輔助程式，不再出現在命令列。

**行為變更**

- 在提示中按 Ctrl-D 視為取消。更多需要確認的指令，在沒有終端機也沒有 `-y` 時會報錯並停止。
- `-cf-waf -token=` 只接受憑證檔案的路徑。
- `clp site -list=ssl` 只列出使用受信任憑證的網站；自簽憑證改列在 `-list=nossl`。
- `clp server -dns=` 只接受 `auto`、`google` 或 `cloudflare`。
- `install.sh` 遇到不認得的參數會停止。

**修正**

- 憑證、DNS 和 Cloudflare 設定變更失敗時，不再顯示成功。

## 1.2.0 — 2026-10-25

**安全性**

- 無法再用偽造的 `X-Real-IP` 標頭繞過 httpauth 白名單。
- 還原時以網站使用者的身分寫入檔案，而且不跟隨符號連結。

**行為變更**

- 沒有終端機也沒有 `-y` 時，指令會報錯並停止，不再直接使用預設值。
- `-y` 不再把 Cloudflare 的「僅 DNS」記錄改成 Proxy；需要時請加上 `-proxy=on`。
- `clp site -migrate` 只有加上 `-force-replace` 才會取代既有網站。
- 備份和還原只有加上 `-db-root` 才會使用 MySQL root。
- 還原會拒絕其他網域的壓縮檔，請改用 `clp site -clone-from` 或 `-migrate`。
- `clp httpauth -add` 改為詢問帳號和密碼，不再接受 `-add=user,pass`、`-pass=` 和 `-user=`。
- `clp site -new` 沒有預設的管理員信箱；沒有終端機時必須加上 `-email=`。

**新增**

- `clp site -vhost=status|diff|update`：比對網站的 vhost 和 CloudPanel 目前的範本，並可更新。

## 1.1.1 — 2026-10-23

**新增**

- `clp site -varnish=status` 能找出繞過 Varnish 的網站；`-check` 輸出結果供監控腳本使用。

## 1.1.0 — 2026-10-23

**行為變更**

- 你的設定改放在 `/etc/clp/clp.local`，不會被覆寫。`/etc/clp/clp.conf` 存放預設值，每次安裝都會更新。舊版的設定會自動移過去。
- `pm.max_children` 的預設值由 35 改為 15。更新時不會變更既有的 PHP-FPM 設定。

**新增**

- `clp config -list` 顯示每個設定值和來源；`-unset` 恢復預設值。
- 新增備份目錄、類型、目的地和保留天數的設定。

## 更早的版本

1.0.0（2026-10-13）是第一個公開版本。1.0.x 的變更請看 [commit 紀錄](https://github.com/yogoeasy/clp-helper/commits/main)。
