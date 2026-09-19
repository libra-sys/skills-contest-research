# GitHub 同类型爬虫参考 + 小红书风控根因分析

> 调研时间：2026-09-12
> 背景：用 Playwright（联想浏览器内核）+ 导入 cookie 的方式爬小红书，触发"电脑设备登录超限 / 账号被风控检测"

---

## 一、GitHub 同类型爬虫参考（3 个主流项目）

### 1. MediaCrawler（NanmiCoder/MediaCrawler）
- **Stars**：26,000+，覆盖 xhs / dy / ks / bili / wb / tieba / zhihu 七平台
- **核心技术路线**：
  - 默认**走 CDP 模式连接本机已登录的真实 Chrome**，而不是 Playwright 启动一个干净的 Chromium
  - 原因（官方设计说明）：复用本机浏览器的 cookie、历史行为、扩展，指纹（字体/Canvas/WebGL）已稳定很久，看起来更像"真人"
  - 风控更倾向拦截"无头浏览器"，而不是"真人用的 Chrome 远程调试"
- **关键配置**：`config/base_config.py` 里 `ENABLE_CDP_MODE = True`；Chrome 开 `chrome://inspect/#remote-debugging` 勾选 Allow remote debugging
- **xiaohongshu 专用**：2026-06 最新一次签名算法轮换后，72 小时内接入 `xhshow` 签名库补上 x-s / x-s-common / x-rap-param 四个头

### 2. xhshow（Cloxl/xhshow）
- **定位**：小红书请求签名生成库（纯 Python，无需 JS 逆向）
- **能力**：生成 `x-s`、`x-s-common`、`x-rap-param`、`x-t`、`x-b3-traceid`、`x-xray-traceid` 等请求头
- **用法**：`client.sign_headers_get(uri, cookies, params)` → 拿到 headers 后直接用 `requests` 调 API，**完全不打开浏览器**
- **依赖**：仅需 `a1` + `web_session` + `webId` 这几个 cookie
- **意义**：这是 2026 年最稳的"API 直连"路线，绕开了浏览器渲染和自动化特征检测

### 3. xhs 库（reajason/xhs）
- **定位**：小红书 Web 端请求封装库
- **签名路线**：用 Playwright 启动浏览器 → 在浏览器环境里执行 `window._webmsxyw(url, data)` 拿到 `x-s` / `x-t` → 再用 requests 带签名调 API
- **特点**：签名在真实浏览器 JS 环境算，比纯 Python 逆向更抗轮换；但依然要养一个浏览器实例

### 三者技术路线对比

| 项目 | 是否开浏览器 | 签名方式 | 指纹来源 | 风控抗性 |
|---|---|---|---|---|
| MediaCrawler (CDP) | 复用真实 Chrome | 浏览器内算 | 本机真实指纹 | ★★★★★ |
| xhshow | 不开 | 纯 Python 算法 | 无需指纹 | ★★★★☆（靠签名+住宅IP） |
| xhs 库 | 开（算签名用） | 浏览器内算 | 浏览器实例 | ★★★☆☆ |
| **我们的脚本** | 开（空 user_data） | 无（直接渲染截图） | **全新空指纹** | ★☆☆☆☆ |

---

## 二、小红书风控机制（自研"Shield"栈，非 Cloudflare）

根据 2026 年多个来源（Scraperly 评测、CSDN 逆向分析）归纳，小红书是**全自研反爬栈**，有 4 层防御：

1. **动态签名验证**：每个 API 请求必须带 `x-s`（对 URI+body+cookie 的 HMAC 签名）、`x-t`（时间戳 nonce）、`x-s-common`（平台/设备上下文）、`X-B3-Traceid`。算法约每 4–6 周轮换一次。
2. **浏览器指纹检测**：Canvas / WebGL / 字体枚举 / 时区 / 语言 / 屏幕缩放比联合哈希。空 Chromium 实例的指纹高度可预测（canvas 哈希重复率 > 92% 直接判机器）。
3. **行为验证**：鼠标轨迹贝塞尔拟合度、点击间隔熵值、是否首页停留再跳转。
4. **请求频控 + 设备绑定**：IP + 设备 ID + 账号三维限流；**Cookie 与设备指纹绑定**（session 绑 device_id），跨环境复用 cookie 直接失效。

