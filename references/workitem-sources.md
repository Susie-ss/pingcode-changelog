# 工作项来源解析（四种方式，全部 CLI 可实现）

更新日志的工作项来源支持四种输入。**最终都要拿到工作项列表**，再逐条读详情写正文。

CLI 全部支持，不需要浏览器读页面（之前"只能靠浏览器"的结论是错的，见 pitfalls）。

## 通用前提：先拿 project_id

四种方式大多需要 `project_id`。从项目链接或项目名拿：

```bash
pc pjm project list                 # 输出 values[]，按 name 找目标项目
pc pjm project list --name "PingCode"
# 取 values[].id 作为 <PROJECT_ID>
```

`workitem list` 相关过滤参数（实测）：
`--identifier --keywords --project-id --type-id --assignee-id --state-id --priority-id --tag-id --sprint-id --board-id --entry-id --swimlane-id --phase-id --release-id --created-between --updated-between`

---

## 来源 1：工作项编号（单个/多个）

用户给 `XXX-12345`、`YYY-67890` 这种 `前缀-数字`：

```bash
pc pjm workitem get 13435          # 注意：去掉前缀，只传数字
```

- `--identifier` 参数只认纯数字，传 `XXX-12345` 会报 `invalid digit found in string`。
- 多个编号就读多次，或用 `pc pjm workitem list --project-id <PID>` 批量后按 identifier 挑。

## 来源 2：迭代属于（sprint）

用户给迭代链接 `.../pjm/projects/<PROJ>/sprints/<短ID>` 或迭代名称（如 "Sprint 30"）：

```bash
# 1. 列出项目下所有迭代，按 name 或 url 匹配，取完整 id
pc pjm sprint list --project-id <PROJECT_ID>
# 返回 values[]：{id, name, url, status, start, due, ...}

# 2. 读该迭代下的工作项（必须带 project-id，否则可能 500）
pc pjm workitem list --project-id <PROJECT_ID> --sprint-id <SPRINT_ID>
```

- sprint 详情 `pc pjm sprint get <id>` 可读 name / 起止时间 / 状态 / story points / 负责人。
- 链接里的短 ID 不是 API ID：用 `sprint list` 按名称匹配拿完整 24 位 id。

## 来源 3：发布属于（release）

用户给发布链接 `.../pjm/projects/POR/releases/<短ID>/workitems` 或发布名（如 "v6.14.0"）：

```bash
# 1. 列出项目下 releases，按 name 匹配版本号，取完整 id
pc pjm release list --project-id <PROJECT_ID> --name "v6.14.0"
# 返回 values[]：{id, name, url, ...}  id 形如 6b223823736e6b1d261ab180

# 2. 读发布详情（可选）
pc pjm release get <RELEASE_ID>

# 3. 读该发布下的工作项（必须带 project-id，否则 500）
pc pjm workitem list --project-id <PROJECT_ID> --release-id <RELEASE_ID>
```

- **发布链接里的短 ID（如 abc123）不能直接用**：`release get <短ID>` 返回 404「资源路径错误」，因为那是前端短 ID，不是 Open API 的完整 ID。
- 正确做法是 `release list --name` 按版本号拿到完整 ID。
- `release get` 返回里**不含**工作项列表，必须用 `workitem list --release-id` 单独查。

## 来源 4：标签等于某个值（tag）

用户说"标签等于 XXX 的工作项"或给标签链接：

```bash
# 1. 列出项目下的标签，按 name 匹配，取 tag id
pc pjm tag list --project-id <PROJECT_ID>
# 返回 values[]：{id, name, color, project, url}

# 2. 读带该标签的工作项（必须带 project-id）
pc pjm workitem list --project-id <PROJECT_ID> --tag-id <TAG_ID>
```

- 实测：`--tag-id` 过滤正常返回结果。
- 标签名匹配用 `tag list` 输出的 `name` 字段；用户可能说"标签=优先处理"，就找 name 为"优先处理"的 tag。

---

## 拿到工作项列表后

对每条工作项读详情：

```bash
pc pjm workitem get <数字ID>
```

- 描述为空的工作项：按标题 + 同批功能上下文写。
- 按空间既有版式组织成更新日志正文（见 block-schema.md）。

## 常见坑

| 坑 | 现象 | 解决 |
|---|---|---|
| 短 ID 当 API ID | `release/sprint get <短ID>` 404 | 用 list 按 name 换完整 24 位 id |
| `--identifier` 带前缀 | `invalid digit found in string` | 只传数字部分 |
| `--release-id` 单用 | 500 内部错误 | 必须同时带 `--project-id` |
| 429 限流 | burst 29/30 | CLI 自带重试，忽略或稍后重试 |
