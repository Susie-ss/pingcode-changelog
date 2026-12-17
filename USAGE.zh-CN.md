# pingcode-changelog 操作说明

## 一、这个 Skill 做什么

把 PingCode 工作项或发布链接，转成一篇符合空间惯例的更新日志，并作为子页面写入指定 Wiki 父页面。

**输入**：工作项编号（如 `POR-13435`）或发布链接 + Wiki 父页面链接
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
3. **已登录 at 域的浏览器 + 浏览器插件**（使用发布链接时必需）：发布链接里的工作项**只能靠浏览器打开发布页读表格识别**，CLI 读不到「发布 → 工作项」的映射（`pc pjm release get` 对短 ID 返回 404，`pc pjm workitem list` 无 release 过滤参数）。本项目用 WorkBuddy 浏览器插件连接用户已登录的 Chrome。若没有浏览器，只能靠人工提供工作项编号。浏览器也用于最终回读核对渲染。
4. 准备 Wiki 父页面链接，从中取 space_id / parent_id。
5. 如需截图：准备测试环境登录凭据（本 Skill 不内置任何账号密码，需使用者自行提供）。

## 四、使用流程（端到端）

1. **提需求**：在对话里说「根据 XXX 生成更新日志写到 XX 父页面下，截图从 alpha 截」。
2. **读素材**：Skill 用 `pc pjm workitem get <id>` 读详情；发布链接靠浏览器打开页面读表格识别。
3. **定版式**：参考空间内既有 6.x.0 更新日志，确定「更新时间 + 更新内容有序列表 + 各功能二级标题/描述」结构。
4. **写正文**：构造 block payload，创建子页面并写入。
   - 图片位置先留 `（截图：xxx）` 文字占位
5. **手动补图**：在 Wiki 编辑器里把占位文字替换为对应截图，上传。
6. **回读验证**：浏览器打开发布后的页面，核对编号 1–N、标题、图片渲染。

### 关键规则（已踩坑验证）

- 「更新内容」必须是**唯一一个** `numbered-list` 块，children 里放多个 `list-item`；写成多个顶层列表会导致编号全是 1。
- 图片**不要**用 CLI 附件的 `download_url`（COS 签名 3h 过期会坏图）；永久图片走编辑器手动上传生成 atlas ID，域名是 `atlas-rc.pingcode.com`。
- 功能标题不带 `【】`；内容粒度到功能/步骤级，不到字段必填级。
- `pc wiki page create` 的 `content` 不能为空——先放占位 paragraph 建页，再 `update-content` 覆盖。

## 五、截图（可选）

- 稳定方案见 `references/alpha-screenshot.md`：独立 Node + playwright-core 注入登录 cookie。
- alpha 功能入口：访客管理 `/admin/user/guests`、职位维护 `/admin/user/jobs`、Insight 数据管理 `/admin/product/insight/configuration/data-manage`。
- 截图脚本产出的 cookie 文件请勿提交到仓库。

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
