# Paper Explanation Quality Rubric

Score each dimension from 0 to 2. Revise any output below 10/12 or with a zero in evidence integrity.

| Dimension | 0 | 1 | 2 |
|---|---|---|---|
| Evidence integrity | Invents or overstates source content | Boundaries are stated but attribution is inconsistent | Every major claim is attributable and uncertainty is explicit |
| Explanatory clarity | Mostly translation or jargon | Some intuition but important jumps remain | Builds from problem and intuition to mechanism and consequence |
| Method accuracy | Core method is wrong or incomplete | Main flow is right but assumptions are thin | Inputs, transformations, objectives, assumptions, and formulas align |
| Experiment reading | Lists headline numbers only | Covers baselines and some results | Explains setup, metrics, comparisons, ablations, and what they do not prove |
| Reproducibility | Omits implementation details | Records some details | Separates reported values, missing details, and inferred requirements |
| Critical synthesis | Repeats the authors' conclusion | Names generic limitations | Relates evidence to claims, identifies scope, and proposes concrete follow-up tests |

## Attribution labels

- **作者陈述**: a claim explicitly made by the paper.
- **论文证据**: a result shown in a table, figure, equation, appendix, or reported observation.
- **解读**: the explainer's analogy, inference, critique, or synthesis.
- **未知**: information absent, unreadable, or unavailable in the current source.

Attach a locator such as `[p. 7]`, `[§3.2]`, `[Figure 4]`, or `[Table 2]` to major claims. If the source has no stable page numbers, use section, figure, table, or quoted heading locators.

## Worked checks (invented data)

- Table 2 reports accuracy on the same test split, 78% for A and 81% for B. The observed difference is **3 percentage points**. The relative increase is 3/78 ≈ 3.85%. Without repeated runs or uncertainty estimates, leave significance open. For error rate the preferred direction reverses.
- A model trained with more data and a new loss beats a baseline. The comparison supports a result for the whole configuration. To isolate the loss, hold data, training budget and evaluation constant and rerun both objectives.
- In a comparison, build one row per question. For each paper record version, locator, population or split, baseline, metric and uncertainty. Put the comparability judgment in its own column. Missing evidence on one side stays missing.
- For theory or reviews, score the experiment dimension on proof conditions or coverage of included studies, and reproducibility on the derivation or search procedure. Use the numeric rubric only for complete readings. Any unsupported factual claim needs correction regardless of score.

## 示例笔记片段（虚构数据）

- **作者陈述**：作者将改善归因于新损失函数 [§4]。
- **论文证据**：同一测试集上，准确率从 78% 提高到 81% [Table 2]。新配置的训练样本量也翻倍了 [§3.1]。
- **解读**：观察差值为 3 个百分点。数据量和损失函数同时改变，无法分离各自贡献。单次结果不足以判断差异是否显著。先固定训练数据和训练预算，只替换损失函数，重复运行并报告差值的波动范围。

校验器能发现标签后缺少出处。表号确实存在、两组指标定义相同、数字抄录正确，仍需回到图表和表注核对。
