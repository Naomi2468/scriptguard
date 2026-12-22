# ScriptGuard AI Agent 架构与面试回答

## 一句话架构

ScriptGuard 是一个 Hybrid Agent：LLM 负责规划、语义推理和选择 Skills；确定性 Python 工具负责解析和提供事实；Structured Outputs 约束返回格式；Grounding Validator 拒绝剧本中找不到证据的结论；最后由用户 Human Review。

```text
Screenplay
   ↓
LLM Planner
   ↓ strict tool calling
Breakdown Skill + Continuity Skill
   ↓ tool results
LLM Structured Output
   ↓ exact-quote validation
Grounded Findings / Rejected Claims
   ↓
Human Review + Audit Log
```

## 1. 使用了哪个模型？

默认配置是 `gpt-5-mini`，通过 `OPENAI_MODEL` 环境变量更换。选择 mini 模型是因为剧本分析以结构化抽取为主，需要控制作品集 Demo 的延迟和成本。没有 `OPENAI_API_KEY` 时系统自动退回本地规则引擎。

关键代码：`agent.py` 中的 `run_agent()` 和 `agent_status()`。

## 2. Prompt 如何设计？

System Prompt 采用四项约束：

1. 身份：谨慎的影视前期分析 Agent。
2. 规划：先选择 Skills，再使用工具结果。
3. Grounding：不得发明场景、人物和道具，每条结论必须引用剧本原文。
4. 权限边界：只提出可审核的问题，不自动作出不可逆决定。

完整 Prompt 位于 `agent.py` 的 `SYSTEM_PROMPT`，代码可审查、可版本管理。

## 3. 是否使用 Tool Calling？

是。项目使用 OpenAI Responses API 的 strict function calling，目前有两个工具：

- `inspect_production_breakdown`
- `inspect_continuity_risks`

工具参数使用 JSON Schema，设置 `strict: true` 和 `additionalProperties: false`。模型先决定调用哪些工具，Python 执行本地工具，再将结果通过 `function_call_output` 交回模型。

## 4. Agent 怎样规划和调用 Skills？

规划是一个受限的两阶段循环：

1. Planner 根据任务和工具描述选择一个或多个 Skills。
2. Orchestrator 执行工具并收集结果。
3. 模型根据工具输出生成最终分析。

这里没有做无限自主循环，避免成本和不可预测行为。Agent 只能调用白名单工具，也不能直接修改数据库或替用户确认结论。

## 5. 如何处理 Structured Output？

最终输出使用 `text.format.type = json_schema`、`strict = true`。Schema 规定：

- Skill 类型
- Scene numbers
- Title / Detail
- Exact evidence quote
- 0–1 Confidence

因此前端不需要解析自然语言段落，后端能稳定验证和存储结果。Schema 位于 `agent.py` 的 `FINDING_SCHEMA`。

## 6. 如何评估 Hallucination？

当前采用一个简单、可解释的 Grounding Eval：

- 每条结论必须给出 exact evidence quote。
- Validator 统一空格和大小写后，在原剧本中查找证据。
- 找不到证据的结论进入 `rejected_findings`，不显示为可信 finding。
- UI 展示 Evidence Coverage、Grounded Findings、Rejected Claims。

指标：

```text
Evidence Coverage = Grounded Findings / Total Generated Findings
```

测试中同时放入真实引用和虚构的 “A helicopter explodes”，验证虚构证据会被拒绝。

## 为什么仍保留 Human Review？

证据存在不等于推理一定正确。Grounding Validator 只能减少无依据结论，不能完全消除语义误判。因此所有 Agent finding 都是建议，最终状态仍由用户确认。人工修改和规则变化写入 Change History。

## 项目的合理边界

这是作品集级 Agent，而不是全自动商业生产系统。当前有：模型、Prompt、Tool Calling、Skill Router、Structured Outputs、Grounding Eval、Fallback、Human Review 和 Audit Log。暂时没有多 Agent、向量数据库或无限循环，因为它们不会显著改善当前 MVP，反而会增加复杂度和演示风险。
