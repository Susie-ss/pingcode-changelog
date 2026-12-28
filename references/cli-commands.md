# PingCode CLI (`pc`) 常用命令速查

安装：`npm install -g @pingcode/cli@next` → 命令名 **`pc`**（不是 pingcode），版本 `1.0.0-next.6`。
登录态：`pc whoami`（at 域），未登录 `pc login` 或配置 PAT。

## 工作项（四种来源，详见 references/workitem-sources.md）
```bash
pc pjm workitem get <数字ID>              # 去前缀，只传数字；带项目前缀会报 invalid digit
pc pjm project list --keywords "<项目名>"  # 先拿 project_id（参数是 --keywords，不是 --name）

# 迭代来源
pc pjm sprint list --project-id <PID>              # 按 name 取 sprint id
pc pjm workitem list --project-id <PID> --sprint-id <SID>

# 发布来源
pc pjm release list --project-id <PID> --name "vX.Y.Z"  # 取 release id
pc pjm workitem list --project-id <PID> --release-id <RID>

# 标签来源
pc pjm tag list --project-id <PID>                     # 按 name 取 tag id
pc pjm workitem list --project-id <PID> --tag-id <TID>
```
- `--sprint-id/--release-id/--tag-id` **必须带 `--project-id`**，单独用会 500。
- 链接里的短 ID（如 `abc123`）不是 API ID：用对应 `list` 按名称换成完整 24 位 id；`release get <短ID>` 会 404。
- 工作项来源解析全用 CLI，不依赖浏览器。

## Wiki
```bash
pc wiki page list --space <spaceId>               # 列页面，找父页面/参考页
pc wiki page get <shortId>                        # 读元信息（含完整 id）
pc wiki page get-content <id> --format-type markdown --include-public-image-token content
pc wiki page get-content <id> --format-type block
pc wiki page create --data '{"space_id":"...","parent_id":"...","name":"...","format_type":"block","content":[{"key":"p0","type":"paragraph","children":[{"text":"占位"}]}]}'
pc wiki page update-content <pageId> --data @payload.json
```

## 附件
```bash
pc attachments upload-file --principal-type page --principal-id <pageId> --file <png>
```
- 返回的 `download_url` 是 COS 临时签名直链（3h 过期）。可作**临时**图片块渲染验证，**不可**作为永久正文图片。

## 限流
- 连续调用偶发 429（burst 29/30），脚本加重试（退避）即可，不影响最终结果。
