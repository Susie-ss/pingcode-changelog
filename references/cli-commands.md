# PingCode CLI (`pc`) 常用命令速查

安装：`npm install -g @pingcode/cli@next` → 命令名 **`pc`**（不是 pingcode），版本 `1.0.0-next.6`。
登录态：`pc whoami`（at 域），未登录 `pc login` 或配置 PAT。

## 工作项
```bash
pc pjm workitem get <short_id>            # 如 POR-13435，读详情/描述
pc pjm workitem list                       # 无 release 过滤参数
```
- short id（如 `nowoPI7S`）不能直接 `pc pjm release get`（404），发布链接内容靠浏览器读页面。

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
