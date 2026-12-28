---
name: pingcode-changelog
description: 根据 PingCode 工作项生成产品「更新日志」并写入指定 Wiki 页面。工作项来源支持四种：编号、迭代属于（sprint）、发布属于（release）、标签属于（tag），全部通过 pc CLI 解析，无需浏览器读页面。覆盖：解析来源 → 读工作项 → 参考空间既有版式 → 可选截图并上传永久图 → block 格式写入 → 回读核对。当用户要求「根据工作项/迭代/发布/标签生成更新日志」「写更新日志到指定 Wiki 页面」时使用。所有地址由调用方提供，不写死。
version: 1.4.2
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

把「一批工作项」转成一篇符合空间惯例的 Wiki 更新日志，并写入指定的 Wiki 页面（如需新建子页面则提供父页面）。核心产物是一个 `format_type: block` 的 payload。

**工作项来源支持四种输入**（详见 `references/workitem-sources.md`）：
1. 工作项编号（如 `XXX-12345`）
2. 迭代属于（sprint：给迭代链接/名称 → 该迭代下全部工作项）
3. 发布属于（release：给发布链接/版本号 → 该发布下全部工作项）
4. 标签属于（tag：给标签名/链接 → 带该标签的全部工作项）

四种方式全部用 `pc` CLI 实现，不需要浏览器读页面。

**两个硬决定（已验证，不要反复推翻）：**
1. **图片必须用 atlas 永久 URL**（`https://atlas-rc.pingcode.com/files/public/<atlasId>/origin-url`），不要用 CLI 附件的 COS 临时签名链接当正文图片——3 小时过期必坏图。永久图现在可通过 `scripts/shot_upload.py` 自动化完成（Playwright 持久登录态 → 自动取 JWT → 上传 atlas → 输出 image block）；若用户不想跑登录，仍可退回文字占位 `（截图：xxx）` 由编辑器手动上传。
2. **「更新内容」是唯一一个 `numbered-list` 块**，children 里放多个 `list-item`（不是多个顶层 numbered-list）。

## 前置条件

- 全局安装 `@pingcode/cli@next`，命令名是 **`pc`**（不是 `pingcode`）：`npm install -g @pingcode/cli@next`
- `pc whoami` 已登录 at 域（未登录时 `pc login` 或让用户给 PAT）。
- 浏览器（仅可选）：四种工作项来源全用 CLI 读取，不依赖浏览器。浏览器只用于最终回读核对渲染，或用已登录浏览器打开发布/迭代页辅助人工确认。
- 确认目标 Wiki 页面的 short id / 完整 id / space id（写入该页面；如需新建子页面则提供父页面 id）。
- 如需截图：由调用方提供截图域地址与登录态（可复用已登录浏览器），本 Skill 不预设任何环境地址。

## 标准工作流

### 1. 收集输入
- 工作项来源（四选一或组合）：
  - 编号：`XXX-12345`、`YYY-67890`
  - 迭代：迭代链接或名称（如 Sprint 30）
  - 发布：发布链接或版本号（如 vX.Y.Z）
  - 标签：标签名（如「优先处理」）或标签链接
- 目标 Wiki 页面：如 `https://at.pingcode.com/wiki/spaces/<SPACE>/pages/<pageShortId>`（直接写入该页面；如需新建子页面则提供父页面）
- 截图域地址 + 登录态（向用户要，不要写进 skill；截图页面由 Agent 根据工作项自行定位）

### 2. 解析来源 → 拿到工作项列表
完整步骤见 `references/workitem-sources.md`。速查：

```bash
# 先拿 project_id
pc pjm project list --keywords "<项目名或缩写>"

# 来源1：编号（去前缀，只传数字）
pc pjm workitem get 12345

# 来源2：迭代
pc pjm sprint list --project-id <PID>            # 按 name 取 sprint id
pc pjm workitem list --project-id <PID> --sprint-id <SID>

# 来源3：发布
pc pjm release list --project-id <PID> --name "vX.Y.Z"   # 取 release id
pc pjm workitem list --project-id <PID> --release-id <RID>

# 来源4：标签
pc pjm tag list --project-id <PID>               # 按 name 取 tag id
pc pjm workitem list --project-id <PID> --tag-id <TID>
```

