# pingcode-changelog 操作说明

## 一、这个 Skill 做什么

把 PingCode 工作项或发布链接，转成一篇符合空间惯例的更新日志，并写入指定 Wiki 页面。

**输入**：工作项来源（编号 / 迭代 / 发布 / 标签）+ 目标 Wiki 页面链接；可选截图域地址
**输出**：写入指定 Wiki 页面的更新日志（block 格式正文，编号 1–N，可选自动截图与永久图）

### 最快上手：照着说就行

> 根据 `<发布链接 / 工作项编号 / 迭代名 / 标签名>` 生成更新日志，写到 `<Wiki 页面链接>`；需要截图，截图域是 `<截图域地址>`。

一共只给三样：**工作项来源 + 目标 Wiki 页面 + 截图域地址**。**截图页面不用给**，Agent 会根据工作项内容在截图域自行定位。不想自动截图就删掉后半句，正文留 `（截图：xxx）` 占位由你手动补图。

## 二、安装

### SkillHub 安装（推荐）

```bash
skillhub install pingcode-changelog --dir ~/.workbuddy/skills/
```

WORKBUDDY 用 `~/.workbuddy/skills/`；其他 Agent：

| Agent | 安装目录 |
|---|---|
| CodeBuddy | `~/.codebuddy/skills/` |
| Claude Code | `~/.claude/skills/` |
| Cursor | `~/.cursor/skills/` |
| Codex | `~/.codex/skills/` |

装完重启 Agent 生效。

### 源码安装

```bash
git clone https://github.com/Susie-ss/pingcode-changelog.git
mkdir -p ~/.workbuddy/skills/pingcode-changelog
cp -R pingcode-changelog/SKILL.md pingcode-changelog/references pingcode-changelog/scripts pingcode-changelog/examples ~/.workbuddy/skills/pingcode-changelog/
```

## 三、前置条件

1. 安装 PingCode CLI：`npm install -g @pingcode/cli@next`
   - 可执行命令是 `pc`，不是 `pingcode`
   - 验证：`pc --version` 应输出 `1.0.0-next.x`
2. 登录 at 域：`pc whoami`；未登录 `pc login` 或配置 PAT。
3. 准备目标 Wiki 页面链接，从中取 space_id / page_id。
4. （可选）浏览器：仅用于最终回读核对渲染；四种来源的解析全部由 CLI 完成，不依赖浏览器。
5. 如需截图：由调用方提供截图域地址与登录凭据（可复用已登录浏览器），目标 Wiki 页与上传凭证域也由调用方指定。**本 Skill 不预设任何环境地址，也不内置账号密码**。

## 四、使用流程（端到端）

1. **提需求**：在对话里说「根据 <工作项来源> 生成更新日志，写到 <Wiki 页面链接>；需要截图，截图域是 <截图域地址>」。工作项来源可以是编号 / 迭代 / 发布 / 标签；**截图页面不用提供**，由 Agent 根据工作项内容在截图域自行定位。
2. **解析来源、读素材**：全部用 CLI：
   - 编号 → `pc pjm workitem get <数字ID>`
   - 迭代 → `pc pjm sprint list --project-id <PID> --name "<Sprint名>"` 取 id → `pc pjm workitem list --project-id <PID> --sprint-id <SID> --include-archived --include-deleted`
   - 发布 → `pc pjm release list --project-id <PID> --name "vX.Y.Z"` 取 id → `pc pjm workitem list --project-id <PID> --release-id <RID> --include-archived --include-deleted`
   - 标签 → `pc pjm tag list --project-id <PID>` 取 id → `pc pjm workitem list --project-id <PID> --tag-id <TID> --include-archived --include-deleted`
   - **必带 `--include-archived --include-deleted`**，否则已完成/归档的历史工作项会被漏掉。细节见 `references/workitem-sources.md`；过滤参数必须带 `--project-id`，短 ID 要先用 list 换完整 ID。
3. **定版式**：参考空间内既有更新日志，确定「更新时间 + 更新内容有序列表 + 各功能二级标题/描述」结构。
4. **截图 + 上传**：按下面第五节的双域参数化方式登录并运行，得到永久图 URL 与 `image` block；不想配置登录态可留 `（截图：xxx）` 占位，由人工补图。
5. **写正文**：构造 block payload（`format_type: "block"`，把 `image` block 放进对应位置），用 `pc wiki page update-content <完整ID> --data @payload.json` 写入目标页面。
6. **回读验证**：以服务端 `data.value.document` 或浏览器核对编号 1–N、标题、图片渲染；注意页面开启虚拟滚动时前端只渲染视口附近 block，不要把末段未显示误判为写入丢失。

