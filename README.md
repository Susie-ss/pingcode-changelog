# pingcode-changelog

根据 PingCode 工作项或发布链接，自动生成产品「更新日志」并写入 PingCode Wiki 子页面的 AI Skill。

一句话：给它工作项编号（如 `XXX-12345`）或发布链接，它读完详情、参考空间内既有更新日志的版式，写好正文、在目标父页面下建子页面写入，并支持从测试环境截图。

## 功能

根据一批工作项生成更新日志，工作项来源支持四种（全部用 `pc` CLI 读取，无需浏览器）：

| 来源 | 用户给什么 | CLI 解析 |
|---|---|---|
| 工作项编号 | `XXX-12345` | `pc pjm workitem get 12345` |
| 迭代属于 | 迭代链接 / 名称（如 Sprint 30） | `pc pjm sprint list` → `workitem list --sprint-id` |
| 发布属于 | 发布链接 / 版本号（如 vX.Y.Z） | `pc pjm release list --name` → `workitem list --release-id` |
| 标签属于 | 标签名（如 优先处理） | `pc pjm tag list` → `workitem list --tag-id` |

- 参考空间内既有 6.x.0 更新日志确定版式（更新时间 + 更新内容有序列表 + 各功能二级标题/描述）
- 以 `format_type: block` 构造 payload，创建 Wiki 子页面并写入正文
- alpha 测试环境截图方案（独立 Node + playwright-core 注入登录 cookie）
- 来源解析细节见 [`references/workitem-sources.md`](./references/workitem-sources.md)

## 安装

### 方式一：SkillHub（推荐）

```bash
skillhub install pingcode-changelog --dir ~/.workbuddy/skills/
```

其他 Agent 的安装目录见 [SkillHub 安装指南](https://skillhub.cn/install/skillhub.md)。

### 方式二：从源码安装

```bash
git clone https://github.com/Susie-ss/pingcode-changelog.git
cp -R pingcode-changelog/SKILL.md pingcode-changelog/references pingcode-changelog/scripts pingcode-changelog/examples ~/.workbuddy/skills/pingcode-changelog/
```

安装后重启 Agent 使其生效。

## 前置条件

1. 全局安装 PingCode CLI：`npm install -g @pingcode/cli@next`（命令名是 `pc`，不是 `pingcode`）。
2. 登录 PingCode at 域：`pc whoami` 确认；未登录用 `pc login` 或配置 PAT。
3. 知道目标 Wiki 父页面的 space_id 与 parent_id。
4. （可选）浏览器：仅用于最终回读核对渲染；四种来源的解析全部由 CLI 完成，不依赖浏览器。
5. 如需截图：提供测试环境（默认 alpha）的登录凭据，凭据由使用者自行提供，**本 skill 不内置任何账号密码**。

## 使用

在工作对话里直接说：

> 根据 XXX-12345、YYY-67890 生成更新日志，写到 https://at.pingcode.com/wiki/spaces/<空间>/pages/<父页面ID> 的子页面下，截图从 alpha 环境截取。

也可以给迭代/发布/标签：

> 把 Sprint 30 迭代下的工作项写成更新日志，写到 XX 父页面下。
> 把发布 vX.Y.Z 里的工作项生成更新日志。
> 把「优先处理」标签的工作项整理成更新日志。

Skill 会自动：解析来源 → 拿工作项 → 定版式 → 写正文 → 建子页面写入 → 校验编号/标题/图片。

完整步骤见 [`SKILL.md`](./SKILL.md)，来源解析见 [`references/workitem-sources.md`](./references/workitem-sources.md)，命令速查见 [`references/cli-commands.md`](./references/cli-commands.md)。

## 图片说明（重要）

正文里图片位置以 `（截图：xxx）` 文字占位，**截图由使用者在 Wiki 编辑器里手动上传**。

原因：PingCode CLI 附件接口返回的 `download_url` 是 3 小时过期的 COS 临时签名链接，用作正文图片会坏图；永久图片需编辑器真实上传生成 atlas 文件 ID，而当前自动化工具链无法可靠完成这一步。详见 [`references/pitfalls.md`](./references/pitfalls.md)。

`scripts/upload_image.py` 提供一个可选的半自动方案（需使用者从浏览器复制上传凭证 token），默认不启用。

## 目录结构

```
pingcode-changelog/
├── SKILL.md                         # 技能主文档
├── README.md                        # 本文件
├── LICENSE.md                       # MIT
├── USAGE.zh-CN.md                   # 中文操作说明
├── references/
│   ├── workitem-sources.md          # 四种工作项来源解析（编号/迭代/发布/标签）
│   ├── block-schema.md              # block payload schema
│   ├── cli-commands.md              # pc CLI 命令速查
│   ├── alpha-screenshot.md          # alpha 截图方案
│   └── pitfalls.md                  # 踩坑结论
├── scripts/
│   ├── build_payload.py             # payload 派生 + 校验
│   └── upload_image.py              # 可选：半自动上传图片
└── examples/
    ├── payload_ordered.json         # 脱敏示例 payload
    └── content.md                   # 示例正文
```

## License

MIT © Susie-ss
