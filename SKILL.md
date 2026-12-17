---
name: pingcode-changelog
description: 根据 PingCode 工作项（POR-xxx / WIK-xxx）或发布链接，生成产品「更新日志」并写入 PingCode Wiki 子页面。覆盖完整链路：pc CLI 读取工作项 → 参考空间内既有更新日志确定版式 → alpha 环境截图 → 用 block 格式写入 Wiki → 浏览器验证。当用户要求「根据工作项/发布生成更新日志」「写更新日志到 Wiki 某父页面下」「按发布链接补更新日志」「在 alpha 环境截图放到更新日志」时使用。含所有踩坑结论（图片永久显示、有序列表结构、发布链接识别、截图方案）。
version: 1.0.0
category: 办公效率
platforms:
  - workbuddy
  - codebuddy
  - claude-code
  - cursor
tags:
  - PingCode
  - 更新日志
  - Wiki
  - 工作项
  - 发布说明
icon: 📝
author: Susie-ss
license: MIT
schema_version: "1.0"
metadata:
  agent_created: true
  source: https://github.com/Susie-ss/pingcode-changelog
---

# PingCode 更新日志生成器

## 概述

把「工作项 / 发布链接」转成一篇符合空间惯例的 Wiki 更新日志，并作为指定父页面的子页面写入。核心产物是一个 `format_type: block` 的 payload。

**两个硬决定（已验证，不要反复推翻）：**
1. **截图走手动上传**（用户确认）：正文里图片位置先用文字占位 `（截图：xxx）`；PNG 由用户在 Wiki 编辑器里手动上传，或走 `scripts/upload_image.py` 半自动。不要用 CLI 附件的 COS 临时签名链接当正文图片——3 小时过期必坏图。
2. **「更新内容」是唯一一个 `numbered-list` 块**，children 里放多个 `list-item`（不是多个顶层 numbered-list）。

## 前置条件

- 全局安装 `@pingcode/cli@next`，命令名是 **`pc`**（不是 `pingcode`）：`npm install -g @pingcode/cli@next`
- `pc whoami` 已登录 at 域（未登录时 `pc login` 或让用户给 PAT）。
- **浏览器插件 + 已登录 at 域的浏览器**（关键）：本项目用 WorkBuddy 浏览器插件连接用户已登录的 Chrome。**发布链接里的工作项列表只能靠浏览器打开发布页读表格识别**——CLI 读不到 发布→工作项 的映射（`pc pjm release get <短ID>` 返回 404，`pc pjm workitem list` 无 release 过滤参数）。若只用 CLI 而没有浏览器，给出发布链接时无法识别其中的工作项，只能靠用户口述编号。浏览器同时用于最终回读核对渲染。
- 确认父页面 short id / 完整 id / space id。
- alpha 环境截图需要登录态 cookie（访客/Insight 等功能在 alpha `https://pmue.alpha.pingcode.live/` 才可由截图账号操作）。

## 标准工作流

### 1. 收集输入
- 工作项：`POR-13435`、`WIK-20178` 这类 short id；或发布链接 `https://at.pingcode.com/pjm/projects/POR/releases/<id>/workitems`
- 父页面：如 `https://at.pingcode.com/wiki/spaces/<SPACE>/pages/<parentShortId>`
- 截图来源环境 + 登录账号密码（向用户要，不要写进 skill）

### 2. 读取素材
```bash
pc pjm workitem get <short_id>
```
- 发布链接里的 `nowoPI7S` 这种短 ID **不能**直接 `pc pjm release get`（404），`pc pjm workitem list` 也无 release 过滤参数。
- 发布链接的内容**只能靠已登录浏览器打开页面读表格**识别（见 pitfalls）。
- 描述为空的工作项（如 POR-13437）按标题 + 同批功能上下文写。

### 3. 确定版式（务必先参考空间内既有页面）
用 `pc wiki page list` / `get-content` 找同空间 6.x.0 更新日志详情页，确认标准结构：
```
更新时间：YYYY年M月D日
## 更新内容
  <唯一 numbered-list：1. 功能一 2. 功能二 ...>
## 功能名（不带【】）
  一段功能级概括（不要细到字段必填级）
  （截图：xxx）        ← 图片位置文字占位
  ...每个功能可拆多步骤，每步一句引导 + 一张截图...
  > 注：补充说明（可选）
```
- 标题去 `【】`；功能名直接用产品语言（如「访客支持更多字段」）。
- 内容粒度到「功能/步骤」级，不到「字段必填」级。
- 图片不要放引用块，放在对应描述的正下方。

### 4. 生成 payload
按 block schema 构造 `payload.json`（`{"content":[block...], "format_type":"block"}`）。
- 详细 schema 见 `references/block-schema.md`
- 关键块：`paragraph` / `heading-two` / `numbered-list`(含 list-item) / `block-quote` / `image`
- 每个 block 必须有唯一 `key`

### 5. 写入 Wiki（先占位再覆盖）
```bash
# 创建子页面（content 不能为空，先放占位 paragraph）
pc wiki page create --data '{"space_id":"...","parent_id":"...","name":"更新日志 YYYY-MM-DD","format_type":"block","content":[{"key":"p0","type":"paragraph","children":[{"text":"占位"}]}]}'

# 用 payload 覆盖正文
pc wiki page update-content <pageId> --data @payload.json

# 回读验证（markdown 便于肉眼核对，block 便于校验结构）
pc wiki page get-content <pageId> --format-type markdown --include-public-image-token content
pc wiki page get-content <pageId> --format-type block
```
- 连续调用偶发 429 API 限流，脚本加重试即可忽略。

### 6. 截图 + 图片落地（手动上传为准）
- 截图脚本见 `references/alpha-screenshot.md`（独立 Node + playwright-core 注入 cookie，绕开 playwright-cli daemon 竞态）。
- 图片最终由用户在编辑器手动上传；可选半自动方案见 `references/pitfalls.md`。
- 浏览器验证渲染，注意大图加载需数秒，截图瞬间空白别误判坏图。

## 文件索引

- `references/block-schema.md` — block payload 精确 schema（含有序列表/图片块）
- `references/cli-commands.md` — pc CLI 常用命令速查
- `references/alpha-screenshot.md` — alpha 环境截图脚本与入口路径
- `references/pitfalls.md` — 全部踩坑结论（图片机制/发布链接/登录/工具能力边界）
- `scripts/build_payload.py` — 从参考 payload 骨架改写出新 payload
- `scripts/upload_image.py` — 半自动上传本地 PNG 到 atlas（需用户提供的上传凭证，默认不用）
- `examples/payload_ordered.json` — 脱敏后的完整 payload 示例（25 块，照此结构改写）
- `examples/content.md` — 对应的正文 Markdown 参考

## 快速操作说明

1. 提供工作项编号（如 `POR-13435`）或发布链接 + Wiki 父页面链接。
2. 说明是否需要截图、从哪个环境截（默认 alpha），并提供该环境的登录凭据（凭据由使用者自行提供，本 skill 不内置任何账号密码）。
3. 用 `pc pjm workitem get` 读取工作项，参考空间内既有 6.x.0 更新日志确定版式，写好正文并以子页面写入目标父页面。
4. 图片位置先留 `（截图：xxx）` 文字占位；在 Wiki 编辑器里手动上传对应截图、删掉占位文字即可。
5. 用浏览器回读页面，核对编号 1–4、标题、图片渲染是否正常。