> 红线：**Cookie 与设备指纹必须同源生成，禁止跨环境复用。** 这正是我们踩的坑。

---

## 三、为什么我们的方案被检测（根因）

我们当前的 `visual_capture.py` / `text_extract.py` 做法是：
- `executable_path = 联想浏览器 SLBrowser.exe`（用它的内核）
- `user_data_dir = .xhs-profile`（**空目录，全新用户数据**）
- 启动后 `add_cookies(用户真实浏览器导出的 cookies.json)`

问题链：
1. **指纹错配**：内核是联想浏览器，但 user_data 是空的 → Canvas/WebGL/字体指纹是全新的、与 cookie 来源设备不一致
2. **Cookie 跨环境**：cookie 来自用户真实联想浏览器，却被注入到一个"新设备"实例 → 小红书校验 `session ↔ device_id` 不匹配 → **"电脑设备登录超限，请重新登录"**
3. **自动化特征残留**：Playwright 的 CDP 连接、`navigator.webdriver`、无历史行为轨迹，即使加了 `--disable-blink-features=AutomationControlled` 也掩盖不全
4. **频率**：多关键词连续跑 + scroll 间隔偏短，叠加上述特征，被判定为机器

**结论**：不是"爬太快"，是"用错环境 + 错配 cookie"。正确路线是**让 cookie 和它的原生设备指纹待在一起**。

---

## 四、正确方案（按可行性排序）

### 方案 A：CDP 复用本机已登录的真实联想浏览器（推荐，MediaCrawler 同款思路）
- 直接用**联想浏览器的真实 user_data 目录**作为 `user_data_dir`（cookie + 指纹同源，天然匹配）
- 或：手动启动联想浏览器加 `--remote-debugging-port=9222`，Playwright 用 `chromium.connect_over_cdp("http://127.0.0.1:9222")` 接管
- 优点：指纹 100% 真实，cookie 已在里面，几乎不会被"设备超限"拦
- 前提：需要先找到联想浏览器的 user_data 真实路径

### 方案 B：xhshow 纯 API 签名直连（最稳，但需有效 cookie）
- `pip install xhshow` → 用 `a1` / `web_session` / `webId` 生成签名头 → `requests` 直接调 `/api/sns/web/v1/feed` 等接口
- 不开浏览器，无自动化特征，无渲染卡死
- **但**：当前账号已被风控，cookie 可能已被标记，需等账号冷却后换新 cookie 才稳

### 方案 C：降频 + stealth（只能缓解，治标不治本）
- 加 `playwright-stealth` / `stealth.min.js` 覆盖 `navigator.webdriver`、伪造 plugins
- 单日 ≤ 50 条、间隔 3–8 秒、首页停留再跳转
- 不解决 cookie 跨环境问题，仍会触发设备超限

---

## 五、当前账号状态与紧急建议

⚠️ **账号已被风控检测，建议立即停止一切自动化请求，让风控冷却 24–48 小时。**
- 已有案例：用无头浏览器爬内容 → 账号限流 + 禁言 7 天，申诉无门
- 反复触发"设备超限"会升级为更重的处罚
- 冷却期间不要再用该账号登录任何自动化实例

### 冷却期内的替代交付方案（不影响主目标）
主目标是"技能赛 + 信息素养大赛资料收集"。小红书 UGC 只是补充，可先用：
1. 已有 2 张搜索截图（已提取获奖名单/热门话题）→ 纳入分析
2. 网络公开调研（世校赛承办院校、AI+信息素养大赛赛程）→ 已有报告
3. 等账号冷却后，用方案 A（CDP 复用真实浏览器）补采帖子+评论

---

## 六、关键教训（可沉淀为 skill）
1. **小红书 cookie 不能跨环境复用**——必须与原生设备指纹同源
2. **优先 CDP 接管本机真实浏览器**，而非 Playwright 启动空 Chromium
3. **纯 API 签名（xhshow）最稳**，但依赖有效且未被标记的 cookie
4. **账号被风控先停手冷却**，越操作越重
5. 截图渲染卡死的本质是 Playwright 等页面稳定 + 小红书 React 持续渲染，应改用 CDP `Page.captureScreenshot` 或直接 API 取数