- **必须带 `--project-id`**：`--sprint-id/--release-id/--tag-id` 单独用会 500。
- **短 ID 不是 API ID**：链接里的短 ID 要先用对应 `list` 按名称换成完整 24 位 id。
- **⚠️ 必须加 `--include-archived`**（否则漏读历史工作项）：`workitem list` 默认只返回**未归档**工作项，已完成/已修复的历史项大量被归档。实测某迭代页面 68 条、默认 CLI 只返回 2 条（59 条归档）——不加这个参数会漏掉绝大多数工作项，产出错误更新日志。所有来源（迭代/发布/标签）读历史工作项都加：
  ```bash
  pc pjm workitem list --project-id <PID> --sprint-id <SID> --include-archived --include-deleted --page-size 100
  ```
- `--identifier` 只认纯数字，不能带项目前缀。
- 描述为空的工作项按标题 + 同批功能上下文写。

### 3. 确定版式（务必先参考空间内既有页面）
用 `pc wiki page list` / `get-content` 找同空间既有更新日志页，确认标准结构：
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
- 标题去 `【】`；功能名直接用产品语言（如「功能名」）。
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

### 6. 截图 + 图片落地（自动化，已实测打通）

**所有地址由调用方当次提供，不写死**：截图域、上传凭证域、目标 Wiki 页都从输入或环境变量读取。

```bash
# 可选首次：登录截图域（默认 at 域；alpha 等测试环境用 PINGCODE_BASE_URL 覆盖）
PINGCODE_BASE_URL="<截图域>" python3 scripts/shot_upload.py login --role shot
# 可选首次：登录上传凭证域（默认 at.pingcode.com；遇滑块请在浏览器窗口完成验证）
UPLOAD_BASE_URL="<上传域>" python3 scripts/shot_upload.py login --role upload

# 截图 + 上传一步到位，输出可直接拼进 payload 的 image block JSON
PINGCODE_BASE_URL="<截图域>" python3 scripts/shot_upload.py run --url "<目标页面>" --out-dir shots --name step1.png --wait-text "目标文字"

# 多图优先用 batch：1 次浏览器会话 + 1 次取 JWT，避免每张图重复冷启动
PINGCODE_BASE_URL="<截图域>" python3 scripts/shot_upload.py batch \
  --job "<页面1>|<shots/step1.png>|<目标文字1>" \
  --job "<页面2>|<shots/step2.png>|<目标文字2>" --json

# 或分步：先截图，再上传已有 PNG
python3 scripts/shot_upload.py shot --url "<目标页面>" --out shots/step1.png
python3 scripts/shot_upload.py upload --file shots/step1.png --file shots/step2.png --json
```

**效率约束（避免单篇耗时 1 小时）**：
- 定位截图页面时先用 `shot` 或读 DOM 确认目标文字，**不要拿 `run` 带完整超时反复试错**；`--wait-text` 超时会直接失败（不再静默截空白图）。
- 多图一律用 `batch`，不要逐张调用 `run`。
- 默认超时已收紧：`goto` 25s、`wait-text` 15s、上传 45s、`wait-ms` 800ms；登录窗口 2 分钟。stderr 会输出 `[t=X.Xs]` 分段耗时，卡住时先看哪一段。
- 写入前先跑 `python3 scripts/build_payload.py` 校验结构；写入后用服务端 `data.value.document` 核验，别因视口未渲染重复改写。

