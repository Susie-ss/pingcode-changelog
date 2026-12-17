# PingCode Wiki Block Payload Schema

`pc wiki page update-content <id> --data @payload.json` 接受的 payload：

```json
{ "content": [ <block>, <block>, ... ], "format_type": "block" }
```

每个 block 必须有唯一 `key`（字符串，全 payload 内不重复）。

## 顶层结构（本次更新日志固定版式）

| 顺序 | type | key 示例 | 作用 |
|---|---|---|---|
| 1 | `paragraph` | `p_time` | `更新时间：2026年12月16日` |
| 2 | `heading-two` | `h_upd` | 文本 `更新内容` |
| 3 | `numbered-list` | `h_upd_list` | 唯一一个有序列表，children 为多个 list-item |
| 4.. | `heading-two` | `h_guest` 等 | 每个功能的标题（不带【】） |
| 5.. | `paragraph` | `p_x` | 功能描述 / 步骤引导 |
| - | `block-quote` | `q_x`（可选） | `> 注：...` 补充说明 |
| - | `image` | `img_x`（可选） | 截图，先用文字占位，手动上传后替换 |

## 各块精确写法

### paragraph
```json
{ "children": [{ "text": "更新时间：2026年12月16日" }], "key": "p_time", "type": "paragraph" }
```

### heading-two
```json
{ "children": [{ "text": "更新内容" }], "key": "h_upd", "type": "heading-two" }
```

### numbered-list（关键：整篇只有一个，children 多个 list-item）
```json
{
  "key": "h_upd_list",
  "type": "numbered-list",
  "start": 1,
  "children": [
    { "key": "li1", "type": "list-item", "children": [
      { "key": "lip1", "type": "paragraph", "children": [{ "text": "访客支持更多字段" }] }
    ]},
    { "key": "li2", "type": "list-item", "children": [
      { "key": "lip2", "type": "paragraph", "children": [{ "text": "Insight 数据集支持更多维度" }] }
    ]}
  ]
}
```
> ⚠️ 不要写成多个顶层 `numbered-list`——那样每个列表都会从 1 重新编号，编号显示 1,1,1,1。

### block-quote（注）
```json
{ "key": "q_guest", "type": "block-quote", "children": [
  { "type": "paragraph", "key": "qp_guest", "children": [{ "text": "注：职位选项取自「职位维护」，与成员管理保持一致。" }] }
]}
```
> 注意：本次最终 payload 里 `block-quote` 的 children 是直接 paragraph；以实际读回结构为准。

### image（图片块——仅在拿到永久 atlas ID 或能渲染的 URL 时使用）
```json
{
  "align": "center",
  "children": [{ "text": "" }],
  "key": "img_guest-add",
  "name": "添加编辑访客弹窗.png",
  "originHeight": 1440,
  "originUrl": "https://atlas-rc.pingcode.com/files/public/<atlasId>/origin-url",
  "originWidth": 2880,
  "size": 187453,
  "thumbUrl": "https://atlas-rc.pingcode.com/files/public/<atlasId>",
  "type": "image"
}
```
- **永久图片 URL 域名是 `atlas-rc.pingcode.com`**（不是 `atlas.pingcode.com`）。
- `originUrl/thumbUrl` 指向真实 atlas 文件 ID 时，`curl -L` 能拿到 PNG；wiki 渲染时自动带 token。
- **不要用** `pc attachments upload-file` 返回的 `download_url`（COS 临时签名，3h 过期）当正文图片——会坏图。

## 占位与图片落地流程（用户决定：手动上传）

正文里图片位置先写 paragraph 占位：`（截图：添加/编辑访客弹窗，展示职位下拉与备注输入）`。
用户在 Wiki 编辑器里把该段替换为截图即可。占位文字不要写成空 `![image.png]()`（会生成坏图片块）。

## 参考成品

一份完整成品示例（25 块：10 paragraph / 5 heading-two / 1 numbered-list / 1 block-quote / 8 image）为：
- `examples/payload_ordered.json`（完整 block payload，已脱敏，可照此结构改写）
- `examples/content.md`（对应的正文 Markdown 参考）

本 skill 包内 `examples/` 即脱敏后的示例文件。
