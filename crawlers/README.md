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
  xiaohongshu/   xhs_spider.py      —— 小红书笔记 + 评论（Playwright + 登录 cookie）
  build_summary.py                  —— 汇总生成归纳文档
data/           各平台原始 CSV/JSONL
docs/           三赛道项目资料归纳.md（由 build_summary.py 生成）
```

Python 环境：`C:\Users\吴海睿\.workbuddy\binaries\python\envs\default\Scripts\python.exe`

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