**图文对应硬规则（防错配，优先于速度）**：
- **严禁按生成顺序 / 占位顺序把图片依次填进 payload**。每张图落位前必须逐张核对画面（查看 PNG，或用 DOM 文本确认关键控件），确认画面与目标段落描述一致后再放。
- 若某功能找不到对应画面（如隐藏弹窗、无独立页面），**留文字占位 `（截图：xxx）` 由使用者补图，绝不拿其他页面截图硬塞**。
- 表格列被视口裁掉时调宽视口（如 2200px）重拍，不要拿缺列的图充当「列表展示新增字段」。
- 正文内容以工作项标题与描述为准，不用旧版 payload 的措辞直接照搬；重做时先清空目标页，从 0 构造。
环境变量（调用时传入，不写进 skill）：
- `PINGCODE_BASE_URL`：截图域（由用户提供）
- `UPLOAD_BASE_URL`：签发上传凭证的域，默认 `https://at.pingcode.com`
- `ATLAS_BASE_URL` / `ATLAS_SCOPE`：图片域名（默认 `atlas-rc.pingcode.com`）/ 上传 scope（默认 `3` = publicImage）
- 目标 Wiki 页：由用户提供链接，`pc wiki page get <短ID>` 反查完整 ID，再 `pc wiki page update-content` 写入

关键实现结论：
- 上传凭证 `GET <UPLOAD_BASE_URL>/api/typhon/secret/file/upload-token` → `data.value` 即 JWT；脚本用独立持久登录态获取（不访问系统浏览器数据或系统凭据），遇滑块重新 `login --role upload` 或传 `--token <JWT>`。
- 上传 `POST <ATLAS_BASE_URL>/file/upload?token=<JWT>&scope=3`（multipart，字段名 `file`）；scope 必须是数字（`3`=publicImage、`1`=attachment），写成 `rich-editor-scope` 会报 `Unknown scope`；真正的 atlas ID 在 `data._id`（顶层 `oid` 只是请求追踪号）。
- image block 的 `originUrl` 与 `thumbUrl` **都必须**是 `<ATLAS_BASE_URL>/files/public/<atlasId>/origin-url`（`thumbUrl` 少了 `/origin-url` 会报 `Invalid input`、页面不显示图）。
- CLI `attachments upload-file` 给的是 COS 临时签名链接（约 3h 过期），不能直接当正文图片。
- 产出 `image` 块直接放进 payload 替换 `（截图：xxx）` 占位；写入后用浏览器确认图片 `naturalWidth > 0`（大图加载需数秒，别误判坏图）。
- **核验末尾段落别误判「没渲染」**：Wiki 页面开启 `enable_virtual_scroll: 1` 时，前端只渲染视口附近的 block，视口较小时末尾段落不在 DOM 里；服务端 `/api/wiki/pages/<短ID>` 的 `data.value.document` 才是权威内容。自动化核验时把视口调高（如 2200px）或先确认服务端 document 含该段，不要因此重复改写 payload。

## 文件索引

- `references/block-schema.md` — block payload 精确 schema（含有序列表/图片块）
- `references/cli-commands.md` — pc CLI 常用命令速查
- `references/alpha-screenshot.md` — alpha 环境截图脚本与入口路径
- `references/workitem-sources.md` — **工作项四种来源解析**（编号/迭代/发布/标签，全 CLI）
- `references/pitfalls.md` — 全部踩坑结论（图片机制/ID 转换/工具能力边界）
- `scripts/shot_upload.py` — **截图 + 自动取 JWT + 上传 atlas + 产出 image block**（login / shot / upload / run / batch）
- `scripts/build_payload.py` — 从参考 payload 骨架改写出新 payload
- `scripts/upload_image.py` — 旧版：手动传 JWT 上传本地 PNG（备选）

## 快速操作说明（给用户看）

1. 给我工作项来源（编号 / 迭代 / 发布 / 标签，任选）+ 目标 Wiki 页面链接。
2. 告诉我要不要截图、从哪个环境截（**截图域地址由你提供，不预设**），并提供该环境账号密码（已有登录态可复用）。
3. 我用 CLI 解析来源拿到工作项、参考空间既有版式写好正文，写入你指定的 Wiki 页面。
4. 截图后自动上传到你指定的 Wiki 页正文：上传凭证域默认 `at.pingcode.com`（也可由你指定），遇登录滑块时重新登录上传域或提供 JWT；图片走 atlas 永久链接。
5. 你回链接给我，我核对编号 1-N、标题、图片是否正常。
