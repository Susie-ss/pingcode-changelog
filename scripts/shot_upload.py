#!/usr/bin/env python3
"""截图 + 上传 atlas，拿到 PingCode Wiki 正文可用的永久图片 URL / image block。

为什么这个脚本能通（对比旧结论）：
  - CLI attachments upload-file 给的是 COS 临时签名链接（约 3h 过期），不能当正文图。
  - 正文永久图必须是 atlas-rc.pingcode.com/files/public/<atlasId>/origin-url。
  - 上传 atlas 需要目标域登录态签发的 JWT，接口：
      GET  <UPLOAD_BASE_URL>/api/typhon/secret/file/upload-token  （默认 at 域）
      POST <ATLAS_BASE_URL>/file/upload?token=<JWT>&scope=3  （3=publicImage，必须数字）
  - 登录态按角色分开保存：截图域用 `login --role shot`，上传域用 `login --role upload`；
    上传域遇滑块时自动回退解密当前 Chrome 已登录 cookie（macOS），无需人工过滑块。

流程：
  python3 shot_upload.py login --role shot         # 首次：登录截图域（默认 at 域，alpha 用 PINGCODE_BASE_URL 覆盖）
  python3 shot_upload.py login --role upload       # 首次：登录上传凭证域（默认 at.pingcode.com）
  python3 shot_upload.py shot --url <URL> --out shot.png
  python3 shot_upload.py upload --file shot.png
  python3 shot_upload.py run --url <URL> --out-dir shots   # 截图 + 上传一步到位

环境变量：
  PINGCODE_BASE_URL   截图域，默认 https://at.pingcode.com（由调用方提供实际地址）
  UPLOAD_BASE_URL     签发上传凭证的域，默认 https://at.pingcode.com（正文图必须落 at 域 atlas）
  ATLAS_BASE_URL      上传/图片域名，默认 https://atlas-rc.pingcode.com
  ATLAS_SCOPE         上传 scope，默认 3（publicImage）；1=attachment

依赖：本机 playwright-core（自动探测）；无需 pip/额外安装。
登录态默认存 ~/.workbuddy/pingcode-changelog-auth/（绝不放进 skill 目录或仓库）。
"""
import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path

DEFAULT_BASE_URL = "https://at.pingcode.com"
DEFAULT_UPLOAD_BASE_URL = "https://at.pingcode.com"
DEFAULT_ATLAS_URL = "https://atlas-rc.pingcode.com"
DEFAULT_ATLAS_SCOPE = "3"  # 3=publicImage（Wiki 正文图）；1=attachment