### 关键规则（已踩坑验证）

- 「更新内容」必须是**唯一一个** `numbered-list` 块，children 里放多个 `list-item`；写成多个顶层列表会导致编号全是 1。
- 图片**不要**用 CLI 附件的 `download_url`（COS 签名 3h 过期会坏图）；永久图片走 `scripts/shot_upload.py` 上传 atlas 生成 ID，域名是 `atlas-rc.pingcode.com`。
- 功能标题不带 `【】`；内容粒度到功能/步骤级，不到字段必填级。
- **图文对应硬规则**：严禁按生成顺序/占位顺序把图片依次填进 payload；每张图落位前必须核对画面与段落描述一致；无对应画面留 `（截图：xxx）` 文字占位，不拿其他页面截图硬塞；表格列被视口裁掉时调宽视口重拍。
- `pc wiki page create` 的 `content` 不能为空——先放占位 paragraph 建页，再 `update-content` 覆盖。

## 五、截图与上传（可选）

所有地址由调用方提供，不写死在 Skill 中：

| 变量 / 参数 | 含义 | 默认值 |
|---|---|---|
| `PINGCODE_BASE_URL` | 截图域 | 无，必须提供 |
| `UPLOAD_BASE_URL` | 上传凭证域 | `https://at.pingcode.com` |
| `ATLAS_BASE_URL` / `ATLAS_SCOPE` | 图片落地域与上传 scope | `https://atlas-rc.pingcode.com` / `3`（publicImage） |

```bash
# 分别保存截图域与上传域登录态（首次各运行一次；遇滑块请在打开的窗口里完成验证）
PINGCODE_BASE_URL="<截图域>" python3 scripts/shot_upload.py login --role shot
UPLOAD_BASE_URL="<上传凭证域>" python3 scripts/shot_upload.py login --role upload

# 截图 + 上传，输出可直接拼进 payload 的 image block
PINGCODE_BASE_URL="<截图域>" python3 scripts/shot_upload.py run \
  --url "<根据工作项定位到的页面>" --out-dir shots --name step1.png --json

# 多图优先用 batch：1 次浏览器会话 + 1 次 JWT，输出 image block 数组
PINGCODE_BASE_URL="<截图域>" python3 scripts/shot_upload.py batch \
  --job "<页面1>|<shots/step1.png>|<目标文字1>" \
  --job "<页面2>|<shots/step2.png>|<目标文字2>" --json
```

默认超时已收紧（导航 25s、等待文字 15s 且超时即失败、上传 45s、`wait-ms` 800ms；登录窗口 2 分钟），stderr 会输出 `[t=X.Xs]` 分段耗时日志，不干扰 `--json` 输出。

关键实现结论：上传 scope 必须是**数字**（`3`=publicImage、`1`=attachment，字符串 `rich-editor-scope` 会报 `Unknown scope`）；atlas ID 取响应 `data._id`（顶层 `oid` 是追踪号）；`image` 块的 `originUrl` 与 `thumbUrl` **都**要写成 `.../files/public/<atlasId>/origin-url`。登录态保存在 `~/.workbuddy/pingcode-changelog-auth/`，**不要提交到仓库**。

旧方案见 `references/alpha-screenshot.md`：独立 Node + playwright-core 注入登录 cookie，只截图不上传。踩坑汇总见 `references/pitfalls.md`。

## 六、发布到 SkillHub（维护者用）

1. 确认 `SKILL.md` frontmatter 字段齐全（name/version/description/category/platforms/tags/icon/author/license/schema_version/metadata）。
2. 打包 ZIP：把 `pingcode-changelog/` 整个目录压缩为 `pingcode-changelog.zip`，大小 < 10MB、文件数 < 200、无 `__pycache__`/`.pyc`/`.DS_Store`。
3. 发布：登录 skillhub.cn → 技能发布页 → 填写信息并上传 ZIP → 提交审核。
   - 也可用 CLI：`skillhub login` → `skillhub init` → `skillhub push` → `skillhub publish`。
4. 审核通过后即可被搜索和安装；更新已发布技能走「我的技能 → 更新」。

## 七、目录结构

见 `README.md` 的「目录结构」一节。

## 八、License

MIT © Susie-ss
