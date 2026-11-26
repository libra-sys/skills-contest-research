# 三赛道项目资料爬虫 — 使用说明

围绕技能大赛三赛道（G27 新一代信息技术 / G42 人工智能 / G26 电子电器与集成电路）采集同类项目资料。
四个平台：GitHub 开源项目、论文（OpenAlex）、B站视频、小红书笔记+评论。

## 目录结构

```
crawlers/
  common/        keywords.py（关键词表） storage.py（落盘去重） rate_limit.py session.py
  github/        github_repos.py    —— GitHub 开源项目（官方 API，无需登录）
  papers/        papers.py          —— 论文（OpenAlex，免费无 key）
  bilibili/      bili_search.py     —— B站视频 + 评论（wbi 签名，匿名）
  xiaohongshu/   xhs_spider.py      —— 小红书笔记 + 评论（旧版：Playwright + 导入 cookie，风控受限）
                 xhs_cdp_spider.py  —— 小红书笔记 + 评论（新版：CDP 接管真实 Edge，推荐）
  build_summary.py                  —— 汇总生成归纳文档
data/           各平台原始 CSV/JSONL
docs/           三赛道项目资料归纳.md（由 build_summary.py 生成）
```

Python 环境：`C:\Users\吴海睿\.workbuddy\binaries\python\envs\default\Scripts\python.exe`

## ⭐ 小红书新版 CDP 爬虫（2026-11-26 新增，推荐用这个）

旧版 `xhs_spider.py` 用「导出 cookie → 注入空 Chromium」，因 cookie 与设备指纹错配触发"设备登录超限"。
新版 `xhs_cdp_spider.py` 直接 CDP 接管**已登录的真实 Edge**，cookie 与指纹同源，从根上避开风控；
详情页通过"搜索页真实点击卡片（带 xsec_token）"进入，绕过裸 URL 的 300031 风控，评论可采。

**关键坑**：Edge/Chrome 136+ 起，**用默认 user-data-dir 时 `--remote-debugging-port` 会被静默忽略**。
必须用**专用非默认目录**启动 Edge：

```bash
# 1. 退出所有 Edge
taskkill /F /IM msedge.exe
# 2. 专用 profile 启动（Git Bash）
"/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" \
  --remote-debugging-port=9222 \
  --user-data-dir="C:/Users/吴海睿/edge-xhs-profile"
# 3. 在这个 Edge 里登录小红书（一次即可，profile 会记住）
# 4. 验证：访问 http://localhost:9222/json/version 返回标准 JSON
```

采集命令（默认关键词表 = 中华传统技艺赛道 + 同类赛事活动，不限具体技艺）：

```bash
python crawlers/xiaohongshu/xhs_cdp_spider.py --dry-run              # 验证连通+登录
python crawlers/xiaohongshu/xhs_cdp_spider.py --keyword 技能大赛 --comment-top 3
python crawlers/xiaohongshu/xhs_cdp_spider.py --comment-top 3        # 全量 12 组关键词
# 输出：脚本所在目录/xhs_cdp_data/{notes.csv, comments.csv, notes_raw.jsonl}
```

登录判据用「头像存在 + 无登录按钮」，不看 cookie（未登录也会种占位 web_session）。

## 运行命令（均在 `I:\技能赛` 目录下）

```bash
# GitHub（无需登录）
python -m crawlers.github.github_repos

# 论文（OpenAlex，无需 key）
python -m crawlers.papers.papers

# B站视频 + 评论
python -m crawlers.bilibili.bili_search --comment 2

# 小红书（需先导出 cookie，见下）
python -m crawlers.xiaohongshu.xhs_spider --comment-top 3

# 汇总生成归纳文档
python crawlers/build_summary.py
```

## ⚠️ 小红书 cookie 导出（唯一需要你手动操作的一步）

小红书评论接口需要登录态。按下面任一方式导出 cookie 到 `crawlers/xiaohongshu/cookies.json`：

### 方式一（推荐，最省事）
在本机命令行执行（会自动开一个浏览器窗口，扫码登录后关闭窗口即自动保存 cookie）：

```
cd I:\技能赛
python -m playwright codegen --save-storage crawlers/xiaohongshu/cookies.json https://www.xiaohongshu.com
```

### 方式二（浏览器插件）
1. Chrome/Edge 登录小红书网页版 www.xiaohongshu.com
2. 用「EditThisCookie」插件导出 cookie（JSON 格式）
3. 存为 `crawlers/xiaohongshu/cookies.json`

导出的 cookie 含 `web_session` 等敏感登录字段，**仅本地保存、切勿外传或提交到仓库**。

## 数据文件说明

| 文件 | 字段 |
|---|---|
| `data/github/repos.csv` | star / fork / language / topics / license / updated_at |
| `data/papers/papers.csv` | title / venue / year / citationCount / doi / authors |
| `data/bili/videos.csv` | bvid / title / author / play / danmaku / pubdate |
| `data/bili/comments.csv` | bvid / comment_id / user / content / likes |
| `data/xhs/notes.csv` | note_id / title / user / likes / collects / note_url |
| `data/xhs/comments.csv` | note_id / comment_id / user / content / likes / time |

## 风控说明

- 各平台均内置随机限速 + UA 轮换 + 失败重试；同一平台接口高频采集可能触发风控，属正常现象。
- B站搜索采用「每关键词全新会话」绕频率风控；小红书必须登录态，请勿高频运行。
- ⚠️ 小红书**笔记详情页已被账号/设备级风控**：打开 `/explore/{id}` 稳定返回 error_code 300031「当前笔记暂时无法浏览」（goto、点击流、去 webdriver 特征均无法绕过）。**评论采集（`--comment-top`）当前不可用**，请勿再浪费时间；仅搜索页笔记可正常采。
- 采集内容仅作个人学习研究，勿商用、勿外发。