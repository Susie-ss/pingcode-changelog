# 踩坑结论（全部已验证，避免重复踩）

## 1. 图片永久显示 —— 最大的坑
- **CLI `attachments upload-file` 返回的 `download_url` 是 COS 临时签名直链**（q-sign-time，有效期约 3h）。几小时后必 403 坏图。
- 用它当 block 图片块的 `originUrl/thumbUrl` 能**临时**渲染正常（已验证：正式页 28 块 / 8 图片块写入后浏览器渲染正常），但不持久。
- **永久图片 URL**：`https://atlas-rc.pingcode.com/files/public/<真实atlasId>/origin-url`，需 atlas 上传生成真实 ID。
  - 域名必须是 `atlas-rc.pingcode.com`，不是 `atlas.pingcode.com`（后者坏图）。
  - 不能用 CLI 附件 ID 冒充 atlas ID。
- **2026-12-25 已打通自动化**：`scripts/shot_upload.py` 走 Playwright 持久登录态 → 自动取 JWT → 上传 atlas → 输出 image block。手动上传仍作备选（`（截图：xxx）` 占位）。

## 2. 编辑器上传自动化的历史障碍与绕法
- 浏览器插件工具集：无 JS 执行 / 无 file input 上传 / 无 cookie 读取 / 无真实粘贴 → **绕法：改用 Playwright 独立进程**，不走插件工具。
- 系统剪贴板合成粘贴 / System Events 原生文件对话框 `-10004` / `pbpaste` 拦截 → **绕法：不走编辑器 UI，直接调 atlas 上传接口**。
- 登录态使用 Playwright 独立持久 profile（`login --role shot|upload`），**仅访问脚本自身保存的登录态，不访问系统浏览器数据或系统凭据**。
- 上传域登录触发滑块时：重新运行 `login --role upload` 在浏览器窗口完成验证，或手动传 `--token <JWT>`。
- 上传凭证接口 `GET <UPLOAD_BASE_URL>/api/typhon/secret/file/upload-token` 需目标域登录态，返回 `data.value` 即 JWT；上传 `POST <ATLAS_BASE_URL>/file/upload?token=<JWT>&scope=3`（multipart，字段名 `file`）。
- **scope 必须是数字**：`3`=publicImage（Wiki 正文图）、`1`=attachment；写成 `rich-editor-scope` 等字符串会报 `400400 Unknown scope`。
- **ID 坑**：上传响应顶层 `oid` 只是请求追踪号，真正的 atlas ID 在 `data._id`；图片块 `originUrl` 和 `thumbUrl` 都必须写成 `<ATLAS_BASE_URL>/files/public/<atlasId>/origin-url`，`thumbUrl` 少了 `/origin-url` 会报 `400400 Invalid input` 且页面图片不显示。
- **接口坑**：上传接口即使业务失败也返回 **HTTP 200**，错误在 JSON 的 `code` 字段（如 `400401 invalid token`、`400401 invalid signature`、`400400 Unknown scope`），脚本必须显式校验 `code`，不能只看 HTTP 状态。
- CLI `attachments upload-file` 的 `download_url` 是 COS 临时签名链接（约 3h 过期），写进 Wiki 正文会坏图；即便写入后后端也不会自动转存 atlas。
- **虚拟滚动误判**：Wiki 页面属性 `enable_virtual_scroll: 1` 时，前端 Slate 只渲染视口附近的 block；视口 1000px 下末尾段落不在 DOM，`document.body.innerText` 搜不到，容易误判成「写入丢失」。服务端 `GET /api/wiki/pages/<短ID>?space_id=<SPACE>` 返回的 `data.value.document` 含全部 13 块；把视口提到 2200px 后末段正常渲染。核验应看服务端 document 或调大视口，不要据此重复改写 payload。

## 3. 发布/迭代/标签来源识别（已纠正）
- 之前误判"CLI 读不到发布→工作项映射，只能靠浏览器"——**错误**。实测 CLI 完全支持，只是 ID 用法不对。
- 链接里的短 ID（如 `abc123`）是前端 ID，**不是** Open API 的 release ID：`pc pjm release get <短ID>` 返回 404「资源路径错误」。
- 正确做法：`pc pjm release list --project-id <PID> --name "vX.Y.Z"` 拿完整 24 位 id，再 `pc pjm workitem list --project-id <PID> --release-id <RID>` 读出工作项。
- `--release-id/--sprint-id/--tag-id` 必须同时带 `--project-id`，否则 500 内部错误。
- 迭代、标签同理：`sprint list`/`tag list` 按名称取 id → `workitem list --sprint-id/--tag-id`。
- `workitem get` 只认纯数字，不能带项目前缀（`--identifier` 报 invalid digit）。

## 4. 「更新内容」有序列表结构
- 历史更新日志用的是**一个** `numbered-list` 块，children 为多个 `list-item`。
- 若写成多个顶层 `numbered-list`，编号显示 1,1,1,1（错误）。
- 最终已构造 `payload_ordered.json` 修正为单一列表，浏览器验证编号 1-4 正常。

## 5. 正文撰写规范（对齐空间惯例）
- 顶部 `更新时间：xxxx年xx月xx日` + `## 更新内容` 编号列表。
- 每个功能一个 `## 直接功能名`（不带【】）。
- 功能级概括 + 分步截图说明（每步一句引导 + 一张图）。
- 内容粒度到功能/步骤级，不到字段必填级。
- 图片放描述下方，不要放引用块。
- 空 `![image.png]()` 会生成坏图片块——用文字占位。

## 6. 图文错配与速度陷阱
- **按占位顺序依次填图是严重错误**：批量截图产出的图片数组必须与正文段落按语义匹配，不能按生成顺序塞进前 N 个 `（截图：xxx）` 占位。落位前逐张核对画面（查看 PNG 或 DOM 关键控件），不匹配就留文字占位，绝不硬塞。
- 表格列被视口裁掉时（如 1600px 只显示前几列），调宽视口（如 2200px）重拍，不要把缺列的图当成「展示新增列」。
- 弹窗、名片等交互画面需要主动点击才能出现，只截列表页会漏掉关键功能；找不到独立画面时留文字占位由使用者补图。
- 多图逐张调用 `run` 会重复启动 Chrome 与取 JWT，单篇耗时可达 1 小时；改用 `batch` 一次会话批量截图 + 单次 JWT，3 张图约 10–15 秒。但**速度优化不得牺牲图文准确性**。
- 重做/纠正已有页面时，先清空为占位段落再从 0 构造，避免旧措辞与旧图残留。

## 7. 其他
- `pc` 命令名不是 `pingcode`；`@pingcode/cli@next` 装出来是 `pc`。
- playwright-cli 版本 `0.1.13`，无 `--extension` 选项；支持 `attach`/`state-save`/`state-load`/`screenshot`，但 screenshot 在本环境不可靠。
- iShot 是 `iShot Pro.app`，无 URL scheme，程序不可直接调用；其产物是系统剪贴板 PNG，可由剪贴板写入模拟。
