# GitHub 仓库清理清单（libra-sys）

> 数据来源：`gh api /user/repos`（含私有），按创建时间/大小/最后推送分析。
> 说明：以下"无价值"判定基于**元数据**（同名批量、大小雷同、长期零更新），未逐仓读源码。删除前建议对"需确认"类仓快速扫一眼。
> ⚠️ GitHub 仓库删除**不可逆**，本文仅列候选，删除需你明确确认后执行。

## 一、几乎确定没价值（建议删）

### 1. `libra-sys/-`（私有，4.9MB，2026-05-06 建，从未再动）
- 仓库名就是一个 `-`，明显误建/手滑。内容未知但无正当用途，**首选删除**。

### 2. 2026-05-31 同日批量生成（11 个，大小高度雷同 1740–1781KB，零更新）
这一批同天创建、体积几乎一致、之后再没碰过，是典型的"一次性批量生成模板"，不是为具体需求写的：

| 仓库 | 大小 | 备注 |
|---|---|---|
| viral-content-analyzer | 30KB | 爆款分析模板 |
| technical-debt-diagnostic | 26KB | 代码债务诊断模板 |
| smart-question-generator | 28KB | 出题模板 |
| smart-meeting-minutes | 1740KB | 会议纪要模板 |
| smart-contract-reviewer | 1744KB | 合约审查模板 |
| multi-channel-content-distribution | 1765KB | 内容分发模板 |
| medical-literature-review | 1755KB | 医学文献模板 |
| industrial-equipment-diagnostics | 1745KB | 工业诊断模板 |
| financial-report-analyzer | 1750KB | 财报分析模板 |
| ecommerce-competitor-analysis | 1749KB | 电商竞品模板 |
| customer-service-quality-auditor | 1749KB | 客服质检模板 |

→ 这 11 个 + `-` 共 **12 个**，删除后基本无损失。

## 二、老实验 / 久未更新（大概率没价值，建议删或归档）

| 仓库 | 大小 | 最后推送 | 说明 |
|---|---|---|---|
| smart-glasses-management | 17MB | 2026-03-01 | 早期眼镜项目，已弃 |
| ai-glasses-platform | 5MB | 2026-03-01 | 同上 |
| web | 39KB | 2026-03-01 | 早期可视化实验 |
| zhangzhong-qiankun（私） | 279MB | 2026-06-19 | 私有且巨大，疑似转储/dump，建议先确认内容 |
| shuagent（私） | 1MB | 2026-07-02 | 私有，用途不明 |
| my-writing-style（私） | 25KB | 2026-06-10 | 写作风格 skill，已弃用可删 |

## 三、需确认（不确定，别急着删）

| 仓库 | 大小 | 最后推送 | 说明 |
|---|---|---|---|
| MedLoop | 62KB | 2026-05-28 | 智能导诊 Agent，可能是真项目 |
| InfiniShow | 288KB | 2026-07-31 | 商业洞察引擎，可能是真项目 |
| ai-workflow-orchestrator | 195KB | 2026-06-04 | 多智能体编排，可能复用 |
| FridgeChef | 33KB | 2026-09-11 | 近期还在动，可能是真在做 |
| douban-top250-analysis | 36KB | 2026-03-08 | 老分析项目 |
| subagent-evaluator / skillsbench-evaluator | 40/19KB | 2026-06/05 | 评测类，可能复用 |

## 四、近期活跃（大概率有价值，保留）

2026-08 以后持续更新的，基本是你真实在用的技能/项目：
- **fjlzy-* 系列**（campus-baishitong / hundred-doors / time-postman / campus-quest / memory-forge）—— 校园百事通参赛作品
- **dachuang-register-helper** —— 大创报名助手
- **course-reminder**（私）—— 课程提醒 App
- **cisco-knowledge-base** —— CCNA 知识库
- **vocational-skills-competition-research / screenshot-reverse-engineer / reverse-engineering-fusion / docx-to-kaoshibao / workbuddy-expert-weigher / github-practice-report / model-tier-advisor** —— WorkBuddy 技能
- **MetaFix-Orchestrator / vinyl-cv（私）** —— 近期项目

## 建议操作

1. **直接删**：`libra-sys/-` + 11 个 5-31 批量仓 = 12 个，零风险。
2. **确认后删**：第二节老实验批（尤其 zhangzhong-qiankun 279MB 先看看里面是什么）。
3. **保留**：第四节全部 + 第三节确认有价值的。
4. 删除走 `gh api -X DELETE /repos/libra-sys/<name>`，需你一句话确认。
