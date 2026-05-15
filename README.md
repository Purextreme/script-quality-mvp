# 多模型脚本质检 MVP

这是一个 Windows 11 本地运行的 Streamlit MVP，用于测试“Team AI 起草 → 审核 → 修正”是否比 Baseline 单模型直接出稿更稳定，并用多个 Judge 模型匿名评分。

## 安装

```bash
pip install -r requirements.txt
```

## 配置 API key

复制 `.env.example` 为 `.env`，填入：

```env
OPENROUTER_API_KEY=your_api_key_here
```

也可以在页面的 `API key` 输入框中临时填写。程序不会把 API key 保存到 `config.yaml`。

## 启动

```bash
streamlit run app.py
```

项目已在 `.streamlit/config.toml` 中设置为只监听本机：

```toml
[server]
address = "127.0.0.1"
port = 8501
```

访问地址：

```text
http://127.0.0.1:8501
```

默认 endpoint 是：

```text
https://openrouter.ai/api/v1/chat/completions
```

页面中可以直接修改 endpoint。模型名全部手动填写，不会写死。

## 使用方式

1. 填入 endpoint 和 API key。
2. 填入 drafter、reviewer、refiner、baseline、judge 模型名。
3. 在“Prompt 面板”查看或编辑 Drafter、Reviewer、Refiner、Baseline、Judge 的系统提示词。
4. 点击“测试全部模型”，检查基础回复、JSON 输出和错误信息。
5. 在“输入需求”填写产品资料、核心卖点、平台、时长、风格、限制条件和分镜数量，也可以使用充电宝、数据线、手机壳预设。
6. 在“运行任务”点击“运行 Team AI”查看起草、审核、修正版。
7. 点击“运行 Baseline”查看单模型出稿。
8. 点击“运行完整对比”生成 Team AI、Baseline 和 Judge 评分汇总。

如果结果里提示 JSON 解析失败并且说明 `finish_reason=length`，表示模型输出达到 `max_tokens` 上限后被截断。可以优先把 `max_tokens` 调高，或减少分镜数量。

页面分为：

- `模型配置`：endpoint、API key、模型名、模型测试。
- `Prompt 面板`：查看、编辑、保存或恢复各角色 Prompt。
- `输入需求`：产品信息和预设测试数据。
- `运行任务`：Team AI、Baseline、完整对比按钮。所有 API 调用只会在点击按钮后执行。
- `结果查看`：展示当前运行结果和最终报告。
- `历史记录 / 导出`：查看 `runs/` 下历史记录并下载 JSON 或 Markdown。

## Prompt 配置

`config.yaml` 中包含：

```yaml
prompts:
  drafter: ""
  reviewer: ""
  refiner: ""
  baseline: ""
  judge: ""
```

如果某个 prompt 为空，程序会自动使用 `src/prompts.py` 中的内置默认提示词。用户在页面保存 prompt 后，会写入 `config.yaml`，下次启动继续使用。

## 输出位置

默认保存到 `runs/`，每次运行创建一个时间戳目录，例如：

```text
runs/2026-05-14_21-30-45/
├─ input.json
├─ team_draft.json
├─ team_review.json
├─ team_final.json
├─ baseline_1.json
├─ baseline_2.json
├─ judge_results.json
└─ report.md
```

如果某一步失败，已完成步骤和错误信息仍会尽量保存。

## 手动测试流程

1. 填入 endpoint 和 API key。
2. 填入一个便宜模型作为 drafter/reviewer/refiner/judge。
3. 点击“测试全部模型”。
4. 输入一个简单产品需求。
5. 运行 Team AI。
6. 运行 Baseline。
7. 运行完整对比。
8. 检查 `runs/` 是否生成结果。

## 文件说明

- `app.py`：Streamlit UI。
- `src/openrouter_client.py`：OpenAI-compatible Chat Completions 请求封装。
- `src/schemas.py`：固定 JSON schema 示例和 Pydantic 模型。
- `src/prompts.py`：Drafter、Reviewer、Refiner、Baseline、Judge prompt。
- `src/workflow.py`：Team AI、Baseline 和模型测试流程。
- `src/judge.py`：匿名候选和评分汇总。
- `src/utils_json.py`：JSON 解析兜底。
- `src/storage.py`：运行结果保存和 Markdown 报告生成。
- `tests/test_json_extract.py`：JSON 提取测试。
