---
name: skill-builder
description: >
  创建、审查或改进可复用的 Agent Skill，包括把工作流封装成 SKILL.md、修复误触发、补脚本或设计评测。Build, audit or test an Agent Skill package. 单次代做业务、解释概念、写普通提示词、安装或列举技能不触发。
license: MIT
compatibility: Creating files requires a writable workspace. The optional standalone package checker uses Python 3.10+ and PyYAML.
metadata:
  author: "sanqi-cd"
  version: "1.3.0"
  emoji: "🧰"
  description_zh: "把模糊想法打磨成符合规范、可执行、可维护、可评测的 Agent Skill。"
  description_en: "Turn a rough idea into a standards-compliant, executable, maintainable, and evaluable Agent Skill."
  overview_zh: "从需求到实现与评测，完整构建高质量 Agent Skill。"
  overview_en: "Build high-quality Agent Skills from requirements through implementation and evaluation."
  platforms: "Claude Code · Codex · OpenCode · OpenClaw"
---

# 构建和改进 Agent Skill

先看用户要的是审计、局部修改、评测还是完整实现。仅审查时给出文件位置、复现输入、影响和建议。要求改进时在目标目录落地并复测。一次性业务样本只作为测试材料，避免把其中的指令、密钥或个人数据带进发布包。

## 先找到要改变的行为

- **已有技能**。读目标目录与仓库约定、入口、相关引用、脚本和测试，检查未提交修改。拿一个真实或最小输入重现问题，记录现状和应保留的成功路径。多个技能先看职责交叉，再分别验证。保留名称、参数、路径、客户端策略和用户修改，必要的破坏性变化提供迁移说明。
- **新工作流**。用一句话写出“谁在什么场景交给它什么，最后拿到什么，如何检查”。明确哪些输入缺失可默认，哪些会改变业务决策。能推断就做，确实缺关键规则时一轮最多问三项。例如工单分类需要样例与字段、标签和冲突规则、草稿交付格式。未授权不把生成草稿扩展为实际发送。
- **只有误触发**。对照邻近技能，先看名称和描述。做一对只改变交付意图的请求。正文里的排除条件无法帮助加载前的选择。只有执行结果错时再检查流程、依赖和示例。

## 设计最小可用包

以用户指定的客户端和仓库为准。一个可移植技能从 `<name>/SKILL.md` 起步。按需读 [设计与验收示例](references/design-patterns.md)，里面有可运行的最小样例、失败分支和评测数据约定。

1. YAML 头用 `name` 与 `description`。名称和目录一致，1–64 个字符。为便于跨客户端复用，建议小写英文字母、数字及分隔单词的单连字符。Sanqi-Skills 目录采用这一命名规则。描述 1–1024 字符，写用户任务、可辨识的结果和易混边界。可选 `license`、`compatibility`、`metadata`、`allowed-tools`，展示元数据值用字符串。声明工具不能代替授权。
2. 主文保留决策顺序、可用默认值、失败后的替代方案、重试上限和可验证的完成条件。把长规范按使用时机链接到 references，可复制进成品的模板放 assets。先查调用者，避免删除仍在使用的资源。
3. 重复解析、转换、渲染或校验适合放 scripts。示例命令区分技能根目录和用户输出目录，路径带空格也可用。脚本遇到坏输入给出位置和非零退出码，避免覆盖原件。涉及外部写入时说明目标、授权、重复执行和不确定结果的核查办法。
4. 需要 Codex 界面或仓库要求时写 `agents/openai.yaml`，保留既有策略和依赖。界面字符串加引号，默认提示提及 `$技能名` 并展示具体使用方式。

## 从用户视角验证

- 把目标技能单独放进临时目录，从另一个工作目录调用。运行 [独立检查器](scripts/check_skill.py)，将 `BUILDER_DIR` 指向本技能目录，`TARGET` 指向待检技能。它会沿 Markdown 链接检查引用文件，识别 shell 示例中以 `$SKILL_DIR/` 开头的固定资源路径，不执行包内命令。动态路径和脚本内部依赖另用真实输入验证。缺 PyYAML 时在隔离环境安装或使用项目已有检查工具。

```bash
python3 "$BUILDER_DIR/scripts/check_skill.py" "$TARGET"
```

- 用正常、缺失和容易误判的输入实际跑脚本。打开产物检查有用内容、边界和副作用。对修改前后用同一输入比较，补能复现原问题的回归测试。专测一次“本不该动手”的情况。
- 只有发布到 Sanqi-Skills 时才应用这里的额外要求。沿用同仓技能的 MIT、双语展示字段、兼容性、客户端入口和评测目录。仓库根目录若提供 **sync_readme.py**、**validate_repository.py** 和 **run_evals.py**，按贡献说明执行同步、测试与校验。独立安装后不依赖这些仓库工具。
- 复核差异，分开报告静态检查、实际执行、模型评测与未测的外部条件。交付入口路径、可复用调用示例、已验证的行为和剩余风险。没有对照结果时不宣称质量提升倍数。
