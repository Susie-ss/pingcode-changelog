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

- 参考空间内既有更新日志确定版式（更新时间 + 更新内容有序列表 + 各功能二级标题/描述）
- 以 `format_type: block` 构造 payload，写入指定 Wiki 页面
- 可选截图：截图域、上传凭证域、目标 Wiki 页均由调用方提供，不写死；脚本根据工作项在截图域自主定位功能页，截图后自动上传 atlas 生成永久图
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
5. 如需截图：提供截图域地址与登录凭据（可复用已登录浏览器），**本 skill 不预设任何环境地址，也不内置账号密码**。

## 使用

在工作对话里直接说：

> 根据 XXX-12345、YYY-67890 生成更新日志，写到 <Wiki 页面链接>；需要截图，截图域是 <截图域地址>。

只需给三样：工作项来源、目标 Wiki 页面、截图域地址。**截图页面不用给**，Skill 会根据工作项自行定位；不要截图就删掉后半句。

也可以给迭代/发布/标签：

> 把 Sprint 30 迭代下的工作项写成更新日志，写到 XX 父页面下。
> 把发布 vX.Y.Z 里的工作项生成更新日志。
> 把「优先处理」标签的工作项整理成更新日志。

Skill 会自动：解析来源 → 拿工作项 → 定版式 → 写正文 → 建子页面写入 → 校验编号/标题/图片。

完整步骤见 [`SKILL.md`](./SKILL.md)，来源解析见 [`references/workitem-sources.md`](./references/workitem-sources.md)，命令速查见 [`references/cli-commands.md`](./references/cli-commands.md)。

## 图片说明（重要）

**不要用 CLI 附件接口返回的 `download_url`**（约 3 小时过期的 COS 临时签名链接，用作正文图片会坏图）。永久图片走 atlas：`https://atlas-rc.pingcode.com/files/public/<atlasId>/origin-url`。

`scripts/shot_upload.py` 提供自动化方案：截图域与上传凭证域分离、均由调用方提供 → 用独立持久登录态取上传凭证 JWT（不读取系统浏览器 cookie）→ 上传 atlas → 输出可直接拼进 payload 的 `image` 块：

```bash
# 所有地址由调用方提供，不写死
PINGCODE_BASE_URL="<截图域>" python3 scripts/shot_upload.py login --role shot     # 可选
UPLOAD_BASE_URL="<上传凭证域>" python3 scripts/shot_upload.py login --role upload  # 可选
PINGCODE_BASE_URL="<截图域>" python3 scripts/shot_upload.py run --url "<页面>" --out-dir shots --name step1.png --json

# 多图优先用 batch：1 次浏览器会话 + 1 次 JWT，避免逐张冷启动
PINGCODE_BASE_URL="<截图域>" python3 scripts/shot_upload.py batch \
  --job "<页面1>|<shots/step1.png>|<目标文字1>" \
  --job "<页面2>|<shots/step2.png>|<目标文字2>" --json
```

性能与准确性：默认超时已收紧（导航 25s、等待文字 15s 且超时即失败、上传 45s），`--wait-text` 不再静默截空白图；stderr 输出 `[t=X.Xs]` 分段耗时便于定位。**严禁按生成顺序把图片依次填进正文占位**——每张图落位前必须核对画面与段落描述一致，找不到对应画面时留文字占位由使用者补图。

环境变量：`PINGCODE_BASE_URL`（截图域）、`UPLOAD_BASE_URL`（默认 `https://at.pingcode.com`）、`ATLAS_BASE_URL` / `ATLAS_SCOPE`（默认 `3` = publicImage）。上传 scope 必须是数字，atlas ID 取 `data._id`，`originUrl` 与 `thumbUrl` 都必须带 `/origin-url`。

不想配置自动化时，正文用 `（截图：xxx）` 文字占位由使用者手动上传；`scripts/upload_image.py` 保留为手动传 JWT 的备选。详见 [`references/pitfalls.md`](./references/pitfalls.md)。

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
│   ├── shot_upload.py               # 截图 + 自动取 JWT + 上传 atlas + 产出 image block
│   ├── build_payload.py             # payload 派生 + 校验
│   └── upload_image.py              # 备选：手动传 JWT 上传图片
└── examples/
    ├── payload_ordered.json         # 脱敏示例 payload
    └── content.md                   # 示例正文
```

## License

MIT © Susie-ss
