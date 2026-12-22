# ScriptGuard 小白操作与上线指南

这份指南带你完成：本地运行、修改代码、上传 GitHub、部署上线。

## 1. 项目文件

```text
scriptguard/
├── server.py              # 后端 API、登录、数据库、文件上传
├── core.py                # 剧本解析、Breakdown、Continuity 规则
├── static/
│   ├── index.html         # 页面结构
│   ├── styles.css         # 颜色、排版、响应式界面
│   └── app.js             # 前端交互和 API 请求
├── tests/                 # 自动化测试
├── examples/              # 示例剧本
├── requirements.txt       # Python 依赖
├── render.yaml            # Render 部署配置
├── .gitignore             # 禁止上传数据库、密码和缓存
└── README.md              # GitHub 项目主页
```

常见修改：页面文字改 `index.html`；颜色和布局改 `styles.css`；按钮行为改 `app.js`；分析逻辑改 `core.py`。

## 2. Mac 本地运行

安装 Python 3.12 和 VS Code，然后打开 Terminal：

```bash
cd 你的项目路径/scriptguard
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python server.py
```

浏览器打开 <http://127.0.0.1:8765>。停止服务器按 `Control + C`。

以后重新运行：

```bash
cd 你的项目路径/scriptguard
source .venv/bin/activate
python server.py
```

## 3. 修改后检查

```bash
python -m unittest discover -s tests -v
```

看到 `OK` 再上传。`scriptguard.db` 包含本地账户、密码哈希和剧本，已经写入 `.gitignore`，绝对不要手动上传。

## 4. 创建 GitHub 仓库

1. 登录 [GitHub](https://github.com)，点击右上角 `+` → `New repository`。
2. Repository name 填 `scriptguard`。
3. Description：`Human-in-the-loop AI pre-production agent for screenplay continuity and production breakdown.`
4. 选择 `Public`，不要勾选自动创建 README。
5. 点击 `Create repository`。

## 5. 第一次上传 GitHub

```bash
git init
git add .
git status
git commit -m "Build ScriptGuard AI pre-production agent"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/scriptguard.git
git push -u origin main
```

把 `YOUR_USERNAME` 换成你的 GitHub 用户名。执行 `git status` 时确认没有 `scriptguard.db`、`.env` 或 `.venv`。

以后更新：

```bash
git add .
git commit -m "Describe the change"
git push
```

## 6. 用 Render 上线

1. 打开 [Render](https://render.com)，使用 GitHub 登录。
2. 点击 `New +` → `Blueprint`。
3. 连接你的 `scriptguard` GitHub 仓库。
4. Render 自动读取 `render.yaml`，点击 `Apply`。
5. 等待 Build 和 Deploy 完成。
6. 获得类似 `https://scriptguard.onrender.com` 的公开网址。

如果要启用真正的大模型 Agent，在 Render 服务的 `Environment` 页面添加：

```text
OPENAI_API_KEY=你的 OpenAI API Key
OPENAI_MODEL=gpt-5-mini
```

保存后 Render 会重新部署。API Key 只能放在 Environment，不能写进代码或 GitHub。API 调用会产生费用，建议先设置账户用量上限。

部署失败时，进入服务的 `Logs`，查看最后一段红色错误。

### 免费环境的数据限制

免费 Render 服务的本地文件可能在重新部署后清空，因此账号和剧本可能重置。用于简历 Demo 没问题，但不要上传真实或保密剧本。

要永久保存数据，可以购买 Render Persistent Disk，并设置：

```text
SCRIPTGUARD_DB_PATH=/var/data/scriptguard.db
```

或者后续将 SQLite 换成 Supabase/PostgreSQL。

## 7. 上线检查清单

- 创建账户、登录和登出正常
- Sample Screenplay 能保存到 Repository
- Production Breakdown 显示正确
- 修改后出现 `Human edited`
- Continuity Risk 能保存 Human Review
- Change History 有操作记录
- AI Agent 页面显示模型、调用的 Skills、Evidence Coverage 和被拒绝的无依据结论
- 手机页面没有横向溢出

## 8. 添加 GitHub 截图

创建 `docs` 文件夹，保存 `dashboard.png`、`breakdown.png`、`repository.png`，然后在 README 加：

```markdown
![ScriptGuard Dashboard](docs/dashboard.png)
```

截图中不要出现真实邮箱、家庭地址或保密剧本。

## 9. 简历项目描述

```text
ScriptGuard — AI Pre-production Agent | Python, JavaScript, SQLite
• Built a human-in-the-loop screenplay analysis agent that parses scenes and generates production breakdowns across cast, props, wardrobe, vehicles, SFX, stunts, and scheduling risks.
• Designed persistent feedback workflows for human corrections, continuity reviews, project-scoped learned rules, and auditable change history.
• Implemented local authentication, user-isolated screenplay repositories, document ingestion, report export, responsive interfaces, and automated tests.
```

面试讲解顺序：行业问题 → Agent Skills 方案 → Human-in-the-loop 可信度 → 技术架构 → 下一步规划。

## 10. 安全提醒

- 不要提交 `scriptguard.db`、`.env`、API Key 或真实密码。
- Demo 环境不要上传未获授权的真实剧本。
- 正式商业化前需增加 HTTPS、CSRF 防护、Session 过期、密码重置和隐私条款。
