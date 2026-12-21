#!/usr/bin/env python3
"""
CLP Helper - diagnose / fix "Varnish is on but nothing is cached" (used by lib/site.sh)

Usage:
  varnish_fix.py list <db>
      stdout: "<domain>" per PHP site
  varnish_fix.py diagnose <db> <domain>
      stdout: key=value lines (type, varnish_db, settings, front, vhost, userini, wfwaf, cached, conclusion, user, root)
  varnish_fix.py fix-vhost <vhost> <controller> <out_file>
      writes the edited vhost to <out_file>
  varnish_fix.py fix-wfwaf <site_root> <user> <backup_dir>
      adds the controller include to <site_root>/wordfence-waf.php (backup in <backup_dir>)
  varnish_fix.py inspect <db> <domain>
      stdout: key=value lines for `clp site -varnish=on|off` (read-only, never exits early)
  varnish_fix.py set-vhost <vhost> <on|off> <server> <controller> <out_file>
      edits only the front proxy_pass and the auto_prepend_file line; writes <out_file>
  varnish_fix.py set-enabled <user> <true|false> <backup_dir>
      sets "enabled" in ~/.varnish-cache/settings.json (backup in <backup_dir>)
  varnish_fix.py restore-settings <user> <backup_file>
  varnish_fix.py probe-varnish <domain> <server>
      stdout: hit | miss | down  (two requests to Varnish itself)
  varnish_fix.py probe <domain>
      stdout: yes | no  (X-Cache-Lifetime from the 8080 backend)

How CloudPanel's Varnish works:
  - Varnish only caches responses that carry Cache-Control (plus X-Cache-Lifetime /
    X-Cache-Tags); /home/<user>/.varnish-cache/controller.php sends them and must be
    loaded through PHP's auto_prepend_file.
  - CloudPanel adds "auto_prepend_file=<controller>;" right after "upload_max_filesize=...;"
    inside "fastcgi_param PHP_VALUE" of the 8080 server block, when site.varnish_cache=1
    and settings.json has "enabled": true.
  - The plain "location / {" of the front-end (80/443) server block has
    {{varnish_proxy_pass}} in the vhost template. CloudPanel renders it as
    "proxy_pass http://<settings.json server>;" when site.varnish_cache=1, "enabled" is
    true and "server" is set, otherwise as "proxy_pass http://127.0.0.1:8080;" (no
    Varnish). The vhost is only re-rendered when the site is saved in CloudPanel, so a
    settings.json switched on later (e.g. by the WordPress plugin) leaves it at 8080.
    The wp-admin location always proxies to 8080; that is not checked.
  - Wordfence's firewall optimization writes <root>/.user.ini with
    auto_prepend_file=<root>/wordfence-waf.php, which overrides the vhost value; the
    controller then only runs if wordfence-waf.php includes it ("Include" option).

Exit status: 0 success (fix-*: changed), 3 fix-*: nothing to change,
2 unexpected structure or other error.
"""
import datetime
import json
import os
import pwd
import re
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from clp_fileops import (open_dir_tree_nofollow, open_regular_nofollow, read_bytes_nofollow,  # noqa: E402
                         read_text_nofollow, safe_atomic_write)

DOMAIN_RE = re.compile(r'^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$')
USER_RE = re.compile(r'^[a-z_][a-z0-9_.-]{0,63}$')
SERVER_RE = re.compile(r'^\s*server\s*\{\s*$')
LISTEN_8080_RE = re.compile(r'^\s*listen\s+(\[::\]:)?8080\b')
LOCATION_ROOT_RE = re.compile(r'^\s*location\s+/\s*\{\s*$')
PLACEHOLDER_RE = re.compile(r'\{\{\s*([a-z0-9_]+)\s*\}\}')
DEFAULT_PROXY_PASS = "http://127.0.0.1:8080"


def fail(msg, code=2):
    sys.stderr.write(msg + "\n")
    sys.exit(code)


def controller_path(user):
    return "/home/%s/.varnish-cache/controller.php" % user


# ------------------------------------------------------------------ vhost
def strip_comment(line):
    """The code part of an nginx line: '#' starts a comment only outside quotes and at the start of a
    token (nginx reads "location ~ ^/a#b {" as a regex containing '#')."""
    quote = None
    i = 0
    while i < len(line):
        c = line[i]
        if quote:
            if c == '\\':
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in ('"', "'"):
            quote = c
        elif c == '#' and (i == 0 or line[i - 1] in ' \t;{}'):
            return line[:i]
        i += 1
    return line


def server_blocks(lines):
    """[(start, end)] of the top-level server blocks."""
    blocks, depth, start = [], 0, None
    for i, line in enumerate(lines):
        code = strip_comment(line)
        if depth == 0 and SERVER_RE.match(code):
            start = i
        depth += code.count('{') - code.count('}')
        if depth == 0 and start is not None and '}' in code:
            blocks.append((start, i))
            start = None
    return blocks


