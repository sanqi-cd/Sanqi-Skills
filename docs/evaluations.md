# 评测运行说明

`scripts/validate_repository.py` 只检查评测数据集结构，不执行模型评测。以下命令需要本机安装并登录 Codex CLI，会发起模型调用，因此不纳入无凭据的 GitHub Actions。

学习地图的 `npm run test:dom` 在 CI 中验证切换、勾选、进度和保存状态。CI 还会配置 Chrome 和 Playwright，在 Python 测试中验证真实浏览器布局与导出。

## 可复现的本地测试

标准检查按 [贡献说明](../CONTRIBUTING.md) 执行。PyYAML 用于检查独立复制后的五个技能包。可选浏览器测试需要 Playwright 和带中文字体的 Chrome 或 Chromium。把 `CHROME_BIN` 指向本机浏览器可执行文件，测试只读仓库示例，把临时导出放在系统临时目录。

```bash
python3 -m pip install playwright
CHROME_BIN="/path/to/chrome" python3 -m unittest discover -s tests -p test_browser_exports.py -v
```

覆盖 390 和 1500 像素宽度下的溢出、地图刷新与离线进度迁移、批量导出及导出记录、末页过长和拒绝覆盖。未设置 `CHROME_BIN` 时会跳过这三项测试。逐页查看中文断行、事实依据和配色仍然必要。

## 触发边界模拟

```bash
python3 scripts/run_evals.py routing --skill learning-path-designer --report /tmp/learning-routing.json
```

该模式逐条读取 `trigger-evals.json`，用 `SKILL.md` 的 description 模拟元数据路由，输出每条正负例的判断与总体通过率。它**不是** Codex、Claude Code 或其他客户端真实安装后的自动触发测试；发布前仍应在目标客户端抽测边界请求。

## 实际输出评分

先在目标客户端执行 `evals/evals.json` 的案例，并将每条真实执行结果保存为 JSON。每条案例的 `input_status` 标明是否可直接运行；标为 `needs_fixture` 的案例必须先提供 `fixture_requirements` 所列真实材料，不能把缺失附件当作模型失败。输入形状：

```json
{
  "skill_name": "skill-builder",
  "cases": [
    {"id": 1, "response": "实际运行后保存的完整回复和交付证据"}
  ]
}
```

然后运行：

```bash
python3 scripts/run_evals.py output --skill skill-builder --submissions /path/to/submissions.json --report /tmp/skill-builder-output.json
```

缺少的案例计为失败。评分器仅依据保存的文本判断 assertions；文件存在性、视觉质量、来源真实性和端到端工具调用仍要分别验证。案例提示词若依赖未附上的“这篇文章”等外部输入，应先补齐真实输入再执行，不能用想象的产物充数。`--limit N` 可试运行前 N 条，`--case-index N` 可单独测试第 N 条边界案例。


## 比较一次改动的实际效果

每个技能现有 8 个正例、8 个负例和 5 个输出案例。第 4、5 个输出案例可脱离外部附件执行。案例数描述覆盖范围，不能当作通过数。

1. 保持客户端、模型、原始输入和权限相同，分别对旧版和新版执行相同请求。每次用独立的空目录，运行者只看提示和原始材料，评审时再打开断言。
2. 记录是否应该触发、是否真的触发、产物位置、关键证据、额外追问和意外副作用。漏触发和误触发分开统计。结构通过但任务失败时，保留能复现的最小输入。
3. 只比较两边都执行过的案例。记录因缺附件、权限或网络而未执行的案例及原因。对外部服务使用模拟输入的测试不能代替联网验证。
