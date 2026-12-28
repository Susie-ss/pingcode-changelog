#!/usr/bin/env python3
"""【可选，默认不用】半自动上传本地 PNG 到 PingCode atlas，拿永久图片 URL。

用户已确认截图走「编辑器手动上传」，本脚本仅作为想省事时的备选：
只需从已登录浏览器复制一次上传凭证 JWT，即可批量上传多张 PNG，免去逐张点编辑器选文件。

拿 JWT 的方法（用户手动，一次即可）：
  在已登录 at 域的浏览器打开：
    https://at.pingcode.com/api/typhon/secret/file/upload-token
  返回 JSON 里 data.value 就是 JWT，整段复制。

用法：
  python3 upload_image.py --token '<JWT>' --file /path/to/shot.png
  python3 upload_image.py --token '<JWT>' --file a.png --file b.png   # 批量

输出：每张图的 atlas 文件 ID 与永久 URL（https://atlas-rc.pingcode.com/files/public/<id>/origin-url）。
若响应结构与预期不同，脚本会原样打印，据实际响应提取 ID 即可。

注意：
  - 域名必须是 atlas-rc.pingcode.com。
  - JWT 可能较长，用单引号包住整段，避免 shell 截断。
  - token 有时效，过期重新去浏览器复制。
"""
import argparse, json, sys, urllib.request, uuid, os

UPLOAD_TPL = "https://atlas-rc.pingcode.com/file/upload?token={token}&scope=3"


def upload_one(token, path):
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
        UPLOAD_TPL.format(token=token),
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read().decode("utf-8", "replace")
    try:
        return json.loads(raw)
    except Exception:
        return {"_raw": raw}


def extract_id(obj):
    # 顶层 oid 是请求追踪号，真正的 atlas ID 在 data._id
    if isinstance(obj, dict):
        d = obj.get("data")
        if isinstance(d, dict):
            for key in ("_id", "id", "fileId", "atlasId"):
                if d.get(key):
                    return str(d[key])
        for key in ("_id", "id", "fileId", "file_id", "atlasId"):
            if obj.get(key):
                return str(obj[key])
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", required=True)
    ap.add_argument("--file", action="append", required=True)
    args = ap.parse_args()

    for path in args.file:
        if not os.path.isfile(path):
            print(f"跳过（文件不存在）: {path}", file=sys.stderr)
            continue
        print(f"\n=== {path} ===")
        try:
            obj = upload_one(args.token, path)
        except Exception as e:
            print(f"上传失败: {e}", file=sys.stderr)
            continue
        print("响应:", json.dumps(obj, ensure_ascii=False)[:1000])
        fid = extract_id(obj)
        if fid:
            print(f"atlas ID: {fid}")
            print(f"永久 URL: https://atlas-rc.pingcode.com/files/public/{fid}/origin-url")
        else:
            print("未能自动提取 ID，请从上面的响应自行找出文件 ID 拼成："
                  "https://atlas-rc.pingcode.com/files/public/<id>/origin-url")


if __name__ == "__main__":
    main()
