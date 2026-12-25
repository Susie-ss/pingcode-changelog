# pingcode-changelog 操作说明

## 一、这个 Skill 做什么

把 PingCode 工作项或发布链接，转成一篇符合空间惯例的更新日志，并作为子页面写入指定 Wiki 父页面。

**输入**：工作项编号（如 `XXX-12345`）或发布链接 + Wiki 父页面链接
**输出**：父页面下的一个更新日志子页面（block 格式正文，编号 1–N，图片位置留占位）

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
3. 准备 Wiki 父页面链接，从中取 space_id / parent_id。
4. （可选）浏览器：仅用于最终回读核对渲染；四种来源的解析全部由 CLI 完成，不依赖浏览器。
5. 如需截图：准备测试环境登录凭据（本 Skill 不内置任何账号密码，需使用者自行提供）。

## 四、使用流程（端到端）

1. **提需求**：在对话里说「根据 XXX 生成更新日志写到 XX 父页面下，截图从 alpha 截」。工作项来源可以是编号 / 迭代 / 发布 / 标签。
2. **解析来源、读素材**：全部用 CLI：
   - 编号 → `pc pjm workitem get <数字ID>`
   - 迭代 → `pc pjm sprint list --project-id <PID> --name "<Sprint名>"` 取 id → `pc pjm workitem list --project-id <PID> --sprint-id <SID> --include-archived --include-deleted`
   - 发布 → `pc pjm release list --project-id <PID> --name "vX.Y.Z"` 取 id → `pc pjm workitem list --project-id <PID> --release-id <RID> --include-archived --include-deleted`
   - 标签 → `pc pjm tag list --project-id <PID>` 取 id → `pc pjm workitem list --project-id <PID> --tag-id <TID> --include-archived --include-deleted`
   - **必带 `--include-archived --include-deleted`**，否则已完成/归档的历史工作项会被漏掉。细节见 `references/workitem-sources.md`；过滤参数必须带 `--project-id`，短 ID 要先用 list 换完整 ID。
3. **定版式**：参考空间内既有 6.x.0 更新日志，确定「更新时间 + 更新内容有序列表 + 各功能二级标题/描述」结构。
4. **截图 + 上传**：`python3 scripts/shot_upload.py login` 首次登录一次，之后 `python3 scripts/shot_upload.py run --url "<页面>" --out-dir shots --name step1.png` 得到永久图 URL 与 image block；不想配置登录态可留 `（截图：xxx）` 占位。
5. **写正文**：构造 block payload（把 image block 放进对应位置），创建子页面并写入。
6. **回读验证**：浏览器打开发布后的页面，核对编号 1–N、标题、图片渲染。

### 关键规则（已踩坑验证）

- 「更新内容」必须是**唯一一个** `numbered-list` 块，children 里放多个 `list-item`；写成多个顶层列表会导致编号全是 1。
- 图片**不要**用 CLI 附件的 `download_url`（COS 签名 3h 过期会坏图）；永久图片走 `scripts/shot_upload.py` 上传 atlas 生成 ID，域名是 `atlas-rc.pingcode.com`。
- 功能标题不带 `【】`；内容粒度到功能/步骤级，不到字段必填级。
- `pc wiki page create` 的 `content` 不能为空——先放占位 paragraph 建页，再 `update-content` 覆盖。

## 五、截图与上传（可选）

- 推荐：`scripts/shot_upload.py`（login / shot / upload / run），自动取 JWT 上传 atlas，输出 image block。登录态保存在 `~/.workbuddy/pingcode-changelog-auth/`，**不要提交到仓库**。
- 旧方案见 `references/alpha-screenshot.md`：独立 Node + playwright-core 注入登录 cookie，只截图不上传。
- alpha 功能入口：访客管理 `/admin/user/guests`、职位维护 `/admin/user/jobs`、Insight 数据管理 `/admin/product/insight/configuration/data-manage`。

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
