# CLP Helper — WordPress Management CLI for CloudPanel

> **Language / 語言切換**: **English** | [繁體中文 (Traditional Chinese)](README.zh-TW.md)
> 
> 💡 *歡迎使用繁體中文！若您習慣閱讀繁體中文，請點擊上方連結查閱完整手冊。Issues 與 Discussions 亦歡迎使用中文交流。*

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![OS: Ubuntu 22.04 / 24.04 / 26.04, Debian 13](https://img.shields.io/badge/OS-Ubuntu%2022.04%20%7C%2024.04%20%7C%2026.04%20LTS%20%7C%20Debian%2013-orange.svg)](https://ubuntu.com/)
[![Platform: CloudPanel v2](https://img.shields.io/badge/Platform-CloudPanel%20v2-blue.svg)](https://www.cloudpanel.io/)
[![Shell: Bash 5+](https://img.shields.io/badge/Shell-Bash%205%2B-green.svg)](https://www.gnu.org/software/bash/)

**CLP Helper** is a command-line toolkit for managing **WordPress sites** on **CloudPanel v2** servers. It focuses on the day-to-day work of running WordPress: creating sites, SSL, backups and restores, cloning and cross-server migration, access protection, and PHP-FPM tuning. It also includes one-click deployment and security hardening for fresh VPS instances.

**CLP Helper (`clp`)** bridges the gap between CloudPanel's web GUI and underlying Linux operational automation, bringing scriptable workflows, dual-track Let's Encrypt automation (HTTP-01 & Cloudflare DNS-01), cross-server migration that never writes to the source server, and multi-cloud remote backup integration to terminal users.

> **Disclaimer:** CLP Helper is an independent, community-developed project. It is not affiliated with, endorsed by, or sponsored by CloudPanel or MGT Commerce GmbH. "CloudPanel" is used only to describe compatibility. The `clp` command is separate from CloudPanel's official `clpctl`.

---

## Table of Contents

- [1. Key Features](#1-key-features)
- [2. System Requirements & Compatibility](#2-system-requirements--compatibility)
- [3. Installation & Quick Start](#3-installation--quick-start)
- [4. Command Architecture](#4-command-architecture)
- [5. Language & Internationalization (i18n)](#5-language--internationalization-i18n)
- [6. Modules Reference](#6-modules-reference)
  - [1. Site Management (`clp site`)](#1-site-management-clp-site)
  - [2. Server Operations & Hardening (`clp server`)](#2-server-operations--hardening-clp-server)
  - [3. Backup Module (`clp backup`)](#3-backup-module-clp-backup)
  - [4. Restore Module (`clp restore`)](#4-restore-module-clp-restore)
  - [5. HTTP Basic Authentication (`clp httpauth`)](#5-http-basic-authentication-clp-httpauth)
  - [6. PHP-FPM Pool Tuning (`clp php-pm`)](#6-php-fpm-pool-tuning-clp-php-pm)
  - [7. Global Configuration Management (`clp config`)](#7-global-configuration-management-clp-config)
- [7. Crontab Best Practices](#7-crontab-best-practices)
- [8. Security Architecture](#8-security-architecture)
- [9. Directory Structure](#9-directory-structure)
- [10. License](#10-license)

---

## 1. Key Features

- ⚡ **Full Lifecycle WordPress Management**: One-click provisioning of sites, MySQL databases, and WordPress core, with automatic caching plugin setup, Nginx reload, and SSL configuration.
- 🔒 **Dual-Track Let's Encrypt SSL**: Supports both CloudPanel native HTTP-01 challenge and Cloudflare DNS-01 API automated challenge, with dedicated Certbot virtualenv deployment and automated weekly renewal crontab.
- 🔄 **Same-Host Site Cloning (Staging / Clone)**: Rapidly duplicate existing sites to new domains with automatic Path Sanitization, Wordfence WAF file re-pointing, Redis cache key salt isolation, `wp search-replace`, and `robots.txt` corrections.
- 🚀 **Zero-Write Cross-Server Migration**:
  - Source server is **100% read-only**; no temporary files or modifications are ever created on the source.
  - Three-tier site detection (SQLite DB ➔ Nginx configuration ➔ Physical directory).
  - Pre-flight validation checks for active admin sessions and 10-minute post edit locks (`_edit_lock`) to prevent overwriting in-progress drafts.
  - Database transfer via compressed SSH stream directly to target, verified before import; zero writes to source host.
  - Supports single-site migration and batch unattended migration of all sites (`-all`).
- 🛡️ **Server Operations & 17-Module One-Click Installer**:
  - **System Dashboard**: Real-time 3-area audit covering system overview, running services, and security metrics.
  - **Fresh VPS Installer**: Dynamically matches official compatible database engines (MySQL 8.4 LTS, MariaDB 11.4 LTS, etc.) with 17 core modules selectable via an interactive switchboard.
  - **Anti-Lockout Security Hardening**: SSH dual-key validation, password authentication disabling, UFW firewall rules, Fail2ban brute-force defense, systemd journal size capping (500M), and kernel sysctl tuning.
- 📦 **Flexible Backup & Cloud Sync**: 4 backup formats (`db`, `compact`, `archive` for past years' uploads, `full`) natively integrated with `rclone` supporting Google Drive, Backblaze B2, Cloudflare R2, and AWS S3, complete with precision expired backup cleanup (`-expire`).
- 🔐 **HTTP Basic Authentication & IP Whitelisting**: Protect WordPress admin dashboard (`/wp-admin/` and `wp-login.php`), entire site, or custom subdirectories, with CIDR IP whitelisting for password-free bypass.
- ⚙️ **Dynamic PHP-FPM Pool Tuning**: Automatically detects active PHP versions per site, adapts pool configuration parameters, and performs syntax tests with instant rollback safeguards.
- 💡 **Smart Typo Suggestion**: Automatically identifies mistyped domain names using Levenshtein distance and suggests closest matching existing sites.

---

## 2. System Requirements & Compatibility

| Item | Requirement |
| :--- | :--- |
| **Operating System** | Ubuntu 22.04 LTS / Ubuntu 24.04 LTS / Ubuntu 26.04 LTS (Standard and Minimal images; tested)<br>Debian 13 (tested with MariaDB 11.8)<br>Debian 11 / Debian 12 (expected to work, but not tested) |
| **Control Panel** | CloudPanel v2 |
| **Permissions** | `root` user privilege (`sudo`) |
| **Environment** | Bash 5.0+, `curl`, `rsync`, `tar`, `gzip` (installer auto-installs missing packages) |

End-to-end testing has been done on Ubuntu 22.04, 24.04, and 26.04, and on Debian 13 with MariaDB 11.8 (other database engines have not been tested there). On Debian 13, the `dns` module of `clp server install` is skipped because systemd-resolved is not installed by default. Debian 11 and 12 are supported by CloudPanel and CLP Helper does not block them, but they have not been tested. Please report any issues.

> [!NOTE]
> **Ubuntu 22.04**: CloudPanel's Nginx package for 22.04 (1.21.x) has no `/etc/nginx/global_settings`, and its site vhosts do not include one, so the `nginx_security` rules (blocking `.user.ini` and `debug.log`) are skipped there by `clp server install` and `clp server -harden`. Everything else works. Use Ubuntu 24.04 or 26.04 if you need these rules.

---

## 3. Installation & Quick Start

### 1. Download & Install

Run one of the following on your CloudPanel server as root. All three methods give the same result.

**Option 1: One-line install (recommended)**

The installer script is saved to a file first, so you can inspect it before running it:

Using curl:

```bash
curl -fsSL https://raw.githubusercontent.com/yogoeasy/clp-helper/main/get.sh -o clp-get.sh && sudo bash clp-get.sh
```

Or using wget:

```bash
wget -qO clp-get.sh https://raw.githubusercontent.com/yogoeasy/clp-helper/main/get.sh && sudo bash clp-get.sh
```

`get.sh` downloads the latest version from GitHub into a temporary directory, runs `install.sh`, and removes the temporary files when it finishes.

**Option 2: Download the archive**

Using curl:

```bash
curl -fsSL https://github.com/yogoeasy/clp-helper/archive/refs/heads/main.tar.gz | tar xz && sudo bash clp-helper-main/install.sh
```

Or using wget:

```bash
wget -qO- https://github.com/yogoeasy/clp-helper/archive/refs/heads/main.tar.gz | tar xz && sudo bash clp-helper-main/install.sh
```

You can delete the extracted `clp-helper-main` directory after installation.

**Option 3: git clone**

```bash
git clone https://github.com/yogoeasy/clp-helper.git && sudo bash clp-helper/install.sh
```

You can delete the `clp-helper` directory after installation.

**Source directory check**: the installer runs and installs the source files as root, so it stops if another account could modify or replace them. The source directory and every directory above it, as well as every installed file, must be owned by root or by the user running `sudo`; they must not be writable by other users (root-owned sticky directories such as `/tmp` are fine), may be group-writable only for the owner's own private group, and must not include symlinks. All three methods above pass; do not extract or clone into another account's directory (for example a CloudPanel site user's home) and install from there.

**Interface language**: append `--lang=en_US` (or `--lang=zh_TW`) to any of the commands above, e.g. `sudo bash clp-get.sh --lang=zh_TW`.

The installer will automatically:
- Install the program to `/usr/local/lib/clp-helper/` (legacy installations at `/home/clp/clp/` are migrated automatically).
- Create the command link `/usr/local/bin/clp`, so `clp` can be run from any directory.
- Set file ownership and permissions, and create the `/var/log/clp` log directory.

**Updating**: run any of the installation methods again. Your settings (`/etc/clp/*.local`), backups (`/root/clpBackup/`) and site data are not affected; settings left by an older version are migrated (see [Global Configuration Management](#7-global-configuration-management-clp-config)). See the [Changelog](CHANGELOG.md) for what changed and what to do after updating.

### 2. Verify Installation

In any terminal window:

Check version information:

```bash
clp -v
```

Output example:`CLP Helper v1.6.2 (build 2026-12-25 14:35:59)`

Display global help menu:

```bash
clp --help
```

### 3. Uninstallation

To completely remove CLP Helper from your system:

```bash
sudo bash /usr/local/lib/clp-helper/install.sh --uninstall
```

---

## 4. Command Architecture

CLP Helper follows a unified, intuitive command syntax:

```bash
sudo clp <module> [target_domain] [options...]
```

> [!NOTE]
> Options that take a value must use the `-option=value` format (e.g. `-type=full`, `-to=google`, `-cf-waf=off`). Space-separated option values or extra unrecognized positional arguments will be rejected with an error and a syntax hint to prevent accidental misconfigurations.

### Core Modules Quick Overview

| Module | Description | Common Commands |
| :--- | :--- | :--- |
| **`site`** | WordPress Site Management | `-new`, `-list`, `-on`, `-off`, `-ssl`, `-cf-waf`, `-cf-only`, `-varnish`, `-clone-from`, `-migrate`, `delete` |
| **`server`** | Server Operations & Hardening | `(no args)`, `install`, `-harden`, `-ufw`, `-ssh`, `-fail2ban`, `-clean` |
| **`backup`** | Site & Database Backup | `-type={db\|full\|compact\|archive}`, `-to={local\|<remote>}`, `-expire=<Nd>` |
| **`restore`** | Site & Database Restore | `[-file=<name>[,...]]`, `-type={db\|full\|compact\|archive}`, `-to={local\|<remote>}`, `-from-domain=<domain>` |
| **`httpauth`** | HTTP Authentication & Whitelisting | `-add`, `-delete`, `-list`, `-wp-admin`, `-path`, `-exclude`, `-whitelist` |
| **`php-pm`** | PHP-FPM Pool Optimization | `<domain>`, `-all`, `-status`, `-fix`, `-max-children=`, `-idle-timeout=`, `-max-requests=` |
| **`config`** | Global Preferences & Credentials | `-set <key>=<val>`, `-get <key>`, `-list`, `-unset <key>` |

### Global Options

| Option | Description | Example |
| :--- | :--- | :--- |
| `--lang=<lang>` | Specify interface language (`en_US`, `zh_TW`) | `sudo clp --lang=zh_TW --help` |
| `-h`, `--help` | Display help menu (global or module-specific) | `sudo clp --help` |
| `-v`, `-V`, `--version` | Display version and build information | `clp -v` |

---

## 5. Language & Internationalization (i18n)

CLP Helper features a built-in internationalization (i18n) engine adhering to the **WordPress and GNU gettext language code standard** (`ISO-639` language code + `ISO-3166` country code), natively supporting **English (`en_US`)** and **Taiwan Traditional Chinese (`zh_TW`)**.

### Language Detection Cascade

The interface language is dynamically resolved in the following priority order:
1. **Command-Line Flag** (`--lang=...` or `-lang=...`): Highest priority, applies to the current command invocation (e.g. `--lang=en_US` or `--lang=zh_TW`; legacy `--lang=en` automatically maps to `en_US`).
2. **Environment Variable** (`CLP_LANG`): Session-wide or persistent override in shell profiles.
3. **Global Configuration** (`clp config -set lang=...`, stored in `/etc/clp/clp.local`): Persistent system-wide setting across all users and sessions. The shipped default is `lang=auto`, which means "follow the system locale" (step 4).
4. **System Environment Locale** (`LC_ALL`, `LC_MESSAGES`, `LANG`):
   - Locales such as `zh_TW`, `zh_HK`, `zh_MO`, and `zh_Hant` automatically map to Taiwan Traditional Chinese (`zh_TW`).
   - All other system locales (e.g. `en_US`, `en_GB`, `C`, `POSIX`) default to English (`en_US`).
5. **Fallback Default**: English (`en_US`) serves as the universal fallback for international server environments.

### Usage & Examples

#### 1. Runtime Override via Command-Line Flag
Pass `--lang=zh_TW` or `--lang=en_US` directly to any command:

Display help menu in Traditional Chinese:

```bash
sudo clp --lang=zh_TW --help
```

Display help menu in English:

```bash
sudo clp --lang=en_US --help
```

Check version in Traditional Chinese:

```bash
clp --lang=zh_TW -v
```

Check version in English:

```bash
clp --lang=en_US -v
```

Run module commands with language flag:

```bash
sudo clp --lang=zh_TW site -list
```

```bash
sudo clp --lang=en_US site example.com -new
```

```bash
sudo clp --lang=zh_TW server
```

#### 2. Persistent Override via Environment Variable
Set `CLP_LANG` in your current terminal session or persist it in `~/.bashrc` / `/etc/environment`:

Switch current terminal session to Traditional Chinese:

```bash
export CLP_LANG="zh_TW"
```

```bash
clp -v
```

```bash
sudo clp --help
```

Switch current terminal session to English:

```bash
export CLP_LANG="en_US"
```

```bash
clp -v
```

```bash
sudo clp --help
```

#### 3. Persistent Configuration via `clp config`
You can permanently configure your preferred system-wide default language using `clp config` without needing to export environment variables on every login:

Set system-wide default language to Traditional Chinese:

```bash
sudo clp config -set lang=zh_TW
```

Set system-wide default language to English:

```bash
sudo clp config -set lang=en_US
```

Query the currently configured default language:

```bash
clp config -get lang
```

Remove language configuration (reverts to system locale auto-detection):

```bash
sudo clp config -unset lang
```

#### 4. Installer Language Selection (`install.sh`)
The installer also fully respects the i18n cascade and runtime language flags:

Run installer in Traditional Chinese:

```bash
sudo bash install.sh --lang=zh_TW
```

Run installer in English (default on international servers):

```bash
sudo bash install.sh --lang=en_US
```

Display installer help menu:

```bash
bash install.sh --help
```

```bash
bash install.sh --lang=zh_TW --help
```

Uninstall with specified language:

```bash
sudo bash /usr/local/lib/clp-helper/install.sh --uninstall --lang=en_US
```

---

## 6. Modules Reference

### 1. Site Management (`clp site`)

#### ① Site Listing (`clp site -list`)

List all sites in a table:

```bash
sudo clp site -list
```

**Filter by state or SSL**

Only enabled sites:

```bash
sudo clp site -list=enabled
```

Only paused sites:

```bash
sudo clp site -list=disabled
```

Only sites with a trusted certificate (for example Let's Encrypt; CloudPanel's self-signed fallback does not count, and `-list=nossl` lists those sites):

```bash
sudo clp site -list=ssl
```

Raw mode for scripts (-raw), one domain name per line:

```bash
sudo clp site -list=enabled -raw
```

#### ② Create New WordPress Site (`clp site <domain> -new`)

Interactive creation (prompts for site user, PHP version, SSL mode, admin credentials):

```bash
sudo clp site example.com -new
```

One-line creation using CloudPanel native HTTP-01 challenge:

```bash
sudo clp site example.com -new -http -php=8.4 -user=myuser
```

One-line creation using Cloudflare DNS-01 API challenge:

```bash
sudo clp site example.com -new -dns -php=8.4
```

Create site skipping SSL setup:

```bash
sudo clp site example.com -new -ssl=off
```

Overwrite existing site of the same name:

```bash
sudo clp site example.com -new -force-replace
```

> [!TIP]
> When running `-new`, pressing `Enter` to leave administrator credentials blank automatically applies defaults (Username defaults to `wpadmin`, a strong password is auto-generated and saved to `/root/.clp/<domain>-wp-admin.txt`, and the administrator email is taken from `-email=` or asked for — even with `-y` — in a terminal; without a terminal, `-email=` is required).

#### ③ SSL Certificate Management (`clp site <domain> -ssl`)

Issue Cloudflare DNS-01 SSL (auto cron renewal & verification):

```bash
sudo clp site example.com -ssl=on -dns
```

```bash
sudo clp site example.com -dns
```

Use specific Cloudflare API credentials file:

```bash
sudo clp site example.com -ssl=on -dns -api=my-cloudflare.ini
```

Without `-api`, the token file is picked by name (`example.com.ini`, or a file named after a parent domain). When no file name matches and several are available, an interactive run lists them so you can pick one; this also applies to `-new`, `-clone` and `-migrate`. With `-y` or without a terminal, add `-api=<name>` instead, otherwise it falls back to HTTP-01 (which fails while the domain is proxied through Cloudflare with SSL mode Full (strict), or does not point to this server yet). certbot and its renewal cron job are installed only once a usable Cloudflare token is found: a wrong `-api=` or an HTTP-01 fallback installs neither.

Issue CloudPanel native HTTP-01 SSL (domain pointing to server IP):

```bash
sudo clp site example.com -ssl=on -http
```

Remove and disable SSL certificate:

```bash
sudo clp site example.com -ssl=off
```

The site goes back to the self-signed certificate CloudPanel created with it (read from the CloudPanel database; a new one is generated only if it is missing). Let's Encrypt files under `/etc/letsencrypt` are not touched. The self-signed certificate also becomes the active one in CloudPanel (as installing it on the site's SSL/TLS page does), so CloudPanel no longer renews and reinstalls a Let's Encrypt certificate issued with `-http`; if clp cannot use this CloudPanel version's code, it tells you to switch it on that page yourself. The vhost is not changed (it always uses `/etc/nginx/ssl-certificates/<domain>.crt`/`.key`), so HTTPS still answers, with a browser warning for the self-signed certificate (through Cloudflare: works with SSL mode Full, fails with Full (strict)). certbot's own renewal of a `-dns` certificate is not removed.

> **Cloudflare credentials for renewal**: when the token comes from `clp.local`, an environment variable or a plain token file, `-dns` writes it to `/root/.clp/cf-certbot/<domain>.ini` (root only, 600), because certbot reads that file again on every renewal. After you rotate the token, run `-ssl=on -dns` again for each such site (or edit that file); deleting a site does not remove it.

#### ④ Clone / Duplicate Site on Same Host (`clp site -clone-from`)

Basic clone (target site is automatically created if absent):

```bash
sudo clp site -clone-from=example.com new-example.com
```

Overwrite existing target site:

```bash
sudo clp site -clone-from=example.com new-example.com -force-replace
```

With `-force-replace`, clp first shows what will be deleted (site user, number of files and size, database) and asks for confirmation before exporting the source database; `-y` confirms in advance, and without a terminal `-y` is required. The existing site is deleted only after every check passes and the source database has been exported (user name, PHP version, export), and the new site is created only after the old site user and its home directory are really gone (see deleting a site above); the new site keeps the old site user name. clp does not back up the site first and does not restore it if a later step fails, so run `clp backup <domain> -type=full` beforehand if you need it. Only `-force-replace` replaces a site; `-force` does not. The same applies to `-migrate` (the confirmation comes before the database download) and to `-new -force-replace` (shown in the build plan).

Customize user and PHP version for target site:

```bash
sudo clp site -clone-from=example.com new-example.com -user=newuser -php=8.4
```

- **Automation Highlights**:
  - SSL validation executed first with Fail-Fast abort to prevent wasted transfer time.
  - Automatically detects and updates Wordfence WAF paths, neutralizing missing paths to avoid PHP 500 errors.
  - Automatically injects unique random salt (`WP_CACHE_KEY_SALT`) for Redis cache to prevent cross-site cache poisoning.
  - WP-CLI deep URL replacement and automatic correction of Sitemap URLs in `robots.txt`. Only URLs are replaced (`https://`, `http://`, `//` and the JSON-escaped `https:\/\/` used by Elementor, with or without `www.`); `www.` URLs become the new domain without `www.`, and `http://` URLs become `https://`. E-mail addresses, plain-text domain names and post GUIDs are not changed. The site's absolute path in the database (for example plugin settings) is replaced as well; for a same-domain migration only the path is replaced.
  - Known limits: a URL of another domain that starts with the source domain (for example `https://example.com.tw` when cloning `example.com`) is also changed; URL-encoded links (`https%3A%2F%2F…`) and URLs written in a different letter case are not changed. It runs `wp search-replace` about ten times; most runs find nothing, and on a 392 MB test database it took about 15% longer than before.
  - Files are read as the source site user and written as the new site user, so the copy contains only what the source site user can read. A source directory that is a symbolic link or not owned by its site user, a file the source site user cannot read, or a copy without `wp-config.php` stops the clone and removes the new site and database.
  - Access protection is not copied automatically. If the source site has `clp httpauth` protection, an IP whitelist or Cloudflare-only, the clone lists the matching commands and asks whether to apply them to the new site (default: no; with `-y` they are only listed). Applying them also copies the basic auth accounts.

#### ⑤ Zero-Write Cross-Server Migration (`clp site -migrate`)

Same domain migration (keeps domain; URLs are not replaced, only the site path):

```bash
sudo clp site -migrate=remote-vps -from=example.com
```

Cross-domain migration (automatically executes DB search-replace):

```bash
sudo clp site -migrate=remote-vps -from=example.com new-site.com
```

Migrate all sites from remote server to local:

```bash
sudo clp site -migrate=remote-vps -all
```

Only WordPress (PHP) sites are migrated; other site types on the remote host are listed as skipped. For a replacement, the remote database is downloaded and verified before the local site is deleted.

Batch migrate with domain exclusions:

```bash
sudo clp site -migrate=remote-vps -all -exclude="test.,dev.,staging." -force-replace
```

- **Safety Highlights**:
  - **Read-Only on Remote**: Database is transferred via compressed SSH stream to the target host and verified before import; zero files written to source server.
  - **Edit-Lock Detection**: Automatically detects active post editing locks (`_edit_lock`) within the last 10 minutes to prevent overwriting unsaved work.
  - **SSH Agent Integration**: Detects key passphrases and loads them into `ssh-agent` for seamless passwordless streaming.
  - **Site-user read on the remote**: the remote side of the file transfer runs as the remote site user (`sudo -u`), so the remote host needs `sudo`. The site directory must not be a symbolic link and must be owned by that user. Device files, FIFOs and sockets are not copied.
  - **Staged file transfer**: files are received into a root-only staging directory under `/home` (on the same file system as the site) and moved into the site directory only when the transfer is complete, so the new site never serves half-copied files. Files are owned by the new site user as they arrive, and setuid/setgid bits are removed. If some source files disappear during the transfer (common on a busy site), clp warns and continues.
  - **Disk space check**: before anything is deleted or created, clp measures the remote site files and database (read-only) and checks each file system that will receive them: the site files under `/home`, the database backup in `backup-dir`, and the imported database in the MySQL data directory (plus 5% for files, 10% for the database and 256 MB per file system). Each file system's need and free space are shown. With `-force-replace`, the space used by the local site being replaced is counted as free (an estimate: its database size is read through that site's `wp-config.php`). It stops if there is not enough, and warns about staging directories left by an interrupted migration (`/home/.clp-migrate.*`).
  - Access protection (`clp httpauth`, IP whitelist, Cloudflare-only) is not migrated; set it up again on the new host.
  - **SSL while DNS still points to the old host**: the certificate is issued with Cloudflare DNS validation. When no token file in `/root/.secrets/` matches the domain by name and several are available, an interactive run lists them so you can pick one (with `-all`, the next site defaults to your previous choice); with `-y` or without a terminal, add `-api=<name>` instead, otherwise it falls back to HTTP-01, which fails until DNS points to the new host.

#### ⑥ Site State Management

Pause site (preserves files and databases):

```bash
sudo clp site example.com -off
```

Resume site:

```bash
sudo clp site example.com -on
```

Interactive site and database deletion (clp does not back up first; run `clp backup example.com -type=full` beforehand if you need the site):

```bash
sudo clp site delete example.com
```

Force delete without interactive prompt (the warning and the backup notice are still printed):

```bash
sudo clp site delete example.com --force
```

Deleting a large site can take several minutes: CloudPanel may return before the system has finished removing the site user and its home directory, and while that runs no other site user can be created or deleted (the account files `/etc/passwd` etc. are locked). clp counts the files first, shows the progress, and returns only when the user and `/home/<user>` are gone. If there has been no progress for 10 minutes (and every 30 minutes), it shows what it sees and asks whether to keep waiting; with `-y` or without a terminal it stops after 10 minutes without progress or 60 minutes in total. Stopping leaves the deletion running in the background. If the deletion fails (nothing is deleting the user any more), clp lists what is left and exits with an error; it never removes these itself.

Exit codes of `clp site -delete`: `0` site, user and home directory all removed; `1` failed; `2` the user or home directory is left over and must be removed by hand; `3` stopped waiting (the site is deleted, the user is still being removed in the background); `4` the account files were busy, nothing was deleted.

Do not run two clp commands that delete or create sites at the same time, and do not delete a site in the CloudPanel panel while one is running: CloudPanel does not check whether `userdel` succeeded, and a second `userdel` that cannot lock the account files gives up. clp waits for running deletions before it starts, which covers most cases, but two deletions that start almost together can still collide; clp then exits with code `2` and lists what is left.

#### ⑦ Cloudflare Edge WAF & Security Optimization (`clp site <domain> -cf-waf`)

> ⚠️ **Zone-wide:** the [CLP] WAF rules and the SSL/HTTPS/TLS settings apply to the whole Cloudflare zone (every hostname in it). Running `-cf-waf` (or `-cf-waf=off`) for one domain replaces the [CLP] rules for all hostnames in that zone. Your own non-[CLP] rules are kept. Zone settings follow `clp config -set cf-default-mode / cf-always-https / cf-min-tls` when set.

Automatically enforce Full (Strict) SSL, Always Use HTTPS, TLS 1.2+ on Cloudflare Anycast edge, and deploy 4 golden custom WAF rules (Protect WP Admin/Login, Block XML-RPC, Block Sensitive Files/Dumps, Block Bad Scanners):

Optimize edge security and deploy WAF rules for domain:

```bash
sudo clp site example.com -cf-waf
```

If the DNS record is not proxied (grey cloud), the WAF rules do not apply. In a terminal you are asked whether to switch it to proxied; with `-y` or without a terminal it is left as is (proxying can break SSH or mail that uses the same hostname). To switch it, add `-proxy=on` (or keep it with `-proxy=off`):

```bash
sudo clp site example.com -cf-waf -proxy=on -y
```

Dry-run simulation (verifies token, resolves zone, outputs payload without changes):

```bash
sudo clp site example.com -cf-waf --dry-run
```

Whitelist admin IP addresses for wp-login / wp-admin:

```bash
sudo clp site example.com -cf-waf --whitelist="1.2.3.4,5.6.7.8"
```

Check edge security and custom WAF rules status:

```bash
sudo clp site example.com -cf-waf=status
```

Safely remove CLP WAF rules (preserves user custom rules):

```bash
sudo clp site example.com -cf-waf=off
```

- **Key Security Highlights**:
  - **4-Level Token Cascade**: Supports a credentials file passed with `-token=<file>` (a raw token is not accepted on the command line, since other users can see it with `ps`), existing Certbot `/root/.secrets/*.ini` files, global `clp config` token (`/etc/clp/clp.local`), or environment variables.
  - **Namespace Isolation**: Only rules prefixed with `[CLP]` are managed; existing user rules are never overwritten or removed.
  - **Quota Guard**: Checks custom rules limit against zone plan (Free 5 / Pro 20 / Business 100 / Enterprise 1000) before deploying, aborting and listing existing rules if exceeded to prevent API 400 errors.

#### ⑧ Allow Traffic from Cloudflare Only (`clp site <domain> -cf-only`)

Same as CloudPanel's per-site "Allow traffic from Cloudflare only" setting. When enabled, requests that connect to the server IP directly get a 403 from Nginx and never reach PHP, which blocks scanners that bypass Cloudflare. The CloudPanel UI only toggles one site at a time; this command works on a single site or on all sites at once.

Enable:

```bash
sudo clp site example.com -cf-only
```

Disable:

```bash
sudo clp site example.com -cf-only=off
```

Show the status of one site or of all sites (database, vhost, whether DNS goes through Cloudflare):

```bash
sudo clp site example.com -cf-only=status
```

```bash
sudo clp site -cf-only=status
```

Preview, then enable all sites (`-exclude` works like `backup all`):

```bash
sudo clp site -cf-only -all -dry-run
```

```bash
sudo clp site -cf-only -all -exclude="test.,dev."
```

Disable all sites:

```bash
sudo clp site -cf-only=off -all
```

- **DNS check**: before enabling, the domain and its www / non-www counterpart are resolved, and every A/AAAA record must be a Cloudflare address (orange cloud). A grey-cloud domain, or one pointing elsewhere, would become unreachable, so it is refused with the reason; add `-force` to enable anyway. Batch enabling skips sites that fail the check.
- **Updates both the vhost and the CloudPanel database**: only two places in the main server block change (`access_log` switches to the `cloudflare` format and `include /etc/nginx/cloudflare/ips;` is added), in the same format CloudPanel generates. The database field is updated too, so the setting survives when CloudPanel regenerates the vhost and the toggle in the UI shows the right state.
- **Safety**: the vhost, the previous database value and the database itself are backed up first (`/root/.clp/cf-only-backup/`, the last 3 database copies are kept); if `nginx -t` fails or the database write fails, the vhost is restored. Sites already in the requested state are left alone. Disabled sites are not processed.
- **Batch confirmation**: before a batch change, the sites to change and to skip are listed and you must type `yes`; `-y` proceeds directly, and non-interactive mode without `-y` is refused.
- **`X-Real-IP` bypass is closed**: CloudPanel's default `/etc/nginx/nginx.conf` contains `set_real_ip_from 0.0.0.0/0;`, so anyone who connects directly with an `X-Real-IP: <Cloudflare IP>` header could bypass this setting. When you turn it on, clp comments out that line (it is kept, marked `# disabled by CLP Helper (cf-only)`) after asking (`-y` applies it directly). This applies to every site on the server; `127.0.0.1` and private ranges stay trusted, so Varnish is not affected. The file is backed up to the same backup folder and restored if `nginx -t` fails. When the last site is turned off, clp asks whether to restore the line (default: no; with `-y` it is left commented out).
- **Refused with `real_ip_header`**: if `nginx.conf` has an active `real_ip_header` other than `X-Real-IP` (for example `X-Forwarded-For`, used to show visitors' real IPs), nginx replaces the client address before the Cloudflare allow list is checked and every visitor would be blocked, so clp refuses to turn it on.
- **Not combined with an IP whitelist**: with a Basic Auth IP whitelist on the same site (clp `httpauth -whitelist`, or Whitelisted IPs under CloudPanel's Basic Auth), nginx combines the whitelist (`satisfy any`) with the Cloudflare allow list. Visitors through Cloudflare always need the password (the server sees a Cloudflare IP, so the whitelist never matches), while anyone connecting directly gets in with the right password or a whitelisted IP. CloudPanel's own Basic Auth and clp httpauth protection still written in the vhost (old format) behave the same way. clp warns when both are set; clear the whitelist if you need Cloudflare only. clp httpauth protection kept in nginx hook files (⑪) does not use `satisfy any`: direct connections stay blocked, and the whitelist only skips the password for visitors whose address nginx sees.
- **Firewall check**: ports 8080 (nginx backend) and 6081 (Varnish) are not covered by this setting. clp warns when UFW is not active or allows those ports.

#### ⑨ Varnish On/Off and Not Caching? (`clp site <domain> -varnish=on|off|status|fix`)

**Turn Varnish on or off** (the same switch as the Varnish Cache tab in CloudPanel, without opening the panel and without regenerating the whole vhost):

```bash
sudo clp site example.com -varnish=on  -dry-run   # only show what would change
sudo clp site example.com -varnish=on
sudo clp site example.com -varnish=off
sudo clp site -varnish=off -all -dry-run [-exclude="test."]   # -varnish=on -all is not allowed
```

- It changes only `enabled` in `/home/<user>/.varnish-cache/settings.json` and two places in the vhost (the front-end `location /` `proxy_pass`, and the `auto_prepend_file` line in the 8080 `PHP_VALUE`). Everything else in the vhost (including httpauth and nginx hooks) is left alone. The CloudPanel database is not changed, and a disabled site keeps its state (only the file in `sites-available` is edited).
- It checks first and changes nothing when something is off: the site must be a PHP site with `varnish_cache=1` in the CloudPanel database (it has a `.varnish-cache` folder), the vhost layout must be the expected one, `settings.json` must be a valid JSON object owned by the site user whose `server` is `127.0.0.1:<port>` or `[::1]:<port>`, `controller.php` must exist, and (for `on`) Varnish must be listening, otherwise the site would return 502. `off` also works when Varnish or `server` is broken.
- WooCommerce sites: if `settings.json` lacks the exclude rules (`^/wc-api`, `^/wp-json/wc/store`, `^/wp-admin`, `^/wp-cron.php` in `excludes`; `wc-api`, `wc-ajax`, `add-to-cart` in `excludedParams`), `on` stops; add `-force` to continue anyway.
- Backups go to `/root/.clp/varnish-backup/<time>-<domain>.<random>/`; when turning on, any failure restores `settings.json` and the vhost; when turning off, a failure after the vhost was changed does not put the vhost back (traffic already bypasses Varnish), and running `-varnish=off` again finishes `settings.json`. With `-all` the backups go to `<time>-batch-off.<random>/<domain>/`. Turning on or off clears the site's cached pages in Varnish (`varnishadm ban`), and after turning on, clp checks that Varnish answers. It does not ask for confirmation for a single site; `-all` lists the sites first and asks (`-y` to skip).
- The CloudPanel event log does not record these changes (clp never writes the CloudPanel database).

**Diagnose and fix caching**

The CloudPanel UI may show Varnish as enabled while the site is not cached at all: every request still runs PHP, and a traffic spike can exhaust memory. Use these commands to check and fix it.

Check one site or all sites:

```bash
sudo clp site example.com -varnish=status
```

```bash
sudo clp site -varnish=status
```

Fix one site (preview first):

```bash
sudo clp site example.com -varnish=fix -dry-run
```

```bash
sudo clp site example.com -varnish=fix
```

Fix every site that needs it (`-exclude` works like `backup all`):

```bash
sudo clp site -varnish=fix -all -dry-run
```

```bash
sudo clp site -varnish=fix -all -exclude="test.,dev."
```

For monitoring scripts, `-check` prints only `domain<TAB>result code` lines (no table, colors or translated text):

```bash
sudo clp site -varnish=status -check
```

- `-check=ok|off|problem` picks which sites to list; combine with commas (`-check=off,problem`). `-check` alone means `problem`. Works with one domain and with `-exclude`.
  - `ok`: cached. `off`: `off`, `off-db`, `disabled-site`. `problem`: everything else (`fix-vhost`, `fix-wfwaf`, `fix-both`, `save-vhost`, `skip-front`, `skip-other`, `skip-vhost`, `unknown`, `error`).
- Exit status: `0` OK, `1` the filter includes `problem` and at least one site matched, `2` the check could not run (invalid value, site not found, no CloudPanel database). Messages go to stderr.

```bash
rc=0; out=$(clp site -varnish=status -check) || rc=$?
[ "$rc" -eq 1 ] && notify "Varnish problems: $out"
[ "$rc" -eq 2 ] && notify "clp varnish check failed"
```

**Why caching does not happen**

1. **Varnish only caches pages for which PHP sends `Cache-Control`**: `/home/<user>/.varnish-cache/controller.php` sends those headers and must be loaded through PHP's `auto_prepend_file`. The `Cache-Control: no-store` your browser sees is always added by Varnish and says nothing about caching; ignore it.
2. **Toggle Varnish with `clp site <domain> -varnish=on|off`** (or in the CloudPanel UI, or by pressing Save on the Vhost tab): the UI toggle is `enabled` in `/home/<user>/.varnish-cache/settings.json`, and switching it also makes CloudPanel regenerate the vhost and add `auto_prepend_file` to `PHP_VALUE`. The toggle of the "CLP Varnish Cache" WordPress plugin only changes `settings.json` and does not update the vhost. (`site.varnish_cache` in the CloudPanel database is a default set when a WordPress site is created, usually 1; it does not mean the UI toggle is on.)
3. **When optimizing the Wordfence firewall, choose "Include", not "Override", and enable Varnish before the Wordfence optimization**: Wordfence writes a `.user.ini` that switches to its own `wordfence-waf.php`, which takes precedence over the vhost, so `wordfence-waf.php` must include `controller.php`. If the order was reversed or Override was chosen, run `clp site <domain> -varnish=fix`.
4. **Changes to `.user.ini` take up to 5 minutes** (PHP's `user_ini.cache_ttl`). `-varnish=fix` never edits `.user.ini`; its changes to the vhost and `wordfence-waf.php` take effect immediately.
5. **The front end must send requests to Varnish**: in the 80/443 server block, `location /` must be `proxy_pass http://127.0.0.1:6081;` (the `server` in `settings.json`). CloudPanel writes it only when the vhost is generated; if Varnish was switched on later (for example with the WordPress plugin), it stays at `8080`, requests go straight to PHP, and nothing is cached even though everything else looks right. The `front` column of `-varnish=status` shows the port. When it is not the Varnish port, the result asks you to run `clp site <domain> -varnish=on`; `-varnish=fix` does not change it. (The `wp-admin` location always uses `8080`; that is normal.)
6. **Wordfence warns that `.user.ini` may be publicly readable**: the Nginx security rules of `clp server -harden` already block `.user.ini` (in `/etc/nginx/clp-security.conf`, loaded from `/etc/nginx/global_settings`). Not available on Ubuntu 22.04 (see System Requirements & Compatibility).

**What `-varnish=fix` does**

- vhost: adds `auto_prepend_file=/home/<user>/.varnish-cache/controller.php;` right after `upload_max_filesize=…;` in the `PHP_VALUE` of the 8080 block, at the same place and in the same form as CloudPanel; restored if `nginx -t` fails.
- `wordfence-waf.php`: if `.user.ini` points to it and it does not include `controller.php`, adds a block in the same format as Wordfence's "Include" option, checked with `php -l`, keeping the file's owner and permissions.
- Backups go to `/root/.clp/varnish-backup/<time>/<domain>/`; after the fix, caching is checked again.
- **Left alone** (only reported): a front end that bypasses Varnish (run `-varnish=on`, then run it again; when saving would not help, e.g. a vhost template without `{{varnish_proxy_pass}}`, the result says to check manually), Varnish disabled (the UI toggle is off, i.e. `enabled` is false in `settings.json`), `varnish_cache` is 0 in the database (CloudPanel would drop the line again when it regenerates the vhost; shown separately), `.user.ini` pointing to another file, a vhost that already has another `auto_prepend_file`, and sites where the cause is unknown.

**Checking it yourself**:

```bash
curl -s -D- -o /dev/null -H "Host: example.com" -H "X-Forwarded-Proto: https" http://127.0.0.1:8080/ | grep -i x-cache-lifetime
```

If `X-Cache-Lifetime` is present, Varnish will cache the page. To check that the front end goes through Varnish:

```bash
curl -sk -D- -o /dev/null --resolve example.com:443:127.0.0.1 https://example.com/ | grep -i x-cache-age
```

Varnish adds `X-Cache-Age` to every response (`0` on a miss, the age in seconds on a hit); if it is missing, the request did not go through Varnish.

**What to check after the fix**

After the fix, Varnish stores pages and serves the same copy to every visitor for `cacheLifetime` (7 days by default, `604800` seconds) without running PHP. These sites were never cached before, so try a few sites or one server first and check the following before fixing everything.

- **Already excluded from the cache**:
  - Logged-in users (requests with a `wordpress_logged_in_` cookie always bypass the cache, and `controller.php` also checks `is_user_logged_in()`).
  - POST requests (the form submission itself).
  - `excludes` in `settings.json`, by default `/my-account/`, `/cart/`, `/checkout/` and `wp-login.php`.
- **Things that can break and need a real test**:
  1. **Form submissions fail**: some form plugins put a time-limited token in the page (for example a WordPress nonce, usually valid for 12–24 hours). If the page is cached for 7 days, visitors get an expired token and see "link expired" or "verification failed". Submit the form while logged out, ideally again the next day.
  2. **Cart and member information**: after a guest adds something to the cart, the cart cookies (for example WooCommerce's `woocommerce_items_in_cart`) do not make requests bypass the cache, so widgets such as "Cart (N)" on other pages may show a stale state. The cart and checkout pages themselves are excluded.
  3. **Cookies are removed**: for cacheable responses Varnish strips `Set-Cookie`, so features that rely on cookies (language switchers, first-visit pop-ups, etc.) may stop working.
  4. **Time-dependent content**: stock levels, "sold out", countdowns, random recommendations and geo-based content may freeze at the moment the page was cached.
  5. **After editing content**: updating a post or page in WordPress usually makes the CLP Varnish Cache plugin purge the related cache; changes made in other ways (plugin settings, direct database edits) need a manual purge.
- **How to check**: in a private window (logged out), submit a form, add to cart and browse other pages, register / log in / log out, and switch languages.
- **If something breaks**:
  - Add the URL to the exclusion list on the site's Varnish Cache tab in CloudPanel (stored in `excludes` of `settings.json`), for example `/contact/`.
  - Shorten the cache lifetime on the same tab (for example 1 day) to make expired form tokens less likely.
  - Purge the cache from the CLP Varnish Cache plugin in WordPress or from CloudPanel.

#### ⑩ Update a Site's Vhost to CloudPanel's Current Template (`clp site <domain> -vhost=status|diff|update`)

CloudPanel copies a vhost template into each site when the site is created; later updates of the official template (for example the WordPress template's `xmlrpc.php` block added in 2024) never reach existing sites. `-vhost` compares each site with CloudPanel's current templates and can update it.

```bash
sudo clp site -vhost=status -all                 # every site: up to date / older official version / customised
sudo clp site example.com -vhost=diff            # what would change
sudo clp site example.com -vhost=update          # update to the current template (asks first; -y skips)
sudo clp site example.com -vhost=update -force   # also replace a customised template
sudo clp site example.com -vhost=update -template=WordPress   # choose the template explicitly
```

- **Status**: *up to date*; *older official version* (identical to an official version clp recorded earlier, safe to update); *customised* (differs from every known official version: edited in the panel, or an official version from before clp started recording; `-force` replaces it, a backup is kept). Line endings, trailing spaces and the `server_name` lines are ignored in the comparison.
- clp records CloudPanel's official templates every day (`/etc/cron.d/clp-helper`, 07:30, in `/root/.clp/vhost-templates/`); a version that changed before clp was installed cannot be recognised and shows as customised.
- A site created from the WordPress template before 2024-11 is identical to the current WooCommerce template and shows as WooCommerce; use `-template=WordPress` to update it.
- **www redirect block**: CloudPanel puts a redirect block (`www.` to the apex domain, or the other way round) in front of the template of such a site. `-vhost` compares and updates what follows it and keeps the block as it is. If the block was edited, the template shows as customised and clp cannot update it, even with `-force`.
- **Update**: backs up the CloudPanel database, the site's template and its vhost to `/root/.clp/vhost-backup/<time>/<domain>/`, writes the new template (keeping the site's own `server_name` lines) and regenerates the vhost with CloudPanel's own code, exactly as clicking Save in the Vhost tab: settings such as Varnish, Cloudflare-only and Basic Auth follow what is set in CloudPanel (a Varnish site whose front end still bypasses Varnish starts using it). The clp nginx hook lines (see ⑪) are kept in the new template, so protection kept in hook files is not affected; old-format clp httpauth protection written in the vhost is applied again afterwards. If that or `nginx -t` fails, the template and vhost are restored.
- If clp cannot use this CloudPanel version's code, only the template in the database is updated and you are asked to click Save in the site's Vhost tab.
- Only PHP sites; a disabled site (`-off`) must be enabled first, because regenerating the vhost enables it.

#### ⑪ nginx Hooks: Settings That Survive Saving the Vhost in CloudPanel (`-nginx-hooks`)

CloudPanel rebuilds a site's vhost from the site's template stored in its database (for example when you click Save in the Vhost tab), so anything written only into the vhost file disappears. nginx hooks add clp include lines to the template **and** the vhost of each site; clp keeps its settings in the included files under `/etc/nginx/clp-helper/`, which CloudPanel never touches. `clp httpauth` requires them.

```bash
sudo clp server -nginx-hooks=on                 # add the hook lines to every PHP site (asks first; -y skips)
sudo clp server -nginx-hooks=status             # every site: on / not added / missing ...
sudo clp site example.com -nginx-hooks          # add them to one site (e.g. a site created in CloudPanel)
sudo clp site example.com -nginx-hooks=off      # remove them from one site
sudo clp server -nginx-hooks=off                # remove them from every site
```

- The lines added (the rest of the template, including your own changes, stays as it is):
  ```nginx
  # --- CLP HELPER HOOKS (http) START ---                          (top of the file)
  include /etc/nginx/clp-helper/sites/example.com/http/*.conf;
  # --- CLP HELPER HOOKS (http) END ---
    root /home/...;                                                (HTTPS server block, after root)
    # --- CLP HELPER HOOKS START ---
    include /etc/nginx/clp-helper/*.conf;
    include /etc/nginx/clp-helper/sites/example.com/*.conf;
    # --- CLP HELPER HOOKS END ---
  ```
- The template is written with CloudPanel's own code (directly to the database if this CloudPanel version cannot be used); the vhost file only gets these lines inserted and is not regenerated, so other CloudPanel settings that changed since the last save are not applied by the way. Backups (CloudPanel database, template, vhost) go to `/root/.clp/vhost-backup/<time>/<domain>/`; if `nginx -t` fails, both are restored.
- Existing clp httpauth protection written in the vhost (older versions) is moved into the hook files in the same step, without a moment where the site is unprotected.
- Sites created by clp (`-new`, `-clone-from`, `-migrate`) get the lines right away. Sites created in CloudPanel do not (its WordPress wizard cannot choose a template): add them with `clp site <domain> -nginx-hooks`. `clp site -list` lists the sites without them.
- If the lines disappear later (for example when a Vhost tab opened before the change is saved), clp does not add them back by itself: `clp site -list`, `-nginx-hooks=status` and `httpauth -list=protected` show it, with the command to fix it.
- `-off` refuses while a site still has hook files (e.g. httpauth protection), because removing the lines would silently turn them off.
- Only PHP sites whose template has one HTTPS server block (redirect-only blocks are not counted) with one `root` line; disabled sites are skipped.

---

### 2. Server Operations & Hardening (`clp server`)

#### ① System Status & Security Audit Dashboard

Run `sudo clp server` to view an instant color-coded audit dashboard:

```bash
sudo clp server
```

The dashboard covers 3 key areas:
1. **System Overview**: OS version, kernel, uptime, public IP, CPU load, RAM/Swap usage, disk usage.
2. **Service Status**: CloudPanel version, exact database type (MySQL 8.4 / MariaDB 11.4), Nginx, dynamically detected PHP-FPM versions, Redis, UFW firewall, Fail2ban ban count.
3. **Security Metrics**: SSH password auth status, firewall rules, journald disk cap, unattended security upgrades.

#### ② Fresh VPS One-Click Deployment (`sudo clp server install`)

Designed for newly provisioned Ubuntu / Debian VPS instances (Debian 11 and 12 untested):

Interactive guided installer (choose database engine and 17 core modules):

```bash
sudo clp server install
```

One-click install with recommended configuration (default MySQL 8.4 LTS):

```bash
sudo clp server install -y
```

Specify MariaDB 11.4 LTS:

```bash
sudo clp server install -y --db=MARIADB_11.4
```

Dry-run test mode (makes zero changes to system):

```bash
sudo clp server install --dry-run
```

**16 Core Deployment Modules**:
1. `cloudpanel`: Official CloudPanel CE v2 (dynamic SHA256 integrity verification)
2. `system_basics`: Essential maintenance packages (`ncdu`, `jq`, `rsync`, locale, timezone)
3. `ufw`: Firewall default-deny, allow ports 22, 80, 443, 8443, drop ICMP ping
4. `ssh_hardening`: Strict SSH key anti-lockout check, disable password authentication
5. `fail2ban`: Brute-force protection rules and auto-ban jails
6. `dns`: System DNS resolver optimization (Google 8.8.8.8 & Cloudflare 1.1.1.1; skipped when systemd-resolved is not installed, e.g. Debian 13)
7. `sysctl`: Linux kernel performance tuning (`swappiness=10`)
8. `journald`: Limit systemd journal logs to 500M max disk usage
9. `unattended_upgrades`: Automatic security patch updates
10. `snap_retention`: Cap Snap revisions to 2 to reclaim disk space
11. `php_timezone`: Synchronize system and multi-version PHP timezones
12. `nginx_security`: Global block rules for `.user.ini` and `debug.log` leaks (skipped on Ubuntu 22.04)
13. `smtp`: Postfix external SMTP relay setup
14. `certbot`: Isolated `/opt/certbot` virtualenv with Cloudflare DNS plugin
15. `netdata`: Netdata real-time monitoring agent on port 19999
16. `rclone`: Official Rclone multi-cloud backup engine

#### ③ Interactive Security Hardening (`sudo clp server -harden`)

Apply security hardening to an existing CloudPanel server step-by-step:

Interactive prompt for each hardening item:

```bash
sudo clp server -harden
```

Apply all hardening rules without interactive confirmation:

```bash
sudo clp server -harden -y
```

Preview every step without changing anything:

```bash
sudo clp server -harden -dry-run
```

#### ④ Tool Installation On-Demand (`sudo clp server -install=...`)

Install Netdata monitoring:

```bash
sudo clp server -install=netdata
```

Install Rclone cloud backup:

```bash
sudo clp server -install=rclone
```

Install Certbot & Cloudflare DNS plugin:

```bash
sudo clp server -install=certbot
```

Install Postfix SMTP Relay:

```bash
sudo clp server -install=smtp
```

Install all tools at once:

```bash
sudo clp server -install=all -y
```

#### ⑤ Standalone Operations Commands

**Firewall management**

View UFW rules:

```bash
sudo clp server -ufw
```

Allow port:

```bash
sudo clp server -ufw -allow=8080
```

Remove or block a port (a single numeric port such as `8080` or `8080/tcp`; the active SSH port is refused):

```bash
sudo clp server -ufw -deny=8080
```

Enable UFW (rules for the detected SSH ports are added first if none exist):

```bash
sudo clp server -ufw=on
```

Drop external ICMP ping:

```bash
sudo clp server -ufw -icmp=drop
```

> **SSH lockout protection**: the SSH ports are collected from `sshd -T`, `ssh.socket` and the listening sockets; if none can be found, UFW is not enabled. An existing SSH rule (including one limited to a source IP) is kept as is.

**SSH management & emergency recovery**

Check SSH status and authorized keys:

```bash
sudo clp server -ssh
```

Disable password authentication:

```bash
sudo clp server -ssh -harden
```

- The account running the command must have a usable SSH key (when using sudo, the sudo user's own key). Otherwise `-y` skips the step and interactive mode asks first.
- An existing stricter `PermitRootLogin no` is kept. `PasswordAuthentication yes` inside a `Match` block is kept with a warning.
- If the configuration test fails, `sshd_config` and `sshd_config.d/` are restored exactly as before.

Emergency recovery, temporarily re-enable password login:

```bash
sudo clp server -ssh -unharden
```

**Fail2ban intrusion prevention**

View banned IPs:

```bash
sudo clp server -fail2ban
```

Unban specific IP:

```bash
sudo clp server -fail2ban -unban=203.0.113.10
```

Unban all IPs:

```bash
sudo clp server -fail2ban -unban=all
```

Add IP to whitelist:

```bash
sudo clp server -fail2ban -whitelist=1.2.3.4
```

**System DNS & Timezone synchronization**

Configure Google/Cloudflare DNS:

```bash
sudo clp server -dns=auto
```

Sync timezone across system & PHP versions:

```bash
sudo clp server -timezone=Asia/Taipei
```

**SMTP verification & Disk cleanup**

Send test email:

```bash
sudo clp server -smtp -test=admin@example.com
```

Clean journal logs, APT cache, and temp files:

```bash
sudo clp server -clean
```

---

### 3. Backup Module (`clp backup`)

#### ① Parameters Specification

```bash
sudo clp backup <domain|all> [options...]
```

| Option | Default | Description |
| :--- | :--- | :--- |
| `-type={db\|full\|compact\|archive}` | `full` | • `db`: Database only (`.sql.gz`)<br>• `full`: Complete archive of DB and all site files (`.tar.gz`; the DB dump is `backup.sql` at the archive top level, beside the `<domain>/` directory)<br>• `compact`: Files without DB (current-year uploads only)<br>• `archive`: Past years' uploads (everything in uploads except the current year, plus `wp-content/shield` and `WPvivid_Uploads`); complements `compact` |
| `-to={local\|<remote>}` | `local` | • `local`: Local server storage (`backup-dir`, default `/root/clpBackup`)<br>• `<remote>`: Remote target defined in rclone config (`google`, `b2`, `r2`) |
| `-path=<path>` | By destination | Custom local or remote folder path |
| `-expire=<Nd>` | None | Automatically remove expired backups of the same type (`-expire=7d`, `-expire=30d`) |
| `-exclude=<pattern>` | None | Exclude specific sites (for `backup all`, comma-separated) |
| `-skip-disabled` | None | With `backup all`: skip disabled sites (`clp site <domain> -off`, vhost not in `sites-enabled`). By default disabled sites are backed up too; a single named site is always backed up |

#### ② What Each Type Contains

No backup type includes the following folders (caches and other backup plugins' local backups), and a restore never deletes them:

- `wp-content/cache`
- UpdraftPlus `wp-content/updraft`, WPvivid `wp-content/wpvividbackups`, All-in-One WP Migration `wp-content/ai1wm-backups`
- Duplicator `wp-content/backups-dup-lite`, `wp-content/backups-dup-pro`, `wp-snapshots`
- Backup Migration `wp-content/backup-migration*`, BackUpWordPress `wp-content/backupwordpress-*-backups`
- BackWPup `wp-content/uploads/backwpup-*`, Solid Backups (BackupBuddy) `wp-content/uploads/backupbuddy_backups`, `backupbuddy_temp`, WP Staging `wp-content/uploads/wp-staging/backups`

| Type | Database | Site files | `wp-content/uploads` | `shield`, `WPvivid_Uploads` |
| :--- | :---: | :---: | :--- | :---: |
| `full` | ✅ | ✅ | Everything | ✅ |
| `compact` | — | ✅ | Only the current-year folder (`uploads/<year>/`) and hidden files at the uploads root | — |
| `archive` | — | — | Everything except the current year (past years, non-year folders such as `elementor/`, regular files at the uploads root) | ✅ |
| `db` | ✅ | — | — | — |

**`full` vs. `compact` + `db` + `archive`**:

- **Same file coverage**: together the three cover the same files as `full`.
- **Different points in time**: `full` is packed at a single moment, while the three files are created separately (for example `db` and `compact` daily, `archive` monthly). After a restore, past years' uploads may be older than the site files and database by up to one schedule interval.
- **In short**: use `full` when you need the complete site at a single point in time; `compact` + `db` + `archive` is the space-saving everyday combination.

#### ③ Usage Examples

Backup single site database locally:

```bash
sudo clp backup example.com -type=db
```

Daily DB backup retaining 7 days of archives:

```bash
sudo clp backup example.com -type=db -expire=7d
```

Full site backup to local with 30-day retention:

```bash
sudo clp backup example.com -type=full -expire=30d
```

Compact backup synced to Google Drive via rclone:

```bash
sudo clp backup example.com -type=compact -to=google
```

Past years' uploads to Google Drive with 35-day retention:

```bash
sudo clp backup example.com -type=archive -to=google -expire=35d
```

Batch backup all sites to Backblaze B2, excluding staging sites, 14-day retention:

```bash
sudo clp backup all -type=full -to=b2 -expire=14d -exclude="test.,dev.,staging."
```

---

### 4. Restore Module (`clp restore`)

#### ① Interactive Menu Restore (omitting `-file`)

Restore from local backups list:

```bash
sudo clp restore example.com
```

Restore from Google Drive cloud backups list:

```bash
sudo clp restore example.com -to=google
```

The system lists the available backups. If there are both full backups and db／compact／archive files, you first choose how to restore: **1) one complete backup (full)**, or **2) choose db + compact + archive yourself**, in three steps (database → site files → past years' uploads; press Enter to skip a step). In step 3, an archive older than the chosen compact is marked with the uploads year that neither file contains. After everything is downloaded and unpacked, you confirm once with `yes`. Use `-type={db|full|compact|archive}` to list only one type and pick one file.

#### ② Exact Command Line Restore

Specify local backup file:

```bash
sudo clp restore example.com -file=example.com-db-20261005_120000.sql.gz
```

Specify remote backup file and force restore without prompt:

```bash
sudo clp restore example.com -file=example.com-full-20261005_153000.tar.gz -to=b2 --force
```

#### ③ Restored Files Match the Backup (Extra Files Are Deleted)

By default, a file restore deletes files on the site that are not in the backup (rsync `--delete`), such as injected malware or removed plugins, so the result matches the site at backup time.

- **Each type only touches its own scope**:
  - `full`: the whole site directory.
  - `compact`: `uploads/<year>/` of the backup year and the rest of the site files; other years and non-year folders in uploads, `shield` and `WPvivid_Uploads` are left alone.
  - `archive`: only the `wp-content/uploads` entries that are in the backup (except the backup year's folder), plus `shield` and `WPvivid_Uploads` if they are in the backup. Years newer than the backup, folders that are not in the backup and other site files are left alone. A folder that is in the backup (for example `uploads/elementor/`) is mirrored, so files added there after the backup are deleted.
- **Files are written as the site user**: the backup is unpacked into a root-only temporary folder, handed to the site user, and copied into the site as that user (device files and FIFOs in the archive are dropped). If the site contains items owned by another user (for example root), the restore stops before changing anything and lists them, so you can fix the ownership first.
- **Archives from another site are refused**: a `.tar.gz` without the site's top-level `<domain>/` folder is rejected before anything is changed. To copy a site to another domain, use `clp site -clone-from` or `-migrate`.
  - `db`: imports the database only; no files are touched.
- **The year comes from the backup**: it is read from the timestamp in the file name, not the date of the restore.
- **Always protected**: the current `wp-config.php` (the backup's version is not written; extract it from the backup file if you need it) and the cache and backup-plugin folders listed above.
- **Confirmation**: all files are downloaded and unpacked first; then, in interactive mode, the number of items each file will delete and the first 20 are shown, and you type `yes` once to continue (answering anything else changes nothing). With `-y` or `--force` it proceeds directly. The notice below is printed in every case.
- **Previous behavior**: add `-keep-extra` to overwrite without deleting.
- **Directory permissions**: an `archive` backup has no entries for the site root, `wp-content` and `uploads`, so restoring it keeps the permissions those directories currently have.
- **Interrupted runs**: when `clp backup` or `clp restore` is stopped by Ctrl-C, a dropped SSH connection or `kill`, or aborts on an error, it removes its temporary directory in `/var/tmp` (after the current step finishes). This does not apply to `kill -9` or a reboot.
- **Not recoverable by clp**: clp does not back up before a restore and does not roll back a failed restore. Back up first (for example `clp backup example.com -type=full`).

#### ④ No Automatic Backup or Rollback

- **Back up first**: before a restore, clp prints a notice (also with `-y` or `--force`): `clp does not back up automatically and does not roll back on failure.` Run `clp backup <domain> -type=full` first if you may need the current site.
- **A failed restore is not rolled back**: if importing the database or syncing files fails, clp stops and names the backup file that failed. The site may be only partly restored (files and database may not match); restore it from your own backup.
- **`-no-snapshot` has no effect**: older versions took a snapshot before every restore, and this option skipped it. It is still accepted so existing commands keep working, and prints a note.
- **Leftover `<backup-dir>/rollback/` from older versions**: clp no longer creates it. When the backup is on this server, `backup-expire` removes the old snapshot folders; when backups go to a remote (`backup-to`), delete `<backup-dir>/rollback/` by hand (default `/root/clpBackup/rollback/`).
- The same notice is printed before `clp site delete` (also with `-y`, `--force`), before `-force-replace` replaces a site, and in the `-migrate -all` conflict menu.

Keep extra files on the site:

```bash
sudo clp restore example.com -type=compact -keep-extra
```

#### Database Access (`-db-root`)

`backup` and `restore` access the database with the site's own permissions only: first WP-CLI as the site user, then the database credentials in `wp-config.php`.

- **No automatic MySQL root**: if both fail, the command stops with an error. A restore checks database access before changing anything: if the restore imports a database (`.sql`, `full`, or an archive that contains a database dump), it stops there and nothing has been changed; a files-only restore (`compact`, `archive`) does not need the database.
- **`-db-root`**: allows the MySQL root account as a last resort. It always connects to the CloudPanel MySQL master server from `clpctl db:show:master-credentials` (the `DB_HOST` in `wp-config.php` is ignored), and the database name may contain only letters, digits, `_` and `-`.
- **A failed restore import tells you why**: a database that cannot be accessed, a damaged `.sql.gz`, or an SQL error while the connection works. In the last case the database's error lines are shown and written to the log, without the SQL fragment after `near '…'` or the value in `Duplicate entry '…'`.
- **Database names starting with `-`** are never passed to `mysql`／`mysqldump` (WP-CLI runs as the site user and is not affected).
- **`site -clone-from` / `-migrate`** import the database with the new site's database user only. The SQL comes from the source site or the remote host, so a failed import does not fall back to MySQL root: the command stops with an error and removes the new site and database (with `-force-replace`, the replaced site has already been deleted). If you trust the source, run again with `-db-root`; the SQL then runs with MySQL root privileges.

```bash
sudo clp backup example.com -type=db -db-root
sudo clp restore example.com -file=example.com-db-20260921_120000.sql.gz -db-root
sudo clp site -clone-from=example.com new-example.com -db-root
```

#### ⑤ Restoring a Complete Site from compact + db + archive

Give the three files in one `-file`, separated by commas (at most one of each type; a `full` backup is always restored on its own):

```bash
sudo clp restore example.com -to=google -file=example.com-archive-20261001_030000.tar.gz,example.com-compact-20261025_030000.tar.gz,example.com-db-20261025_030000.sql.gz
```

- **Prepared first**: every file is downloaded and unpacked, and the items to be deleted are worked out, before anything changes. If any file fails (download, unpacking, an archive from another site), the whole restore is cancelled.
- **One confirmation**: you confirm once for all files. The files are then applied as `archive` → `compact` → `db`; if any step fails, clp stops and does not roll back, so the site may be only partly restored.
- **compact wins its own year**: if the archive also contains the compact's year (for example a December compact with a January archive), that year is taken from the compact and the archive leaves it alone.
- **Years in neither file**: if the archive is from an earlier year than the compact (for example a December archive with a January compact), the archive's year is in neither file; it is left as it is on the site now, and a warning is shown.
- **Disk space**: all files are unpacked at the same time (in `/var/tmp`; remote files are downloaded there as well). If space is short, restore the files one at a time instead.

#### Another domain's database backup (`-from-domain`)

A restore **refuses** a database file (`.sql`, `.sql.gz`) whose clp backup file name (`<domain>-{db|backup|full|compact|archive}-<YYYYMMDD_HHMMSS>.sql[.gz]`) carries another domain than the target site, before anything is downloaded or changed; `-y` and `--force` do not override this. A symlink (such as `/root/<domain>.sql`) is checked by the name it points to as well. Custom file names (for example `dump.sql`) are restored as before, without this check.

To import another site's database backup into this site and rewrite its URLs:

```bash
sudo clp restore staging.example.com -file=example.com-db-20261005_120000.sql.gz -from-domain=example.com
```

- **Database only**: `.sql` / `.sql.gz` with `-file`, one file at a time (a list of files is refused). Images, plugins and themes do not come with it, and `.tar.gz` backups of another site are still refused. To copy a whole site, use `clp site -clone-from` or `-migrate`.
- **What happens**: the file is imported, `$table_prefix` in `wp-config.php` is synced, then `home` and `siteurl` in the imported database must use `-from-domain` (with or without `www.`). Only then are the URLs replaced with `https://<target>` (the same replacement as `site -clone-from`, including file paths when the source site is on this server).
- **If it stops after the import** (the table prefix cannot be synced, `home` / `siteurl` cannot be read or use another host, or the replacement fails): the database has already been replaced by the backup, clp says so, clears the cache and returns a non-zero exit code. When the database uses another host, clp prints the command to run again with that host.
- **Remote backups**: with `-from-domain` and no `-path`, the remote folder of the source domain (`<backup-remote-dir>/<source>`) is searched.
- **Requirements**: WP-CLI, and the target site has a `wp-config.php`. **Multisite is not supported** (clp only warns).
- **URLs that are not replaced**: URLs and paths used as the *keys* of serialized arrays (a limit of WP-CLI `search-replace`, which only replaces values). They are mostly found in plugin caches and debug data. `site -clone-from` and `-migrate` use the same replacement and have the same limit.
- **Leftover tables**: the import only replaces the tables contained in the backup; other tables of the target site stay. When you later restore the target site's own backup, the tables brought in from the source are not removed either and have to be cleaned up manually.

---

### 5. HTTP Basic Authentication (`clp httpauth`)

Password protection and access control for sites. Password files are stored securely outside document roots at `/home/<user>/.htpasswd`.

**Requires nginx hooks** (`sudo clp server -nginx-hooks=on`, see Site Management ⑪): the protection is kept in `/etc/nginx/clp-helper/sites/<domain>/httpauth.conf` (and `http/httpauth.conf` for the IP whitelist and the excluded paths), so saving the vhost in CloudPanel no longer removes it. Protection written into the vhost by older versions can still be listed and turned off; `-nginx-hooks` moves it into the hook files.

- No `satisfy any`: denied locations (`.git`, `xmlrpc.php`) and IPs blocked in CloudPanel stay denied for whitelisted IPs and for users with the password.
- Path protection only adds the password; requests below the path are still handled by the site's normal locations (static files, the wp-admin location, the denied locations).
- Do not combine with CloudPanel's own Basic Auth (site → Security): clp refuses to turn protection on while it is enabled, and enabling it later in CloudPanel makes its `nginx -t` fail.

#### ① User Management

Interactive user creation (masked password input):

```bash
sudo clp httpauth example.com -add
```

User name and password are always entered interactively, so the password never appears in the shell history or the process list. `-add` requires a terminal.

Delete user:

```bash
sudo clp httpauth example.com -delete=admin
```

List current authenticated users:

```bash
sudo clp httpauth example.com -list
```

#### ② WordPress Admin Protection (`-wp-admin`)

Enforce HTTP Auth on `/wp-admin/` and `wp-login.php` to prevent automated brute-force attempts:

`/wp-admin/admin-ajax.php` is the one exception and does not ask for a password, so front-end features that call it for visitors (contact forms, shopping carts, live search and so on) keep working. Everything else under `/wp-admin/`, and `wp-login.php`, still requires the password. The exception applies only to protection written in the nginx hook file (see Site Management ⑪); with `-path=/` (whole site) `admin-ajax.php` still requires the password. A site that already had `-wp-admin` turned on keeps the old rule until you run `sudo clp httpauth <domain> -wp-admin` once more.

Enable admin protection:

```bash
sudo clp httpauth example.com -wp-admin
```

Disable admin protection:

```bash
sudo clp httpauth example.com -wp-admin -off
```

#### ③ Full-Site or Path Protection (`-path`)

Full site protection (ideal for staging environments):

```bash
sudo clp httpauth example.com -path=/
```

Remove full site protection:

```bash
sudo clp httpauth example.com -path=/ -off
```

Protect specific subdirectory:

```bash
sudo clp httpauth example.com -path=/staging
```

#### ④ Paths That Need No Password (`-exclude`)

Requests whose path starts with one of the given prefixes skip the password (for example, a WordPress endpoint that authenticates with application passwords, which use the same `Authorization` header as Basic Auth). It applies to both `-path` and `-wp-admin`, and needs protection kept in the nginx hook file.

```bash
sudo clp httpauth example.com -exclude=/wp-json/mcp/,/wp-json/other/
```

The list **replaces** the previous one. Clear it with:

```bash
sudo clp httpauth example.com -exclude=none
```

- Matching is a case-sensitive **prefix** match on the normalized path: end a directory with `/` (`/wp-json/mcp` also lets `/wp-json/mcp-admin` through). Paths cannot contain commas.
- On WordPress, excluding any path handled by WordPress lets the whole REST API be read without the password (`?rest_route=` takes priority over the path). Each endpoint's own permission checks still apply.
- The list is kept when the protection, password or whitelist changes, and is removed when the last protection is turned off. `-list=protected` shows it.

#### ⑤ IP / CIDR Whitelisting (`-whitelist`)

Allow specified IP addresses or office subnets direct access without passwords (an nginx `geo` list; whitelisted IPs skip only the password, denied locations stay denied):

> **Spoofing protection**: CloudPanel's `/etc/nginx/nginx.conf` has `set_real_ip_from 0.0.0.0/0`, which lets anyone send `X-Real-IP: <a whitelisted IP>` and skip the password. When a command writes a whitelist (`-whitelist=<ip>`, or `-wp-admin` / `-path` on a site that already has one), CLP Helper explains this and comments that line out (asks first, default yes; `-y` applies it directly; non-interactive without `-y` stops before changing anything). It applies to every site on the server; 127.0.0.1 and private ranges stay trusted. The backup goes to `/root/.clp/httpauth-backup/<time>/`. `-list=protected` warns if the line is still active.

Add IPs or CIDR blocks to whitelist:

```bash
sudo clp httpauth example.com -whitelist=203.0.113.50,192.168.1.0/24
```

Remove specific IP from whitelist:

```bash
sudo clp httpauth example.com -whitelist=203.0.113.50 -delete
```

Clear all whitelisted IPs (all users must authenticate):

```bash
sudo clp httpauth example.com -whitelist=clear
```

View protection summary dashboard:

```bash
sudo clp httpauth example.com -list=protected
```

---

### 6. PHP-FPM Pool Tuning (`clp php-pm`)

Tuning PHP-FPM pool parameters (defaults `pm.max_children = 15`, `pm.process_idle_timeout = 30s`, `pm.max_requests = 300`). A busy PHP worker uses about 100–140 MB, so 15 keeps one site from using up the memory of a typical 2–4 GB server; for busy sites, `-status` / `-fix` raise it from their actual usage (see below). Versions before 1.1.0 used 35:

Optimize single site (auto-detects active PHP version):

```bash
sudo clp php-pm example.com
```

Optimize all sites on the server in batch:

```bash
sudo clp php-pm -all
```

The older form `sudo clp php-pm all` still works.

- Automatic timestamped backup saved to `<backup-dir>/php/` (default `/root/clpBackup/php/`; older versions used `/root/php/`) prior to any change.
- Syntax testing via `php-fpm<version> -t` with instant automatic rollback upon syntax errors.

#### Custom Pool Values

All three values can be passed when tuning one site or `-all`, or stored as defaults with `clp config`. Each run shows where every value came from.

| Setting | Command option | `clp config` key | Default | Format |
| :--- | :--- | :--- | :--- | :--- |
| `pm.max_children` | `-max-children=N` | `php-max-children` | `15` | 1–999999, or `auto` |
| `pm.process_idle_timeout` | `-idle-timeout=T` | `php-idle-timeout` | `30s` | number, optionally with `s`/`m`/`h`/`d`, e.g. `60s`, `5m` |
| `pm.max_requests` | `-max-requests=N` | `php-max-requests` | `300` | 0–999999999 (`0` = never recycle workers) |

**Priority**: command option > environment variable (`PHP_FPM_MAX_CHILDREN`, `PHP_FPM_IDLE_TIMEOUT`, `PHP_FPM_MAX_REQUESTS`) > `clp config` > default. When only some options are given, the others still follow this order.

Use specific values for one site this time:

```bash
sudo clp php-pm example.com -max-children=80 -max-requests=500
```

Use specific values for all sites this time:

```bash
sudo clp php-pm -all -max-children=50 -idle-timeout=60s
```

Store defaults (used by later `clp php-pm` runs and by the automatic tuning after creating or restoring a site):

```bash
sudo clp config -set php-max-children=50
```

```bash
sudo clp config -set php-idle-timeout=60s
```

```bash
sudo clp config -set php-max-requests=500
```

`auto` sets `pm.max_children` from the server's memory: the memory limit for one site that `-status` shows, kept between 10 and 35. It is calculated when a pool is tuned (for example after creating a site): sites tuned in the same run get the same value, and sites already tuned keep their value until `clp php-pm` runs again. For a site that needs more, use `-status` / `-fix`.

```bash
sudo clp config -set php-max-children=auto
```

> [!NOTE]
> Command options only apply to that run. A later `clp php-pm -all` without options goes back to the `clp config` or default values; to keep different values for one site, pass the options for that site each time.

#### Usage-based suggestions (`-status` / `-fix`)

`-status` shows how busy each pool really is and suggests a `pm.max_children`; `-fix` applies the suggestion. Only `pm.max_children` of `pm = ondemand` pools is changed; `pm.process_idle_timeout` and `pm.max_requests` stay as they are.

Show usage and suggestions for all sites, or for one site:

```bash
sudo clp php-pm -status
```

```bash
sudo clp php-pm example.com -status
```

Apply the suggestion to one site (preview first with `-dry-run`):

```bash
sudo clp php-pm example.com -fix -dry-run
```

```bash
sudo clp php-pm example.com -fix
```

All sites (`-exclude=` skips sites, `-y` skips the confirmation):

```bash
sudo clp php-pm -fix -all -dry-run
```

```bash
sudo clp php-pm -fix -all -exclude="test.,dev."
```

Where the numbers come from:

- **peak**: the most workers that ran at the same time since PHP-FPM started (`max active processes` on the pool's status page). **days** shows how long that period is.
- **reached**: how often the pool hit `pm.max_children` — from the status page and from the PHP-FPM log of the last 7 days (log hits under a lower, earlier limit are not counted).
- **Memory limit**: total memory minus MySQL/MariaDB, Varnish (its `malloc` size), Redis and 512MB reserve, divided by the memory of one PHP worker (measured from busy workers; 100MB when there are too few to measure).

How the suggestion is calculated:

1. peak × 1.5, rounded up to a multiple of 5, at least 10. After the limit was reached: the current value × 1.5.
2. The memory limit lowers the headroom but never goes below the observed peak. Such sites are marked "(memory is tight)".
3. Results: **Should be raised** (the limit was reached, or the current value is below peak × 1.2), **Can be lowered** (more than twice the suggestion, or above the memory limit), otherwise **OK**.
4. When PHP-FPM started less than 3 days ago, the statistics are too short: the site is marked and `-fix` skips it.

> [!NOTE]
> Reloading or restarting PHP-FPM (including `-fix` itself) resets the status page statistics. Check again with `-status` after at least 3 days. A later `clp php-pm -all` with fixed values overwrites the suggested values.

---

### 7. Global Configuration Management (`clp config`)

CLP Helper provides a dedicated configuration management module (`clp config`) to safely persist system preferences and API credentials. Your settings are stored in `/etc/clp/clp.local` (strictly secured with `chmod 600`, accessible only by `root`).

#### Where Settings Are Stored

| File | Purpose |
| :--- | :--- |
| `/etc/clp/clp.conf` | Shipped default values. Overwritten on every install or update: **do not edit it**. |
| `/etc/clp/clp.local` | **Your** settings. Written by `clp config -set`, never overwritten by an install or update. You may also edit it by hand; list only the keys you want to change. |

For each key the first file that has a value wins: `clp.local`, then `clp.conf`, then `templates/clp.conf` in the installation directory. `clp config -unset <key>` removes your value, so the default applies again. Invalid values are rejected by `-set`, and are checked again when a command uses them (an invalid hand-edited value stops the command with an error). Downgrading to an older version is not supported: older versions only read `/etc/clp/clp.conf`.

**On install and update**, `/etc/clp/clp.conf` and `/etc/clp/cf-rules.conf` are (re)written from the shipped templates; your `*.local` files are never overwritten. The installer asks before it changes anything that could hold your settings:

- a `clp.conf` or `cf-rules.conf` from an older version (it offers to move it to `clp.local` / `cf-rules.local`; when `clp.local` already exists it offers a per-key merge, keeping `clp.local`'s values by default);
- a default file you edited by hand (it offers to move your changes to the `.local` file).

The first choice shown is the recommended one; `sudo bash install.sh -y` uses it without asking. Without a terminal and without `-y`, the installer stops before changing anything. Every replaced file is kept as `<file>.bak-<time>`; tokens are never printed. `/etc/clp/.shipped/` holds a copy of the last installed defaults (used only to tell which values you changed); clp does not read settings from it.

#### Supported Configuration Keys

| Key | Description | Allowed Values / Format |
| :--- | :--- | :--- |
| `lang` | Default CLI interface language | `auto` (follow the system locale), `en_US`, `zh_TW`; default `auto` |
| `cf-token` | Cloudflare API Token for edge WAF & SSL DNS-01 automation | Credentials file path (e.g. `/root/.secrets/example.ini`), or a token string (visible in `ps` and shell history) |
| `php-max-children` | Default `pm.max_children` for `clp php-pm` | 1–999999 or `auto`, default `15` |
| `php-idle-timeout` | Default `pm.process_idle_timeout` for `clp php-pm` | e.g. `30s`, `5m`, default `30s` |
| `php-max-requests` | Default `pm.max_requests` for `clp php-pm` | 0–999999999, default `300` |
| `cf-default-mode` | Cloudflare SSL mode applied by `-cf-waf=on` | `off`, `flexible`, `full`, `strict`; default `strict` |
| `cf-always-https` | Cloudflare "Always Use HTTPS" applied by `-cf-waf=on` | `on`, `off`; default `on` |
| `cf-min-tls` | Cloudflare minimum TLS version applied by `-cf-waf=on` | `1.0`–`1.3`; default `1.2` |
| `backup-dir` | Local directory used by `clp backup` / `clp restore` when `-path` is not given, and for the database copy kept by `clp site -clone` / `-migrate`. After changing it, older backups stay where they were; `clp restore` points them out (use `-path`) | Absolute path outside `/home`, not under `/tmp`, `/var/tmp`, `/dev`, `/run`, `/proc` or `/sys`, and not a system directory itself (`/etc`, `/usr`, `/var`, …); `-path` follows the same rule; default `/root/clpBackup` |
| `backup-remote-dir` | Directory on the rclone remote when `-path` is not given (`<value>/<domain>`) | Relative path; default `clpBackup` |
| `backup-type` | Backup type when `-type` is not given | `db`, `full`, `compact`, `archive`; default `full` |
| `backup-to` | Destination (and `clp restore` source) when `-to` is not given | `local` or an rclone remote name; default `local` |
| `backup-expire` | Delete backups older than N days after each `clp backup` when `-expire` is not given. ⚠️ When set, **every** backup run (including cron) deletes that site's older backups, and for local backups also the old restore snapshot folders (`<backup-dir>/rollback/`, left by older versions) older than N days. `-expire=off` disables it for one run | `off`, `1d`–`3650d`; default `off` |

#### Available Commands & Examples

Set system default language to Traditional Chinese:

```bash
sudo clp config -set lang=zh_TW
```

Set system default language to English (WordPress standard):

```bash
sudo clp config -set lang=en_US
```

Set Cloudflare API Token from a credentials file (the token is extracted from it). A token typed directly as the value is still accepted, but it is visible to other users (`ps`) and stays in the shell history:

```bash
sudo clp config -set cf-token="/root/.secrets/example.ini"
```

Query configured value (sensitive values are always shown as `********`, with the token's source file):

```bash
sudo clp config -get lang
```

```bash
sudo clp config -get cf-token
```

Output unmasked raw token string:

```bash
sudo clp config -get cf-token --raw
```

List all current global configuration parameters:

```bash
sudo clp config -list
```

Remove your value for a key (the shipped default applies again):

```bash
sudo clp config -unset lang
```

```bash
sudo clp config -unset cf-token
```

---

## 7. Crontab Best Practices

Automate recurring maintenance tasks via `sudo crontab -e` (Note: CLI log messages are output to `stderr`; always redirect using `>> file 2>&1` in crontab):

```cron
# ==============================================================================
# CLP Helper Automated Backup & Maintenance Schedule
# ==============================================================================

# 1. Daily 03:00 - Database backup of all sites to Google Drive (7-day retention)
0 3 * * * /usr/local/bin/clp backup all -type=db -to=google -expire=7d -exclude="test.,dev.,staging." >> /var/log/clp/cron-backup-db.log 2>&1

# 2. Daily 03:30 - Compact file backup of all sites to Google Drive (7-day retention)
30 3 * * * /usr/local/bin/clp backup all -type=compact -to=google -expire=7d -exclude="test.,dev.,staging." >> /var/log/clp/cron-backup-compact.log 2>&1

# 3. Monthly 1st 04:00 - Past years' uploads (archive) to Google Drive (keeps the latest 2; together with 1 and 2 this is the complete site)
0 4 1 * * /usr/local/bin/clp backup all -type=archive -to=google -expire=35d -exclude="test.,dev.,staging." >> /var/log/clp/cron-backup-archive.log 2>&1

# 4. (Optional) Monthly 2nd 04:00 - Full backup to Google Drive (the complete site at a single point in time, keeps the latest 2)
0 4 2 * * /usr/local/bin/clp backup all -type=full -to=google -expire=35d -exclude="test.,dev.,staging." >> /var/log/clp/cron-backup-full.log 2>&1

# 5. Weekly Sunday 05:00 - Server cleanup (journal logs, APT packages, temp files)
0 5 * * 0 /usr/local/bin/clp server -clean >> /var/log/clp/cron-clean.log 2>&1
```

> [!NOTE]
> Old backups are removed only after the new backup has been uploaded successfully. A 35-day retention for the monthly backups (3 and 4) keeps both this month's and last month's copies after every run. Files deleted from Google Drive go to the trash by default and still use space until the trash is emptied; if space is tight, add `use_trash = false` to the rclone Google Drive remote.

---

## 8. Security Architecture

1. **Anti-Lockout SSH Guarantee**: Before disabling password authentication, strictly validates public key authorization in `/root/.ssh/authorized_keys` and `SUDO_USER`. Overrides conflicting provider drop-in configs (e.g. `50-cloud-init.conf`) and verifies active parameters using `sshd -T`.
2. **Zero-Write Cross-Server Migration**: All cross-host transfers stream data into the local instance. No agent or scripts are installed on the remote machine, ensuring source files are never altered or written to.
3. **Path Sanitization & WAF Fault Tolerance**: Automatically detects legacy paths in plugin configurations (Wordfence WAF, WP Rocket) during site cloning and migration to prevent fatal PHP errors.
4. **Isolated Redis Cache Salt**: Automatically injects unique random salts into `wp-config.php` for Redis caching to eliminate cross-site cache collision.

---

## 9. Directory Structure

```text
clp-helper/
├── clp.sh                   # Main router and command entrypoint
├── get.sh                   # One-line bootstrap installer (downloads from GitHub, then runs install.sh)
├── install.sh               # One-click global installer and uninstaller
├── LICENSE                  # MIT open source license
├── CHANGELOG.md             # Changes in each version (English)
├── CHANGELOG.zh-TW.md       # Changes in each version (Traditional Chinese)
├── README.md                # Documentation & manual (English)
├── README.zh-TW.md          # Documentation & manual (Traditional Chinese)
├── lib/                     # Core module libraries
│   ├── backup.sh            # Backup & restore (rclone multi-cloud integration)
│   ├── cloudflare.sh        # Cloudflare integration (DNS-01 SSL, edge WAF)
│   ├── clp_fileops.py       # Secure file operations helper (O_NOFOLLOW / fd)
│   ├── conf_read.sh         # Layered settings reader (clp.local > clp.conf > templates)
│   ├── config.sh            # Global configuration management (clp config)
│   ├── core.sh              # Core utilities (logging, checks, DB access, typos)
│   ├── httpauth.sh          # HTTP Basic auth & IP whitelisting
│   ├── httpauth_hook.py     # httpauth nginx hook files (protection, IP whitelist, excluded paths)
│   ├── httpauth_vhost.py    # Old-format vhost HTTP auth blocks (list, remove, migrate)
│   ├── i18n.sh              # Internationalization (i18n) runtime engine
│   ├── nginx_hooks.sh       # nginx hook lines in CloudPanel vhost templates (-nginx-hooks)
│   ├── php_fpm.sh           # Dynamic PHP-FPM detection and tuning
│   ├── server.sh            # Server ops, hardening & 17-module installer
│   ├── site.sh              # Site management (create, clone, migrate, delete)
│   └── wp_replace.sh        # URL and path replacement in the database (clone, migrate, restore)
├── locales/                 # i18n language dictionary files (WordPress standard)
│   ├── en_US.sh             # English locale strings (primary / fallback: en_US)
│   ├── en.sh                # Compatibility redirect shim to en_US.sh
│   └── zh_TW.sh             # Taiwan Traditional Chinese locale strings (zh_TW)
└── templates/               # Configuration templates
    ├── cf-rules.conf        # Cloudflare custom WAF rules template
    ├── clp.conf             # Shipped default settings (installed to /etc/clp/clp.conf)
    └── nginx-httpauth.conf  # HTTP authentication template
```

---

## 10. License

This project is licensed under the [MIT License](LICENSE).
Free to modify, distribute, and use commercially.

CLP Helper is an independent project and is not affiliated with CloudPanel or MGT Commerce GmbH. CloudPanel and WordPress are trademarks of their respective owners.