def backend_block(lines):
    """(start, end) of the single 8080 server block."""
    found = [(s, e) for s, e in server_blocks(lines)
             if any(LISTEN_8080_RE.match(l) for l in lines[s:e + 1])]
    if len(found) != 1:
        fail("expected exactly one 8080 server block, found %d" % len(found))
    return found[0]


def php_value_range(lines):
    """(first_value_line, last_value_line) of the PHP_VALUE string in the 8080 block."""
    s, e = backend_block(lines)
    starts = [i for i in range(s, e + 1) if re.match(r'^\s*fastcgi_param\s+PHP_VALUE\s+"\s*$', lines[i])]
    if len(starts) != 1:
        fail("expected exactly one multi-line 'fastcgi_param PHP_VALUE \"' in the 8080 block, found %d" % len(starts))
    for j in range(starts[0] + 1, e + 1):
        if lines[j].rstrip().endswith('";'):
            return starts[0] + 1, j
    fail("unterminated PHP_VALUE")


def vhost_prepend(lines, controller):
    a, b = php_value_range(lines)
    vals = []
    for i in range(a, b + 1):
        m = re.match(r'^\s*auto_prepend_file\s*=\s*([^;"]+)', lines[i])
        if m:
            vals.append(m.group(1).strip())
    if not vals:
        return "absent"
    if vals == [controller]:
        return "present"
    return "other"


def front_location(lines):
    """Lines inside the plain 'location / {' of the single non-8080 server block; None when not found.
    {{placeholders}} (vhost templates) are turned into __clp_ph_<name>__ first so their braces do not count."""
    lines = [PLACEHOLDER_RE.sub(r'__clp_ph_\1__', l) for l in lines]
    found = []
    for s, e in server_blocks(lines):
        if any(LISTEN_8080_RE.match(l) for l in lines[s:e + 1]):
            continue
        locs = [i for i in range(s, e + 1) if LOCATION_ROOT_RE.match(strip_comment(lines[i]))]
        if len(locs) == 1:
            found.append(locs[0])
    if len(found) != 1:
        return None
    depth = 0
    for j in range(found[0], len(lines)):
        code = strip_comment(lines[j])
        depth += code.count('{') - code.count('}')
        if depth == 0:
            return lines[found[0] + 1:j]
    return None


def front_proxy_pass(lines):
    """proxy_pass value of the front-end 'location /'; None when the layout is unexpected."""
    body = front_location(lines)
    if body is None:
        return None
    vals = [m.group(1) for m in (re.match(r'^\s*proxy_pass\s+([^\s;]+)\s*;', l) for l in body) if m]
    return vals[0] if len(vals) == 1 else None


def template_uses_placeholder(template):
    """True when the vhost template's front-end 'location /' has {{varnish_proxy_pass}}."""
    body = front_location((template or "").split("\n"))
    return body is not None and any(l.strip() == "__clp_ph_varnish_proxy_pass__" for l in body)


def port_of(url):
    m = re.match(r'^https?://[^/]+:(\d+)/?$', url or "")
    return m.group(1) if m else "other"


def cmd_fix_vhost(vhost, controller, out):
    with open(vhost, encoding="utf-8") as f:
        lines = f.read().split("\n")
    st = vhost_prepend(lines, controller)
    if st == "present":
        sys.exit(3)
    if st == "other":
        fail("PHP_VALUE already has a different auto_prepend_file; not modified")
    a, b = php_value_range(lines)
    ups = [i for i in range(a, b + 1) if re.match(r'^\s*upload_max_filesize\s*=', lines[i])]
    if len(ups) != 1:
        fail("expected exactly one upload_max_filesize line in PHP_VALUE, found %d" % len(ups))
    i = ups[0]
    if lines[i].rstrip().endswith('";'):
        fail("upload_max_filesize is the last PHP_VALUE line; unexpected layout")
    indent = re.match(r'^(\s*)', lines[i]).group(1)
    lines.insert(i + 1, "%sauto_prepend_file=%s;" % (indent, controller))
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


# ------------------------------------------------------------------ .user.ini / wordfence-waf.php
def read_user_file(path, user):
    """Read a file under /home/<user> without following symlinks; None when it does not exist."""
    if not os.path.lexists(path):
        return None
    return read_text_nofollow(path, user=user)


def userini_prepend(root, user):
    text = read_user_file(os.path.join(root, ".user.ini"), user)
    if text is None:
        return None
    val = None
    for line in text.splitlines():
        line = line.split(';', 1)[0] if line.lstrip().startswith(';') else line
        m = re.match(r'^\s*auto_prepend_file\s*=\s*["\']?([^"\'\s;]*)["\']?\s*(;.*)?$', line)
        if m:
            val = m.group(1)
    return val


def wfwaf_includes(text, controller):
    pat = r'\b(include|require)(_once)?\s*\(?\s*[\'"]%s[\'"]' % re.escape(controller)
    return re.search(pat, text) is not None


