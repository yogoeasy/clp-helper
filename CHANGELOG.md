# Changelog

**English** | [繁體中文](CHANGELOG.zh-TW.md)

What changed in each version of CLP Helper, newest first. To update, run the installer again (see [Installation](README.md#3-installation--quick-start)), then check the version with `clp -v`.

When you skip versions, read the **Action needed** and **Behavior changes** parts of every version in between.

## 1.6.2 — 2026-12-25

**Action needed**

- On servers without `/var/log/auth.log` (Debian 12 and 13, and other systems without rsyslog), Fail2ban set up by an earlier version is not running. Check with `systemctl is-active fail2ban`. If it is not `active`, run `clp server -harden` after updating. This also applies the other hardening settings; add `-dry-run` first to see them.

**Fixed**

- Fail2ban reads the systemd journal when there is no `auth.log`. Before, it stopped right after starting while clp reported success. Custom log settings in `jail.local` are left alone.
- clp checks that Fail2ban keeps running after the restart.
- Setup of Fail2ban, unattended-upgrades, SMTP and the CloudPanel prerequisites stops with an error when packages cannot be installed.
- Debian 13: MySQL 8.0 added to the built-in list of database engines.

**Behavior changes**

- With `-y`, a missing rclone or WP-CLI is installed without asking.

## 1.6.1 — 2026-12-24

**Fixed**

- `clp site -vhost=status|diff|update` recognizes CloudPanel's www redirect block, so apex-domain sites no longer always show as customized.
- Restoring an archive backup keeps the permissions of the site root, `wp-content` and `uploads`.
- Backup and restore remove their temporary directory when they are interrupted or stop on an error.
- `clp site -ssl=on` installs certbot only after a usable Cloudflare token is found.
- A failed restore import shows the real reason. Import errors no longer show SQL fragments or duplicated values.
- `clp config` always masks secret values completely.

## 1.6.0 — 2026-12-23

**Behavior changes**

- `clp restore` refuses a database backup that belongs to another domain.

**New**

- `clp restore <domain> -file=<backup> -from-domain=<source>` imports another domain's database backup and rewrites its URLs.

## 1.5.2 — 2026-12-23

**Fixed**

- Compact and archive backups, and archive restore, no longer fail with "Argument list too long" when `wp-content/uploads` has many top-level entries.

## 1.5.1 — 2026-12-22

**New**

- `clp httpauth <domain> -exclude=<prefix>[,<prefix>...]` lets paths through without a password, for example endpoints that use WordPress application passwords. `-exclude=none` clears the list. Requires nginx hooks.

## 1.5.0 — 2026-12-21

**New**

- `clp site <domain> -varnish=on|off` turns a site's Varnish cache on or off and keeps other vhost edits. `clp site -varnish=off -all` turns it off on every site.

**Behavior changes**

- `clp httpauth -wp-admin` leaves `/wp-admin/admin-ajax.php` open.

## 1.4.1 — 2026-11-22

**Security**

- Passwords and tokens are no longer printed: the admin password of a new WordPress site, and values in argument errors.

**Fixed**

- `-nginx-hooks=on` says why a site was skipped and on which lines.

## 1.4.0 — 2026-11-19

**Behavior changes**

- `clp restore` no longer takes a snapshot first and no longer rolls back on failure. Run `clp backup <domain> -type=full` before restoring. `-no-snapshot` is accepted but has no effect.
- Restore, site delete and site replacement print a notice that recommends a full backup first.

**New**

- When several Cloudflare token files exist, clp lets you choose one for clone, new site and `-ssl`.

**Fixed**

- nginx hooks skip only CloudPanel's www redirect block instead of the whole site.

## 1.3.9 — 2026-11-13

**Behavior changes**

- Replacing a site asks for confirmation. `-force-replace` without a terminal requires `-y`.

**Fixed**

- Deleting or replacing a site waits until the old site user and home directory are really gone.

## 1.3.8 — 2026-11-11

**Fixed**

- `clp site -migrate` checks disk space before it deletes or creates anything, and receives files in a root-only staging directory.
- Files that disappear during the transfer only cause a warning.
- The target domain is no longer ignored when the SSH host name is the same.

## 1.3.7 — 2026-11-11

**New**

- `clp site -migrate` lets you choose the Cloudflare token when none matches the domain. With `-y` or without a terminal, add `-api=<name>`.

**Fixed**

- `clp server install` works on Debian 13.

## 1.3.6 — 2026-10-28

**Fixed**

- Restore names the missing backup type and lists the available ones.

## 1.3.5 — 2026-10-27

**New**

- `clp restore <domain> -file=a,b,c` restores a db, a compact and an archive backup in one run.

## 1.3.4 — 2026-10-27

**New**

- `php-max-children=auto` sets `pm.max_children` from the server's memory.

**Fixed**

- No false "password login still enabled" warning when a second `sshd` is installed.

## 1.3.3 — 2026-10-27

**Fixed**

- `clp site -ssl=off` also makes the self-signed certificate active in CloudPanel.

## 1.3.2 — 2026-10-26

**Action needed**

- `clp httpauth` now requires nginx hooks. Turn them on with `clp server -nginx-hooks=on`; existing protection is moved into the hook files.

**New**

- `clp server -nginx-hooks=on|off|status`: settings in the hook files survive saving the vhost in CloudPanel.

**Security**

- IPs blocked in CloudPanel stay blocked for whitelisted IPs and for users with the password.
- MySQL client commands in SQL imports are blocked.

**Behavior changes**

- `clp httpauth` refuses to run while CloudPanel's own Basic Auth is enabled on the site.

## 1.3.1 — 2026-10-26

**Behavior changes**

- Clone and migrate import with the new site's database user only. MySQL root is used only with `-db-root`.

**Fixed**

- Control characters in names from the remote site are removed before they are shown.

## 1.3.0 — 2026-10-25

**Security**

- Root no longer writes, changes owners or deletes by path inside site home directories.
- Backup files are readable by root only.
- Database passwords are passed to helper scripts through the environment, not the command line.

**Behavior changes**

- Ctrl-D at a prompt cancels. More prompts stop with an error when there is no terminal and no `-y`.
- `-cf-waf -token=` accepts only the path of a credentials file.
- `clp site -list=ssl` lists only sites with a trusted certificate; self-signed ones are in `-list=nossl`.
- `clp server -dns=` accepts only `auto`, `google` or `cloudflare`.
- `install.sh` stops on unknown arguments.

**Fixed**

- Failed certificate, DNS and Cloudflare changes are no longer reported as success.

## 1.2.0 — 2026-10-25

**Security**

- The httpauth whitelist can no longer be bypassed with a forged `X-Real-IP` header.
- Restore writes site files as the site user and does not follow symbolic links.

**Behavior changes**

- Without a terminal and without `-y`, commands stop with an error instead of using defaults.
- `-y` no longer switches a DNS-only Cloudflare record to proxied; add `-proxy=on`.
- `clp site -migrate` replaces an existing site only with `-force-replace`.
- Backup and restore use MySQL root only with `-db-root`.
- Restore refuses an archive of another domain; use `clp site -clone-from` or `-migrate`.
- `clp httpauth -add` asks for the user name and password; `-add=user,pass`, `-pass=` and `-user=` are rejected.
- `clp site -new` has no default admin email; without a terminal, `-email=` is required.

**New**

- `clp site -vhost=status|diff|update` compares site vhosts with CloudPanel's current templates and updates them.

## 1.1.1 — 2026-10-23

**New**

- `clp site -varnish=status` detects sites that bypass Varnish. `-check` prints results for monitoring scripts.

## 1.1.0 — 2026-10-23

**Behavior changes**

- Your settings are now in `/etc/clp/clp.local` and are never overwritten. `/etc/clp/clp.conf` holds the defaults and is replaced on every install. Older settings are moved automatically.
- The default `pm.max_children` is 15 instead of 35. Existing pools are not changed by the update.

**New**

- `clp config -list` shows each value and where it comes from; `-unset` restores the default.
- New settings for the backup directory, type, destination and expiry.

## Earlier versions

1.0.0 (2026-10-13) was the first public release. For 1.0.x, see the [commit history](https://github.com/yogoeasy/clp-helper/commits/main).
