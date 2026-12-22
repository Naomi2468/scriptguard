# ScriptGuard 简历与面试描述

## 简历项目标题

**ScriptGuard — Human-in-the-loop AI Pre-production Agent**  
Python, OpenAI Responses API, JavaScript, SQLite, JSON Schema, Tool Calling

## 英文简历版本（推荐三条）

- Built a hybrid AI pre-production agent that parses screenplays and generates structured scene breakdowns across cast, props, wardrobe, vehicles, SFX, stunts, locations, and scheduling risks.
- Designed a controlled agent workflow using OpenAI Responses API, strict function calling, modular Breakdown and Continuity skills, JSON-Schema Structured Outputs, and evidence-grounding validation to reject unsupported findings.
- Implemented human-in-the-loop review, persistent corrections, project-scoped feedback rules, user authentication, screenplay repositories, audit history, document ingestion, and 12 automated tests.

## 更精简的两条版本

- Developed a hybrid screenplay-analysis agent using Python, OpenAI tool calling, Structured Outputs, and deterministic validation to generate evidence-grounded production breakdown and continuity findings.
- Built end-to-end product workflows including authentication, script repositories, human review, learned project rules, change history, report export, and responsive web interfaces.

## 中文解释

ScriptGuard 是一个面向影视前期制作的混合型 AI Agent。系统将剧本解析为场景、人物、道具、服装和制作部门需求，并检查跨场景连续性风险。大模型负责规划和语义推理，本地 Python Skills 提供确定性事实；最终输出经过 JSON Schema 和原文证据验证，再交给用户审核。

## 这个项目体现的能力

### 1. AI Agent Engineering

- 设计 Planner → Tool Calling → Structured Output → Validation 的 Agent 流程
- 将 Production Breakdown 和 Continuity Analysis 封装成可调用 Skills
- 控制 Agent 权限，避免无限循环和未经确认的自动操作

### 2. LLM Reliability

- 使用 strict function calling 和 JSON Schema
- 要求每条 finding 提供剧本原文证据
- 计算 Evidence Coverage，并拒绝 ungrounded claims
- 保留 Human Review，避免把模型建议当成事实

### 3. Full-stack Development

- Python HTTP API 和规则引擎
- HTML、CSS、Vanilla JavaScript 响应式前端
- SQLite 数据模型、用户登录、Session Cookie 和用户数据隔离
- 文件上传、项目恢复、报告导出和修改历史

### 4. Product Thinking

- 从影视制作真实工作流出发，而不是只做聊天机器人
- 将自动分析、人工修正、反馈规则和审计记录组成完整闭环
- 提供无 API Key 的 Rule Fallback，控制成本并提高可用性

### 5. Testing and Deployment

- 为 Parser、Breakdown、Feedback、Authentication 和 Grounding Validator 编写自动化测试
- 使用环境变量管理模型与 API Key
- 提供 Render 部署配置和 GitHub-ready 文档

## 面试时的 60 秒介绍

“I built ScriptGuard, a human-in-the-loop AI agent for film pre-production. It converts screenplays into structured production breakdowns and identifies continuity risks. Instead of sending the script to a model and trusting free-form text, I designed a controlled two-stage workflow: the model selects strict function tools, local Python skills return deterministic facts, and the final response must follow a JSON Schema. Every AI finding also needs an exact screenplay quote, and unsupported claims are rejected by a grounding validator. I then added human corrections, learned project rules, authentication, a screenplay repository, audit history, and a responsive web interface. The system also falls back to the local rule engine when no API key is configured.”

## GitHub Description

`Human-in-the-loop AI agent for screenplay production breakdown, continuity analysis, grounded tool calling, and auditable human review.`

## 推荐 Topics

`ai-agent`, `openai-api`, `tool-calling`, `structured-outputs`, `python`, `javascript`, `sqlite`, `screenplay`, `human-in-the-loop`, `film-production`