def cmd_fix_wfwaf(root, user, backup_dir):
    if not USER_RE.match(user):
        fail("invalid user")
    path = os.path.join(root, "wordfence-waf.php")
    controller = controller_path(user)
    if not os.path.lexists(path):
        fail("%s not found" % path)
    # 以位元組讀寫：CRLF 與非 UTF-8 位元組原樣保留，備份與原檔完全相同
    raw = read_bytes_nofollow(path, user=user)
    text = raw.decode("utf-8", "surrogateescape")
    if wfwaf_includes(text, controller):
        sys.exit(3)
    lines = text.split("\n")
    eol_cr = "\r" if lines and lines[0].endswith("\r") else ""
    if not lines or not lines[0].startswith("<?php"):
        fail("wordfence-waf.php does not start with <?php; not modified")
    idx = [i for i, l in enumerate(lines) if l.startswith("if (file_exists(")]
    if not idx:
        fail("no 'if (file_exists(' line in wordfence-waf.php; not modified")
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    block = [
        "// Added by CLP Helper (%s): load the CloudPanel Varnish cache controller, "
        "same as Wordfence's \"Include\" option" % now,
        "if (file_exists('%s')) {" % controller,
        "\tinclude_once '%s';" % controller,
        "}",
    ]
    block = [l + eol_cr for l in block]
    new_bytes = "\n".join(lines[:idx[0]] + block + lines[idx[0]:]).encode("utf-8", "surrogateescape")

    os.makedirs(backup_dir, mode=0o700, exist_ok=True)
    bak = os.path.join(backup_dir, "wordfence-waf.php")
    bfd = os.open(bak, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(bfd, "wb") as f:
        f.write(raw)
    os.chmod(bak, 0o600)

    php = shutil_which("php")
    if php:
        fd, tmp = tempfile.mkstemp(dir=backup_dir, suffix=".php")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(new_bytes)
            r = subprocess.run([php, "-l", tmp], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        finally:
            os.unlink(tmp)
        if r.returncode != 0:
            fail("php -l failed for the edited wordfence-waf.php; not modified")
    else:
        sys.stderr.write("warning: php not found, skipped php -l\n")

    safe_atomic_write(path, new_bytes, user=user, allow_create=False)


def shutil_which(name):
    for d in os.environ.get("PATH", "/usr/bin:/bin").split(os.pathsep):
        p = os.path.join(d, name)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


# ------------------------------------------------------------------ probe / diagnose
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def probe(domain):
    req = urllib.request.Request("http://127.0.0.1:8080/", headers={
        "Host": domain, "X-Forwarded-Proto": "https", "User-Agent": "clp-helper-varnish-probe"})
    # ProxyHandler({})：本機探測不可經過環境變數 http_proxy 指定的 proxy
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    try:
        resp = opener.open(req, timeout=30)
        headers = resp.headers
    except urllib.error.HTTPError as e:
        headers = e.headers
    except Exception:
        return "error"
    return "yes" if headers.get("X-Cache-Lifetime") else "no"


def site_row(db, domain):
    conn = sqlite3.connect("file:%s?mode=ro" % db, uri=True, timeout=15)
    row = conn.execute("SELECT type, varnish_cache, user, vhost_template FROM site WHERE domain_name = ?",
                       (domain,)).fetchone()
    conn.close()
    return row


def cmd_list(db):
    conn = sqlite3.connect("file:%s?mode=ro" % db, uri=True, timeout=15)
    for (d,) in conn.execute("SELECT domain_name FROM site WHERE type = 'php' ORDER BY domain_name"):
        print(d)
    conn.close()


def cmd_diagnose(db, domain):
    if not DOMAIN_RE.match(domain):
        fail("invalid domain: %s" % domain)
    row = site_row(db, domain)
    if row is None:
        fail("site not found in CloudPanel database: %s" % domain)
    stype, vdb, user = row[0], 1 if row[1] else 0, row[2]
    if not USER_RE.match(user or ""):
        fail("unexpected site user: %r" % user)
    root = "/home/%s/htdocs/%s" % (user, domain)
    controller = controller_path(user)
    out = {"type": stype, "varnish_db": str(vdb), "user": user, "root": root,
           "settings": "-", "front": "-", "vhost": "-", "userini": "-", "wfwaf": "-", "cached": "-"}

    def done(conclusion):
        out["conclusion"] = conclusion
        for k in ("type", "varnish_db", "settings", "front", "vhost", "userini", "wfwaf", "cached", "conclusion",
                  "user", "root"):
            print("%s=%s" % (k, out[k]))
        sys.exit(0)

    if stype != "php":
        done("not-php")

    # 讀取失敗（例如 ~/.varnish-cache 是 symlink）只標示在 settings 欄；Varnish 在 DB 中關閉的網站仍判定為 off-db，
    # 不讓 -check 誤報 problem
    try:
        s_text = read_user_file("/home/%s/.varnish-cache/settings.json" % user, user)
        s_err = False
    except (OSError, ValueError):
        s_text, s_err = None, True
    server = None
    if s_err:
        out["settings"] = "error"
        if vdb != 1:
            done("off-db")
        fail("cannot read /home/%s/.varnish-cache/settings.json" % user)
    if s_text is None:
        out["settings"] = "missing"
    else:
        try:
            s_json = json.loads(s_text)
            if not isinstance(s_json, dict):
                raise ValueError
            out["settings"] = "enabled" if s_json.get("enabled") is True else "disabled"
            if isinstance(s_json.get("server"), str) and s_json["server"].strip("/"):
                server = s_json["server"].strip("/")
        except ValueError:
            out["settings"] = "invalid"
    if vdb != 1:
        done("off-db")
    if out["settings"] != "enabled":
        done("off")

    vhost = "/etc/nginx/sites-enabled/%s.conf" % domain
    if not os.path.isfile(vhost):
        done("disabled-site")
    with open(vhost, encoding="utf-8") as f:
        vlines = f.read().split("\n")
    try:
        out["vhost"] = vhost_prepend(vlines, controller)
    except SystemExit:
        out["vhost"] = "error"
    # same rule as CloudPanel's VarnishProxyPass (see the top of this file)
    front = front_proxy_pass(vlines)
    out["front"] = "error" if front is None else port_of(front)
    front_ok = server is not None and front == "http://%s" % server

    up = userini_prepend(root, user)
    if up is None or up == "":
        out["userini"] = "none"
    elif os.path.basename(up) == "wordfence-waf.php" and os.path.dirname(up) == root:
        out["userini"] = "wordfence"
    else:
        out["userini"] = "other:" + up

    if out["userini"] == "wordfence":
        wtext = read_user_file(os.path.join(root, "wordfence-waf.php"), user)
        if wtext is None:
            out["wfwaf"] = "absent"
        else:
            out["wfwaf"] = "included" if wfwaf_includes(wtext, controller) else "missing"

    out["cached"] = probe(domain)
    if not front_ok:
        # saving the vhost in CloudPanel only helps when it would render the Varnish server
        if server is not None and front == DEFAULT_PROXY_PASS and template_uses_placeholder(row[3]):
            done("save-vhost")
        done("skip-front")
    if out["cached"] == "yes":
        done("ok")
    if out["userini"].startswith("other:"):
        done("skip-other")
    if out["vhost"] in ("error", "other"):
        done("skip-vhost")
    need_vhost = out["vhost"] == "absent"
    need_wf = out["userini"] == "wordfence" and out["wfwaf"] == "missing"
    if out["userini"] == "wordfence" and out["wfwaf"] == "absent":
        done("unknown")
    if need_vhost and need_wf:
        done("fix-both")
    if need_vhost:
        done("fix-vhost")
    if need_wf:
        done("fix-wfwaf")
    done("unknown")


# ------------------------------------------------------------------ on / off (plan 67)
# 前端 proxy_pass 與 8080 區塊 PHP_VALUE 只改這兩處；settings.json 只改 enabled。
NGINX_DIR = os.environ.get("CLP_NGINX_DIR") or "/etc/nginx"
SETTINGS_MAX = 65536
SERVER_WL_RE = re.compile(r'(127\.0\.0\.1|\[::1\]):([1-9][0-9]{0,4})')
LOCAL_PROXY_RE = re.compile(r'http://(127\.0\.0\.1|\[::1\]):([1-9][0-9]{0,4})')
PROXY_LINE_RE = re.compile(r'^(\s*proxy_pass\s+)([^\s;]+)(\s*;)(\s*)$')
OFF_PROXY = "http://127.0.0.1:8080"
WOO_EXCLUDES = ["^/wc-api", "^/wp-json/wc/store", "^/wp-admin", "^/wp-cron.php"]
WOO_PARAMS = ["wc-api", "wc-ajax", "add-to-cart"]
ROOTDIR_RE = re.compile(r'^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$')


def home_file(user, rel):
    """/home/<user>/<rel>（CLP_HOME_DIR 可改基底，與 clp_fileops 相同）"""
    return os.path.join(os.environ.get("CLP_HOME_DIR") or "/home", user, rel)


def norm_server(s):
    """settings.json 的 server 白名單（見方案 2.4）：回傳正規化字串，不符合回傳 None。"""
    if not isinstance(s, str):
        return None
    s = s.strip("/")
    m = SERVER_WL_RE.fullmatch(s)
    if not m:
        return None
    port = int(m.group(2))
    if port > 65535 or port == 8080:
        return None
    return s


def classify_front(cur, server):
    """off | on | varnish | other（依序比對，先符合的就是結果）。"""
    if cur == OFF_PROXY:
        return "off"
    if server and cur == "http://" + server:
        return "on"
    m = LOCAL_PROXY_RE.fullmatch(cur or "")
    if m and 1 <= int(m.group(2)) <= 65535 and int(m.group(2)) != 8080:
        return "varnish"
    return "other"


def braces_balanced(lines):
    depth = 0
    for line in lines:
        code = PLACEHOLDER_RE.sub('x', strip_comment(line))
        depth += code.count('{') - code.count('}')
        if depth < 0:
            return False
    return depth == 0


def front_span(lines):
    """(server_start, server_end, loc_start, loc_end) of the single front 'location /'; None when not found."""
    pl = [PLACEHOLDER_RE.sub(r'__clp_ph_\1__', l) for l in lines]
    found = []
    for s, e in server_blocks(pl):
        if any(LISTEN_8080_RE.match(l) for l in pl[s:e + 1]):
            continue
        locs = [i for i in range(s, e + 1) if LOCATION_ROOT_RE.match(strip_comment(pl[i]))]
        if len(locs) > 1:
            return None
        if len(locs) == 1:
            found.append((s, e, locs[0]))
    if len(found) != 1:
        return None
    s, e, loc = found[0]
    depth = 0
    for j in range(loc, len(pl)):
        code = strip_comment(pl[j])
        depth += code.count('{') - code.count('}')
        if depth == 0:
            return s, e, loc, j
    return None


def front_proxy_line(lines):
    """(index, value) of the one standalone proxy_pass line of the front 'location /'; None otherwise."""
    if not braces_balanced(lines):
        return None
    span = front_span(lines)
    if span is None:
        return None
    _, _, a, b = span
    idx = [i for i in range(a + 1, b) if re.match(r'^\s*proxy_pass\s', strip_comment(lines[i]))]
    if len(idx) != 1:
        return None
    m = PROXY_LINE_RE.match(lines[idx[0]])
    if not m:
        return None
    return idx[0], m.group(2)


def prepend_lines(lines, controller):
    """Indexes of the standalone auto_prepend_file=<controller>; lines of the 8080 PHP_VALUE."""
    a, b = php_value_range(lines)
    pat = re.compile(r'^\s*auto_prepend_file\s*=\s*%s\s*;\s*$' % re.escape(controller))
    return [i for i in range(a, b + 1) if pat.match(lines[i])]


def upload_anchor(lines):
    """Index of the one upload_max_filesize line of PHP_VALUE that is not the last value line; None otherwise."""
    a, b = php_value_range(lines)
    ups = [i for i in range(a, b + 1) if re.match(r'^\s*upload_max_filesize\s*=', lines[i])]
    if len(ups) != 1 or lines[ups[0]].rstrip().endswith('";'):
        return None
    return ups[0]


def _quiet(fn, *args):
    """Run fn; None when it ends with fail() (SystemExit)."""
    saved = sys.stderr
    dn = None
    try:
        dn = open(os.devnull, "w")
        sys.stderr = dn
        return fn(*args)
    except SystemExit:
        return None
    finally:
        sys.stderr = saved
        if dn is not None:
            dn.close()


def locate_vhost(domain):
    """(state, path, disabled): state = ok | ambiguous | symlink | missing."""
    en = os.path.join(NGINX_DIR, "sites-enabled", domain + ".conf")
    av = os.path.join(NGINX_DIR, "sites-available", domain + ".conf")
    e, a = os.path.lexists(en), os.path.lexists(av)
    if e and a:
        return "ambiguous", None, 0
    p = en if e else av if a else None
    if p is None:
        return "missing", None, 0
    if os.path.islink(p):
        return "symlink", p, 0
    if not os.path.isfile(p):
        return "missing", p, 0
    return "ok", p, 0 if e else 1


def read_vhost_lines(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise OSError("not a regular file: %s" % path)
        data = f.read(4 * 1024 * 1024 + 1)
    if len(data) > 4 * 1024 * 1024:
        raise OSError("vhost larger than 4 MiB: %s" % path)
    return data.decode("utf-8").split("\n")


def read_settings(user):
    """(status, obj, raw): status = enabled | disabled | missing | invalid | error.
    One fd: open without following symlinks, fstat on that fd, then read (no stat-then-read race)."""
    path = home_file(user, ".varnish-cache/settings.json")
    try:
        pw = pwd.getpwnam(user)
    except KeyError:
        return "error", None, None
    try:
        fd = open_regular_nofollow(path, user=user)
    except FileNotFoundError:
        return "missing", None, None
    except OSError:
        return "error", None, None
    try:
        st = os.fstat(fd)
        if st.st_uid != pw.pw_uid or st.st_gid != pw.pw_gid or (st.st_mode & 0o7000):
            return "error", None, None
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read(SETTINGS_MAX + 1)
    except OSError:
        return "error", None, None
    finally:
        os.close(fd)
    if len(raw) > SETTINGS_MAX:
        return "error", None, None
    try:
        obj = json.loads(raw.decode("utf-8"))
    except ValueError:
        # UnicodeDecodeError（非 UTF-8）也是 ValueError：與 json 解析失敗一樣視為檔案不可用
        return "error" if not _is_utf8(raw) else "invalid", None, None
    if not isinstance(obj, dict) or not isinstance(obj.get("enabled"), bool):
        return "invalid", None, None
    return ("enabled" if obj["enabled"] else "disabled"), obj, raw


def _is_utf8(raw):
    try:
        raw.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def settings_text(obj):
    """Same format as clp-varnish-excludes.sh: indent 4, '/' escaped, ensure_ascii, trailing newline."""
    return json.dumps(obj, indent=4).replace("/", "\\/") + "\n"


def woo_state(user, root_dir):
    """no | yes | symlink | error: is <root>/wp-content/plugins/woocommerce a directory (not followed)."""
    abs_prefix = "/home/%s/htdocs/" % user
    if root_dir.startswith(abs_prefix):
        root_dir = root_dir[len(abs_prefix):]
    if not ROOTDIR_RE.match(root_dir) or any(p in ("", ".", "..") for p in root_dir.split("/")):
        return "error"
    base_home = os.path.realpath(os.environ.get("CLP_HOME_DIR") or "/home").rstrip("/")
    home_user_dir = "%s/%s" % (base_home, user)
    target_dir = "%s/htdocs/%s/wp-content/plugins" % (home_user_dir, root_dir)
    try:
        dfd, fds = open_dir_tree_nofollow(home_user_dir, target_dir)
    except FileNotFoundError:
        return "no"
    except OSError:
        return "error"
    try:
        try:
            st = os.stat("woocommerce", dir_fd=dfd, follow_symlinks=False)
        except FileNotFoundError:
            return "no"
        except OSError:
            return "error"
        if stat.S_ISLNK(st.st_mode):
            return "symlink"
        return "yes" if stat.S_ISDIR(st.st_mode) else "error"
    finally:
        for fd in reversed(fds):
            try:
                os.close(fd)
            except OSError:
                pass


def controller_state(user):
    """ok | symlink | missing | error: ~/.varnish-cache/controller.php, parents opened with O_NOFOLLOW (clp_fileops)."""
    base_home = os.path.realpath(os.environ.get("CLP_HOME_DIR") or "/home").rstrip("/")
    home_user_dir = "%s/%s" % (base_home, user)
    try:
        dfd, fds = open_dir_tree_nofollow(home_user_dir, home_user_dir + "/.varnish-cache")
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "error"
    try:
        try:
            st = os.stat("controller.php", dir_fd=dfd, follow_symlinks=False)
        except FileNotFoundError:
            return "missing"
        except OSError:
            return "error"
        if stat.S_ISLNK(st.st_mode):
            return "symlink"
        return "ok" if stat.S_ISREG(st.st_mode) else "missing"
    finally:
        for fd in reversed(fds):
            try:
                os.close(fd)
            except OSError:
                pass


def tcp_open(server):
    host, _, port = server.rpartition(":")
    host = host.strip("[]")
    fam = socket.AF_INET6 if ":" in host else socket.AF_INET
    s = None
    try:
        s = socket.socket(fam, socket.SOCK_STREAM)
        s.settimeout(3)
        return s.connect_ex((host, int(port))) == 0
    except (OSError, ValueError):
        return False
    finally:
        if s is not None:
            s.close()


def cmd_inspect(db, domain):
    if not DOMAIN_RE.match(domain):
        fail("invalid domain: %s" % domain)
    conn = sqlite3.connect("file:%s?mode=ro" % db, uri=True, timeout=15)
    try:
        row = conn.execute("SELECT type, varnish_cache, user, vhost_template, root_directory FROM site "
                           "WHERE domain_name = ?", (domain,)).fetchone()
        others = {d.lower() for (d,) in conn.execute("SELECT domain_name FROM site WHERE domain_name != ?", (domain,))}
    finally:
        conn.close()
    if row is None:
        fail("site not found in CloudPanel database: %s" % domain)
    stype, vdb, user, template, root_dir = row[0], 1 if row[1] else 0, row[2], row[3] or "", row[4] or ""
    if not USER_RE.match(user or ""):
        fail("unexpected site user: %r" % user)
    out = {"type": stype, "varnish_db": str(vdb), "user": user, "vhost": "-", "vhost_path": "-", "disabled": "0",
           "settings": "-", "server": "-", "server_ok": "0", "listen": "-", "controller": "-", "front": "-",
           "prepend": "-", "anchor_front": "0", "anchor_insert": "0", "anchor_remove": "0",
           "tpl_varnish": "0", "tpl_php_settings": "0", "tpl_hardcoded": "0", "server_names": domain.lower(),
           "httpauth_path": "0", "woo": "-", "woo_rules": "-", "woo_missing": "-"}
    order = list(out.keys())

    def done():
        for k in order:
            print("%s=%s" % (k, out[k]))
        sys.exit(0)

    if stype != "php" or vdb != 1:
        done()

    # settings.json
    status, obj, _raw = read_settings(user)
    out["settings"] = status
    server = None
    if obj is not None:
        server = norm_server(obj.get("server"))
        if server:
            out["server"], out["server_ok"] = server, "1"
            out["listen"] = "open" if tcp_open(server) else "closed"
    # controller.php
    out["controller"] = controller_state(user)
    # template
    out["tpl_varnish"] = "1" if template_uses_placeholder(template) else "0"
    out["tpl_php_settings"] = "1" if re.search(r'\{\{\s*php_settings\s*\}\}', template) else "0"
    hard = re.search(r'auto_prepend_file', template) is not None
    for m in re.finditer(r'proxy_pass\s+https?://(?:127\.0\.0\.1|\[::1\]):([0-9]+)', template):
        if m.group(1) != "8080":
            hard = True
    out["tpl_hardcoded"] = "1" if hard else "0"
    # vhost
    state, path, disabled = locate_vhost(domain)
    out["vhost"], out["disabled"] = state, str(disabled)
    if path:
        out["vhost_path"] = path
    lines = None
    if state == "ok":
        try:
            lines = read_vhost_lines(path)
        except (OSError, ValueError):
            out["vhost"] = "unreadable"
    if lines is not None:
        controller = controller_path(user)
        fl = front_proxy_line(lines)
        if fl is None:
            out["front"] = "error"
        else:
            out["anchor_front"] = "1"
            out["front"] = classify_front(fl[1], server)
        pst = _quiet(vhost_prepend, lines, controller)
        out["prepend"] = {"absent": "none", "present": "controller", "other": "other"}.get(pst, "error")
        if pst is not None:
            out["anchor_insert"] = "1" if upload_anchor(lines) is not None else "0"
            out["anchor_remove"] = "1" if len(prepend_lines(lines, controller)) == 1 else "0"
        names = []
        span = front_span(lines) if braces_balanced(lines) else None
        if span:
            for i in range(span[0], span[1] + 1):
                m = re.match(r'^\s*server_name\s+([^;]+);', strip_comment(lines[i]))
                if m:
                    for tok in m.group(1).split():
                        tok = tok.lower()
                        if DOMAIN_RE.match(tok) and tok not in others and tok not in names:
                            names.append(tok)
        if names:
            out["server_names"] = ",".join(names)
        if any(l.strip().startswith("# --- CLP HTTPAUTH PATH:") for l in lines):
            out["httpauth_path"] = "1"
    # WooCommerce rules
    out["woo"] = woo_state(user, root_dir)
    if out["woo"] == "yes":
        if obj is None:
            out["woo_rules"] = "error"
        else:
            ex, pa = obj.get("excludes", []), obj.get("excludedParams", [])
            if (not isinstance(ex, list) or not isinstance(pa, list)
                    or not all(isinstance(x, str) for x in ex + pa)):
                out["woo_rules"] = "badtype"
            else:
                have = {x.strip() for x in ex}
                miss = [x for x in WOO_EXCLUDES if x not in have] + [x for x in WOO_PARAMS if x not in pa]
                out["woo_rules"] = "missing" if miss else "ok"
                if miss:
                    out["woo_missing"] = ",".join(miss)
    done()


def cmd_set_vhost(vhost, mode, server, controller, out):
    if mode not in ("on", "off"):
        fail("mode must be on or off")
    cm = re.fullmatch(r'/home/([^/]+)/\.varnish-cache/controller\.php', controller)
    if not cm or not USER_RE.match(cm.group(1)):
        fail("invalid controller path")
    try:
        lines = read_vhost_lines(vhost)
    except (OSError, UnicodeDecodeError) as exc:
        fail("cannot read the vhost: %s" % exc)
    if not braces_balanced(lines):
        fail("unbalanced braces in the vhost; not modified")
    fl = front_proxy_line(lines)
    if fl is None:
        fail("expected exactly one standalone proxy_pass in the front 'location /'; not modified")
    pi, cur = fl
    changed = []
    if mode == "on":
        srv = norm_server(server)
        if srv is None:
            fail("server is not allowed: %r" % server)
        target = "http://" + srv
        if classify_front(cur, srv) not in ("off", "on"):
            fail("front-end proxy_pass is %s; not modified" % cur)
    else:
        target = OFF_PROXY
        if classify_front(cur, None) not in ("off", "varnish"):
            fail("front-end proxy_pass is %s; not modified" % cur)
    if cur != target:
        m = PROXY_LINE_RE.match(lines[pi])
        lines[pi] = m.group(1) + target + m.group(3) + m.group(4)
        changed.append("proxy")
    # PHP_VALUE
    pst = vhost_prepend(lines, controller)
    if pst == "other":
        fail("PHP_VALUE already has a different auto_prepend_file; not modified")
    if mode == "on" and pst == "absent":
        i = upload_anchor(lines)
        if i is None:
            fail("expected exactly one upload_max_filesize line in PHP_VALUE that is not the last line; not modified")
        indent = re.match(r'^(\s*)', lines[i]).group(1)
        lines.insert(i + 1, "%sauto_prepend_file=%s;" % (indent, controller))
        changed.append("prepend")
    elif mode == "off" and pst == "present":
        idx = prepend_lines(lines, controller)
        if len(idx) != 1:
            fail("the auto_prepend_file line is not on a line of its own; not modified")
        del lines[idx[0]]
        changed.append("prepend")
    if not changed:
        sys.exit(3)
    if not braces_balanced(lines):
        fail("internal error: unbalanced braces after the edit")
    # re-check the result
    fl2 = front_proxy_line(lines)
    if fl2 is None or fl2[1] != target:
        fail("internal error: front-end proxy_pass check failed after the edit")
    want = "present" if mode == "on" else "absent"
    if vhost_prepend(lines, controller) != want:
        fail("internal error: auto_prepend_file check failed after the edit")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(",".join(changed))


def cmd_set_enabled(user, value, backup_dir):
    if not USER_RE.match(user):
        fail("invalid user")
    if value not in ("true", "false"):
        fail("value must be true or false")
    want = value == "true"
    status, obj, raw = read_settings(user)
    if obj is None:
        fail("settings.json is %s; not modified" % status)
    if obj["enabled"] is want:
        sys.exit(3)
    bak = os.path.join(backup_dir, "settings.json")
    bfd = os.open(bak, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(bfd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    obj["enabled"] = want
    path = home_file(user, ".varnish-cache/settings.json")
    safe_atomic_write(path, settings_text(obj).encode("utf-8"), user=user, allow_create=False)
    status2, obj2, _ = read_settings(user)
    if obj2 is None or obj2["enabled"] is not want:
        fail("settings.json check failed after writing (%s)" % status2)


def cmd_restore_settings(user, backup_file):
    if not USER_RE.match(user):
        fail("invalid user")
    fd = os.open(backup_file, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            fail("backup is not a regular file")
        raw = f.read(SETTINGS_MAX + 1)
    if len(raw) > SETTINGS_MAX:
        fail("backup larger than 64 KB")
    safe_atomic_write(home_file(user, ".varnish-cache/settings.json"), raw, user=user, allow_create=False)


def _varnish_request(server, domain):
    """('down', None) | ('ok', headers)"""
    req = urllib.request.Request("http://%s/" % server, headers={
        "Host": domain, "X-Forwarded-Proto": "https", "User-Agent": "clp-helper-varnish-probe"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    try:
        resp = opener.open(req, timeout=30)
        resp.read(65536)
        return "ok", resp.headers
    except urllib.error.HTTPError as e:
        if e.code in (502, 503):
            return "down", None
        return "ok", e.headers
    except Exception:
        return "down", None


def probe_varnish(domain, server):
    import time
    st, _h = _varnish_request(server, domain)
    if st == "down":
        return "down"
    time.sleep(1)
    st, h = _varnish_request(server, domain)
    if st == "down":
        return "down"
    ids = re.findall(r'[0-9]+', h.get("X-Varnish", "") or "")
    try:
        age = int((h.get("Age", "0") or "0").strip())
    except ValueError:
        age = 0
    # CloudPanel 預設的 VCL 把 Age 改名成 X-Cache-Age 並移除 X-Varnish，所以也看 X-Cache-Age
    try:
        xage = int((h.get("X-Cache-Age", "0") or "0").strip())
    except ValueError:
        xage = 0
    return "hit" if len(ids) >= 2 or age > 0 or xage > 0 else "miss"


def main(argv):
    if len(argv) < 2:
        fail(__doc__)
    cmd, args = argv[1], argv[2:]
    if cmd == "list" and len(args) == 1:
        cmd_list(*args)
    elif cmd == "diagnose" and len(args) == 2:
        cmd_diagnose(*args)
    elif cmd == "fix-vhost" and len(args) == 3:
        cmd_fix_vhost(*args)
    elif cmd == "fix-wfwaf" and len(args) == 3:
        cmd_fix_wfwaf(*args)
    elif cmd == "inspect" and len(args) == 2:
        cmd_inspect(*args)
    elif cmd == "set-vhost" and len(args) == 5:
        cmd_set_vhost(*args)
    elif cmd == "set-enabled" and len(args) == 3:
        cmd_set_enabled(*args)
    elif cmd == "restore-settings" and len(args) == 2:
        cmd_restore_settings(*args)
    elif cmd == "probe-varnish" and len(args) == 2:
        if not DOMAIN_RE.match(args[0]) or norm_server(args[1]) is None:
            fail("invalid domain or server")
        print(probe_varnish(args[0], norm_server(args[1])))
    elif cmd == "probe" and len(args) == 1:
        if not DOMAIN_RE.match(args[0]):
            fail("invalid domain")
        print(probe(args[0]))
    else:
        fail(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv)
    except (OSError, ValueError, sqlite3.Error) as e:
        # 非 UTF-8 的 vhost（UnicodeDecodeError 是 ValueError）、鎖住或損壞的 db.sq3：顯示一行錯誤，不印出 traceback
        fail("error: %s" % e)