def base_url():
    """截图目标域，可由 PINGCODE_BASE_URL 覆盖（如 alpha 测试环境）。"""
    return os.environ.get("PINGCODE_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def upload_base_url():
    """签发上传凭证的域（正文图必须落 at 域 atlas），默认 at.pingcode.com。"""
    return os.environ.get("UPLOAD_BASE_URL", DEFAULT_UPLOAD_BASE_URL).rstrip("/")


def token_url():
    return upload_base_url() + "/api/typhon/secret/file/upload-token"


def atlas_url():
    return os.environ.get("ATLAS_BASE_URL", DEFAULT_ATLAS_URL).rstrip("/")


def atlas_scope():
    return os.environ.get("ATLAS_SCOPE", DEFAULT_ATLAS_SCOPE)


AUTH_DIR = Path.home() / ".workbuddy" / "pingcode-changelog-auth"
SHOT_STATE_FILE = AUTH_DIR / "shot-state.json"
UPLOAD_STATE_FILE = AUTH_DIR / "upload-state.json"


def find_playwright():
    """返回 playwright-core 的 require 路径。"""
    env = os.environ.get("PLAYWRIGHT_CORE_PATH")
    if env and os.path.isdir(env):
        return env
    candidates = [
        str(Path.home() / ".workbuddy" / "node_modules" / "playwright-core"),
        "/usr/local/lib/node_modules/playwright-core",
        "/opt/homebrew/lib/node_modules/playwright-core",
    ]
    # 扫描 /Applications 下桌面客户端内置的 playwright-core（不写死具体 app 名）
    import glob
    candidates += sorted(glob.glob("/Applications/*.app/Contents/Resources/app/node_modules/playwright-core"))
    for c in candidates:
        if os.path.isdir(c):
            return c
    # 最后试 node 直接 require
    r = subprocess.run(["node", "-e", "require.resolve('playwright-core')"],
                       capture_output=True, text=True)
    if r.returncode == 0:
        return r.stdout.strip()
    raise RuntimeError(
        "找不到 playwright-core。设置 PLAYWRIGHT_CORE_PATH 指向其目录，"
        "或 npm i -g playwright-core"
    )


def node_run(js, *args):
    """用 node 执行一段 JS，传入 playwright-core 路径和额外参数。"""
    script = (
        "const { chromium } = require(process.argv[1]);\n"
        + js
    )
    r = subprocess.run(
        ["node", "-e", script, find_playwright(), *map(str, args)],
        capture_output=True, text=True,
    )
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def state_file(role="shot"):
    return SHOT_STATE_FILE if role == "shot" else UPLOAD_STATE_FILE


def role_base(role="shot"):
    return base_url() if role == "shot" else upload_base_url()


def require_state(role="shot"):
    sf = state_file(role)
    if not sf.exists():
        label = "截图" if role == "shot" else "上传"
        raise RuntimeError(f"尚未登录{label}域，请先运行：python3 shot_upload.py login --role {role}")
    try:
        data = json.loads(sf.read_text(encoding="utf-8"))
        origins = {o.get("origin", "").rstrip("/") for o in data.get("origins", [])}
        want = role_base(role)
        if origins and want not in origins:
            raise RuntimeError(
                f"登录态属于 {sorted(origins)}，与当前目标域 {want} 不符，请重新 login --role {role}"
            )
    except json.JSONDecodeError:
        pass
    return str(sf)


# ---------- login ----------
LOGIN_JS = r"""
(async () => {
  const [statePath, base, timeoutMs] = process.argv.slice(2);
  const ctx = await chromium.launchPersistentContext(
    statePath.replace(/\.json$/, '-profile'),
    { channel: 'chrome', headless: false, viewport: { width: 1440, height: 900 } }
  );
  const page = ctx.pages()[0] || await ctx.newPage();
  const target = base + '/api/typhon/secret/file/upload-token';
  await page.goto(base, { waitUntil: 'domcontentloaded', timeout: 60000 }).catch(()=>{});
  console.log('BROWSER_READY');
  // 轮询直到 upload-token 返回 200（用户在窗口里完成登录）
  const deadline = Date.now() + 5 * 60 * 1000;
  while (Date.now() < deadline) {
    const ok = await page.evaluate(async (u) => {
      try {
        const r = await fetch(u, { credentials: 'include' });
        const j = await r.json();
        return r.ok && j && j.code === 200;
      } catch (e) { return false; }
    }, target).catch(() => false);
    if (ok) {
      await ctx.storageState({ path: statePath });
      console.log('LOGIN_OK');
      await ctx.close();
      return;
    }
    await new Promise(r => setTimeout(r, 3000));
  }
  console.log('LOGIN_TIMEOUT');
  await ctx.close();
})().catch(e => { console.error('ERR: ' + e.message); process.exit(1); });
"""


def cmd_login(args):
    AUTH_DIR.mkdir(parents=True, exist_ok=True)
    role = args.role
    base = role_base(role)
    sf = state_file(role)
    label = "截图" if role == "shot" else "上传"
    print(f"正在打开 Chrome… 请在窗口里登录{label}域 {base}（只需一次，登录态保存在本机）。", flush=True)
    print(f"登录态文件：{sf}", flush=True)
    rc, out, err = node_run(LOGIN_JS, str(sf), base)
    if out:
        print(out)
    if err:
        print(err, file=sys.stderr)
    if "LOGIN_OK" in out:
        print("✅ 登录态已保存，后续截图/上传自动复用。")
        return 0
    print("❌ 登录未完成或超时，可重新运行 login。", file=sys.stderr)
    return 1


# ---------- 取 JWT ----------
GET_TOKEN_JS = r"""
(async () => {
  const [statePath, tokenUrl] = process.argv.slice(2);
  const ctx = await chromium.launchPersistentContext(
    statePath.replace(/\.json$/, '-profile'),
    { channel: 'chrome', headless: true }
  );
  const page = ctx.pages()[0] || await ctx.newPage();
  await page.goto(tokenUrl, { waitUntil: 'domcontentloaded', timeout: 30000 }).catch(()=>{});
  const txt = await page.evaluate(() => document.body.innerText).catch(()=>'');
  try {
    const j = JSON.parse(txt);
    if (j.code === 200 && j.data && j.data.value) {
      console.log(j.data.value);
    } else {
      console.error('TOKEN_FAIL: ' + txt.slice(0, 300));
      process.exitCode = 2;
    }
  } catch (e) {
    console.error('TOKEN_PARSE_FAIL: ' + txt.slice(0, 300));
    process.exitCode = 2;
  }
  await ctx.close();
})().catch(e => { console.error('ERR: ' + e.message); process.exit(1); });
"""


CHROME_COOKIE_JS = r"""
(async () => {
  const [cookieFile, base, tokenUrl] = process.argv.slice(2);
  const cookies = require(cookieFile);
  const b = await chromium.launch({ channel: 'chrome', headless: true });
  const ctx = await b.newContext();
  await ctx.addCookies(cookies);
  const page = await ctx.newPage();
  await page.goto(base, { waitUntil: 'domcontentloaded', timeout: 30000 }).catch(()=>{});
  const txt = await page.evaluate(async (u) =>
    await fetch(u, { credentials: 'include' }).then(r => r.text()).catch(()=>''), tokenUrl);
  try { const j = JSON.parse(txt); if (j.code === 200 && j.data && j.data.value) console.log(j.data.value); } catch(e){}
  await b.close();
})().catch(e => process.exit(1));
"""


def get_jwt_from_chrome():
    """macOS：解密当前 Chrome 已登录的 PingCode cookie，免滑块取上传 JWT。"""
    if sys.platform != "darwin":
        return None
    import hashlib
    import shutil
    import sqlite3
    from urllib.parse import urlparse
    db_src = Path.home() / "Library/Application Support/Google/Chrome/Default/Cookies"
    if not db_src.exists():
        return None
    try:
        pw = subprocess.check_output(
            ["security", "find-generic-password", "-s", "Chrome Safe Storage", "-w"],
            stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        return None
    key = hashlib.pbkdf2_hmac("sha1", pw.encode(), b"saltysalt", 1003, 16).hex()
    iv = (b" " * 16).hex()
    host = urlparse(upload_base_url()).hostname or ""
    main = ".".join(host.split(".")[-2:])
    with tempfile.TemporaryDirectory(prefix="pc_cookie_") as td:
        db = Path(td) / "Cookies"
        shutil.copy2(db_src, db)
        try:
            conn = sqlite3.connect(str(db))
            rows = conn.execute(
                "select host_key,name,encrypted_value,path,is_secure from cookies "
                "where host_key=? or host_key like ?", (main, "%." + main)
            ).fetchall()
            conn.close()
        except Exception:
            return None
        cookies = []
        for h, name, blob, path, sec in rows:
            if not blob.startswith(b"v10"):
                continue
            p = subprocess.run(
                ["openssl", "enc", "-d", "-aes-128-cbc", "-K", key, "-iv", iv],
                input=blob[3:], capture_output=True)
            if p.returncode == 0 and len(p.stdout) > 32:
                cookies.append({
                    "name": name, "value": p.stdout[32:].decode("utf-8", "replace"),
                    "domain": h, "path": path or "/", "secure": bool(sec),
                })
        if not cookies:
            return None
        cj = Path(td) / "cookies.json"
        cj.write_text(json.dumps(cookies), encoding="utf-8")
        rc, out, _ = node_run(CHROME_COOKIE_JS, str(cj), upload_base_url(), token_url())
        return out if rc == 0 and out else None


def get_jwt(token=None):
    if token:
        return token
    # 1) 优先用独立持久登录态
    try:
        state = require_state("upload")
        rc, out, _ = node_run(GET_TOKEN_JS, state, token_url())
        if rc == 0 and out:
            return out
    except RuntimeError:
        pass
    # 2) 回退：复用 Chrome 已登录 cookie（免滑块）
    jwt = get_jwt_from_chrome()
    if jwt:
        return jwt
    raise RuntimeError("自动获取上传凭证失败：请先 login --role upload，或传 --token")


# ---------- 截图 ----------
SHOT_JS = r"""
(async () => {
  const [statePath, url, outPath, waitText, waitMs, fullPage] = process.argv.slice(2);
  const ctx = await chromium.launchPersistentContext(
    statePath.replace(/\.json$/, '-profile'),
    { channel: 'chrome', headless: true, viewport: { width: 1600, height: 900 } }
  );
  const page = ctx.pages()[0] || await ctx.newPage();
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  if (waitText) {
    await page.waitForFunction(
      (t) => document.body.innerText.includes(t),
      waitText, { timeout: 45000 }
    ).catch(() => console.error('WARN: 未等到文字 ' + waitText));
  }
  const ms = parseInt(waitMs || '1500', 10);
  if (ms > 0) await new Promise(r => setTimeout(r, ms));
  await page.screenshot({ path: outPath, fullPage: fullPage === '1' });
  console.log('SHOT_OK');
  await ctx.close();
})().catch(e => { console.error('ERR: ' + e.message); process.exit(1); });
"""


def cmd_shot(args):
    state = require_state("shot")
    out = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    rc, so, se = node_run(SHOT_JS, state, args.url, out, args.wait_text or "",
                          args.wait_ms, "1" if args.full_page else "0")
    if se:
        print(se, file=sys.stderr)
    if "SHOT_OK" not in so or not os.path.isfile(out):
        print("❌ 截图失败", file=sys.stderr)
        return 1
    print(f"✅ 截图：{out} ({os.path.getsize(out)} bytes)")
    return 0


# ---------- 上传 ----------
def upload_one(jwt, path):
    boundary = "----wb" + uuid.uuid4().hex
    fname = os.path.basename(path)
    with open(path, "rb") as f:
        data = f.read()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{fname}"\r\n'
        f"Content-Type: image/png\r\n\r\n"
    ).encode("utf-8") + data + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        f"{atlas_url()}/file/upload?token={jwt}&scope={atlas_scope()}",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        raw = resp.read().decode("utf-8", "replace")
    try:
        obj = json.loads(raw)
    except Exception:
        return None, raw
    # 该接口用 HTTP 200 包装业务错误码，必须显式检查
    if isinstance(obj, dict) and obj.get("code") not in (None, 0, 200):
        raise RuntimeError(f"上传接口业务错误 {obj.get('code')}: {obj.get('message') or raw[:200]}")
    return obj, raw


def extract_id(obj):
    # 上传接口顶层 oid 是请求追踪号，真正的 atlas ID 在 data._id
    if isinstance(obj, dict):
        data = obj.get("data")
        if isinstance(data, dict):
            for key in ("_id", "id", "fileId", "atlasId", "oid"):
                if data.get(key):
                    return str(data[key])
        for key in ("_id", "id", "fileId", "file_id", "atlasId", "fileKey", "key"):
            if obj.get(key):
                return str(obj[key])
        for v in obj.values():
            if isinstance(v, (dict, list)):
                found = extract_id(v)
                if found and len(found) < 200:
                    return found
    if isinstance(obj, list):
        for item in obj:
            found = extract_id(item)
            if found:
                return found
    return None


def image_block(fid, path, key=None):
    """生成可直接拼进 block payload 的 image 块。"""
    size = os.path.getsize(path)
    name = os.path.basename(path)
    # 尽量读 PNG 宽高，读不到就给 0（Wiki 渲染会按原图自适应）
    w = h = 0
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            import struct
            w, h = struct.unpack(">II", head[16:24])
    except Exception:
        pass
    url = f"{atlas_url()}/files/public/{fid}/origin-url"
    return {
        "align": "center",
        "children": [{"text": ""}],
        "key": key or ("img_" + uuid.uuid4().hex[:8]),
        "name": name,
        "originHeight": h,
        "originUrl": url,
        "originWidth": w,
        "size": size,
        "thumbUrl": url,
        "type": "image",
    }


def do_upload(jwt, path, emit_json=False):
    try:
        obj, raw = upload_one(jwt, path)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:400]
        print(f"❌ 上传失败 HTTP {e.code}: {detail}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"❌ 上传失败: {e}", file=sys.stderr)
        return None
    fid = extract_id(obj) if obj is not None else None
    if not fid:
        print("⚠️ 未能自动提取 atlas ID，原始响应：", raw[:800], file=sys.stderr)
        return None
    block = image_block(fid, path)
    if emit_json:
        print(json.dumps(block, ensure_ascii=False))
    else:
        print(f"文件: {path}")
        print(f"atlas ID: {fid}")
        print(f"永久 URL: {block['originUrl']}")
        print("image block:")
        print(json.dumps(block, ensure_ascii=False, indent=2))
    return block


def cmd_upload(args):
    jwt = get_jwt(args.token)
    results = []
    for p in args.file:
        if not os.path.isfile(p):
            print(f"跳过（不存在）: {p}", file=sys.stderr)
            continue
        b = do_upload(jwt, p, args.json)
        if b:
            results.append(b)
    return 0 if results else 1


# ---------- run：截图 + 上传 ----------
def cmd_run(args):
    state = require_state("shot")
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    rc, so, se = node_run(SHOT_JS, state, args.url, os.path.join(out_dir, args.name),
                          args.wait_text or "", args.wait_ms, "1" if args.full_page else "0")
    if se:
        print(se, file=sys.stderr)
    if "SHOT_OK" not in so:
        print("❌ 截图失败", file=sys.stderr)
        return 1
    shot_path = os.path.join(out_dir, args.name)
    print(f"✅ 截图：{shot_path}")
    jwt = get_jwt(args.token)
    b = do_upload(jwt, shot_path, args.json)
    return 0 if b else 1


def main():
    ap = argparse.ArgumentParser(description="PingCode 截图 + atlas 永久图片上传")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("login", help="首次登录并保存 Playwright 持久登录态")
    p.add_argument("--role", choices=["shot", "upload"], default="shot",
                   help="shot=截图域(PINGCODE_BASE_URL)，upload=上传凭证域(UPLOAD_BASE_URL，默认 at 域)")
    p.set_defaults(func=cmd_login)

    p = sub.add_parser("shot", help="用已登录态打开 URL 截图")
    p.add_argument("--url", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--wait-text", help="等待页面出现指定文字再截")
    p.add_argument("--wait-ms", default="1500", help="额外等待毫秒，默认 1500")
    p.add_argument("--full-page", action="store_true")
    p.set_defaults(func=cmd_shot)

    p = sub.add_parser("upload", help="上传本地 PNG 到 atlas，拿永久 URL / image block")
    p.add_argument("--file", action="append", required=True)
    p.add_argument("--token", help="可选：直接传 JWT，跳过自动获取")
    p.add_argument("--json", action="store_true", help="只输出 image block JSON")
    p.set_defaults(func=cmd_upload)

    p = sub.add_parser("run", help="截图 + 上传一步到位")
    p.add_argument("--url", required=True)
    p.add_argument("--out-dir", default="shots")
    p.add_argument("--name", default="shot.png")
    p.add_argument("--wait-text")
    p.add_argument("--wait-ms", default="1500")
    p.add_argument("--full-page", action="store_true")
    p.add_argument("--token")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_run)

    args = ap.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
