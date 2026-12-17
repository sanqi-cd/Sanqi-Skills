---
name: learning-path-designer
description: >
  把“我想学…”、转岗、备考或项目目标拆成有时间预算、练习、作品和验收标准的个性化学习路径。也可根据学习反馈重排剩余任务。Design or revise a learning roadmap with milestones and a trackable HTML map. 单个概念问答、单纯书单、出题和日历排期不触发。
license: MIT
compatibility: Text planning has no dependencies. Offline HTML rendering requires Python 3.10+ and file access. Browser storage is optional.
metadata:
  author: "sanqi-cd"
  version: "1.3.0"
  emoji: "🧭"
  description_zh: "根据目标、基础、约束和应用场景设计个性化学习路径，并输出可交互的 HTML 成长地图。"
  description_en: "Design a personalized path from beginner to practical mastery and deliver it as an interactive HTML growth map."
  overview_zh: "将模糊的学习目标转化为可执行、可验证、可复盘的成长地图。"
  overview_en: "Turn a fuzzy learning goal into an executable, verifiable, and reviewable growth map."
  platforms: "Claude Code · Codex · OpenCode · OpenClaw"
---

# 个性化学习路径

先把“学会”改写成可观察的结果。明确学习者能在什么场景、借助什么工具、独立完成什么作品或通过什么检验。用对方的用语描述能力。

## 选择这次交付

- **只有宽泛愿望**。最多问三项未给的信息，弄清用途与真实场景、现在能独立完成的事、每周可用时段与期限。已有信息不要重问。必要时看 [诊断提示](references/diagnosis-schema.md)。未获关键背景前先停在诊断，用户要求按默认值出一版时列明假设并继续。
- **目标足够清楚**。从验收任务倒推路线。缺周期时根据预算给出可选范围和取舍。截止日期固定且负荷过高时先保留能交付的最小版本，列出延期项和原因。不要承诺必定通过或上岗。
- **带着旧计划或反馈回来**。先看完成记录、作品或错题，区分没时间、不会做、换题就错、缺少反馈。保留已经通过的任务，按剩余时间重排，给出下一次复测条件。只问一周怎么调整就只调整该周。
- **明确只要文字、很短的练习或不能写文件**。按 [文字示例](references/output-templates.md) 直接给可执行内容，说明实际交付形式。完整路径默认提供单文件 HTML 和源 JSON。

## 从作品倒排练习

1. 确定起点。自评不清时用一次低成本诊断任务，如“给一份新表，独立算出三项指标并解释分母”。熟练项允许跳过，基础差距用示范和小任务补上。
2. 画出知识依赖和任务顺序。每个知识点安排一次应用，每个阶段写清解锁的能力、作品和通关标准。先让学习者做，再安排对照答案、同伴反馈或复现测试。最后换输入、限时或撤掉模板验证迁移。
3. 按人和目标选方法。考试安排闭卷回忆、间隔复测和错因复盘，项目安排最小作品、改错与独立重跑。需要选型时看 [路由规则](references/routing-rules.md)，查具体练法用 [方法库](references/methodology-catalog.md)，校准难度用 [跨领域案例](references/examples.md)。解释每种方法解决的卡点，避免只报名称。
4. 按真实可用时段核算分钟。每组写“做什么、耗时、交什么、怎样知道做对了”，包含复习与反馈，不把周末预算铺到工作日。每天 20 分钟且仅工作日可学，即每周最多 100 分钟。首个动作算入首组，预留返工余量。最后不足一周按剩余可用时段计算。
5. 写出可触发的调整规则。例如连续两次总数对不上，暂停新功能，用五行样例逐项对账，复测通过后再换文件。提前通过则增加陌生输入，不额外堆课。

## 生成成长地图

按 [v2 数据契约](references/learning-plan-schema.md) 写 `learning-plan.json`，为行动组填写阶段和预算。用 4–6 个阶段组织完整路线，按日或周连续覆盖第 1 天到最后一天，不能用一张概览卡代替后半程练习。检查阶段作品、任务和总验收互相吻合。

将 `SKILL_DIR` 指向本文件目录，`OUT` 设为用户指定位置或工作区 `learning-path-outputs/` 下的新目录。保留用户旧版。[渲染器](scripts/render_growth_map.py) 读取随包提供的 [离线模板](assets/growth-map.html)，再由 [校验器](scripts/validate_growth_map.py) 核对。

```bash
python3 "$SKILL_DIR/scripts/render_growth_map.py" "$OUT/learning-plan.json" "$OUT/growth-map.html" &&
python3 "$SKILL_DIR/scripts/validate_growth_map.py" "$OUT/growth-map.html"
```

修复数据后重跑。有浏览器时按 [交互检查](references/html-growth-map-template.md) 抽测。回复给出今天从哪一步开始、预计多久、合格样子和两份文件的位置。需要换设备或浏览器无法保存时，说明如何导出进度文件，在同一份地图上导入合并。不同版本的任务需根据旧记录重新核对。
