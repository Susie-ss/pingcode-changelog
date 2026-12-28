# alpha 环境截图方案（已验证稳定）

## 为什么不用 playwright-cli 的 screenshot
`playwright-cli screenshot` 在此环境持续报 "execution attempt 不存在或已关闭"（daemon 竞态）。
`eval` / `goto` / `cookie-list` 正常，但截图不可用。

## 稳定方案：独立 Node + playwright-core 注入 cookie

playwright-core 位置：用本机已安装的版本即可，例如某个 Node/npm 全局目录下的 `playwright-core`，或 `npm i playwright-core` 后从 `node_modules` 引入。若在 WorkBuddy 环境内，可用其内置 Node 依赖目录里的 `playwright-core`。

流程：
1. 登录 alpha 测试环境（地址由使用者提供），signin 页切「帐号密码登录」，账号密码由用户提供。
2. 拿登录 cookie，按 `{"name","value","domain":".pingcode.live"}` 注入。
3. `chromium.launch({channel:'chrome'})` → `context.addCookies(cookies)` → `page.goto(url)`。

```js
const { chromium } = require('playwright-core'); // 或用本机已装的绝对路径
const ALPHA_BASE_URL = process.env.ALPHA_BASE_URL || 'https://<alpha域名>'; // 由使用者提供
(async () => {
  const cookies = require('./alpha_cookies.json'); // [{name,value,domain:'.pingcode.live',path:'/'}] 由登录脚本导出，勿提交到仓库
  const browser = await chromium.launch({ channel: 'chrome' });
  const ctx = await browser.newContext({ viewport: { width: 1600, height: 900 } });
  await ctx.addCookies(cookies);
  const page = await ctx.newPage();
  await page.goto(`${ALPHA_BASE_URL}/admin/user/guests`, { waitUntil: 'domcontentloaded' });
  // SPA 加载慢：不要用 networkidle（必超时），用 domcontentloaded + waitForFunction 等目标文字出现
  await page.waitForFunction(() => document.body.innerText.includes('访客'), null, { timeout: 30000 });
  await page.screenshot({ path: 'shots/guest-list.png' });
  await browser.close();
})();
```

## 已确认的 alpha 功能入口路径
| 功能 | 路径 |
|---|---|
| 登录跳转 | `/workspace/home/overview` |
| 访客管理 | `/admin/user/guests`（添加/编辑弹窗含职位下拉、备注 0/128） |
| 职位维护 | `/admin/user/jobs`（左侧菜单「职位维护」，不是 `/positions`） |
| Insight 数据管理 | `/admin/product/insight/configuration/data-manage` → 「维度配置」tab → 新建（数据集下拉含工作项/产品需求/工单/工时） |

## 坑
- SPA 表格是 div 模拟，非 tr/td；`getByText(exact)` 常匹配 0，但 `boundingBox()` 有值，可作为定位依据。
- 大图（2880x1440）加载需 ~8 秒，截图瞬间空白别误判坏图。
- 页面中列出的路径与文案仅作示例；实际执行时以调用方提供的截图域为准，按工作项内容在页面上自行定位目标功能。

## 图片落地
截图域由此处 `ALPHA_BASE_URL` 提供；实际执行可直接用 `scripts/shot_upload.py run --url "<页面>"`，它会同时完成截图与 atlas 上传，输出可拼入 payload 的 `image` 块（上传凭证域默认 `at.pingcode.com`，由 `UPLOAD_BASE_URL` 覆盖）。若只需纯截图，PNG 存 `artifacts/pingcode-changelog/shots/`，正文先留 `（截图：xxx）` 占位由用户在编辑器手动上传。
