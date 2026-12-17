#!/usr/bin/env python3
"""从参考 payload 骨架改写出新 payload。

用法：
  python3 build_payload.py --from <参考payload.json> --out <新payload.json> \
      --date 2026年12月17日 --title "更新日志 2026-12-17"

只做三件确定性的事（正文措辞仍由 agent 按工作项撰写后写回 JSON）：
  1. 更新顶部「更新时间：」段落文本
  2. 校验 numbered-list 只有一个、children 为多个 list-item
  3. 校验所有 block 的 key 唯一

不会自动改写功能段落内容——那是需要语义判断的部分，请直接编辑 JSON。
"""
import argparse, json, sys
from collections import Counter


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def validate(blocks):
    errs = []
    keys = [b.get("key") for b in blocks]
    dup = [k for k, c in Counter(keys).items() if c > 1]
    if dup:
        errs.append(f"重复的 key: {dup}")
    if any(not k for k in keys):
        errs.append("存在没有 key 的 block")
    nl = [b for b in blocks if b.get("type") == "numbered-list"]
    if len(nl) > 1:
        errs.append(f"numbered-list 有 {len(nl)} 个，应为 1 个")
    for b in nl:
        items = b.get("children", [])
        if not all(i.get("type") == "list-item" for i in items):
            errs.append("numbered-list 的 children 必须全是 list-item")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True, help="参考 payload.json")
    ap.add_argument("--out", dest="out", required=True, help="输出 payload.json")
    ap.add_argument("--date", help="新的更新时间文本，如 2026年12月17日")
    ap.add_argument("--title", help="仅用于回显，实际标题在 wiki page create 时指定")
    args = ap.parse_args()

    payload = load(args.src)
    blocks = payload.get("content", [])
    errs = validate(blocks)
    if errs:
        print("校验失败：", file=sys.stderr)
        for e in errs:
            print(" -", e, file=sys.stderr)
        sys.exit(1)

    if args.date:
        for b in blocks:
            if b.get("type") == "paragraph" and b.get("children"):
                txt = "".join(c.get("text", "") for c in b["children"])
                if txt.startswith("更新时间："):
                    b["children"] = [{"text": f"更新时间：{args.date}"}]
                    break

    types = Counter(b.get("type") for b in blocks)
    save(payload, args.out)
    print(f"已写入 {args.out}")
    print("format_type:", payload.get("format_type"))
    print("block 统计:", dict(types))
    if args.title:
        print("页面标题（需在 create 时指定）:", args.title)


if __name__ == "__main__":
    main()
