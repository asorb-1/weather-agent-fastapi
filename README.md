# 天气查询 Agent · FastAPI + LangGraph

用自然语言询问天气。模型决定是否调用工具，天气工具先查城市坐标，再查询气温与风速。客户端既可以等待完整的 JSON 回答，也可以通过 SSE 接收工具状态和文本片段。

**[查看校验修复](https://github.com/asorb-1/weather-agent-fastapi/commit/b44bd9505625b3a41bbaa91af53ef8ffa2187634) · [回归测试](tests/test_api.py#L49-L80) · [工具调用追踪](https://github.com/asorb-1/weather-agent-fastapi/commit/dff7fd59c2c2c3f87a603a43cc4a17682a8f061b) · [运行演示](#离线演示)**

本仓库基于 [Salada de Dados 的原始示例](https://github.com/salada-dados/langgraph-fastapi-example/tree/a4e5a61880deb415b0f6991eaa36bed34d3abe2d)。上游提供执行图、天气工具和 HTTP 接口。本分支修复两条接口的空白输入问题，扩展边界测试，并增加可选的本地调用追踪。

## 修复记录 · 空白消息仍触发模型调用

`min_length=1` 只能排除空字符串。原先发送 `{"message":"   "}` 也会进入执行图，触发一次无效的模型调用。两条路由共用 [ChatRequest](app/api/chat.py#L18-L26)，因此只需在请求校验阶段处理一次。

| 发送到两条接口的输入 | 原行为 | 修复后 | 修复后模型调用 |
| --- | --- | --- | --- |
| 三个空格、制表符加换行、全角空格 | HTTP 200 | HTTP 422，指出 `body.message` | 0 次 |
| `"  Lisbon\n"` | HTTP 200 | HTTP 200，保留原文 | 1 次 |

校验时用 `value.strip()` 判断是否全为空白，通过后返回原字符串。对于流式请求，校验发生在发送响应头之前，无效请求直接返回 422，不会开启事件流。

**回归结果**　同一组 8 个接口用例在上游版本中有 6 个失败、2 个通过。本分支全部通过。测试用 `AsyncMock` 检查模型是否被调用，并核对实际传给模型的文本。完整测试套件在 Python 3.12.5 下通过 31 项，包含上游用例。模型和天气接口均使用测试替身。

## 一次工具调用如何完成

```mermaid
flowchart LR
    C[客户端] --> V[FastAPI 校验]
    V -->|有效| A[Agent]
    V -->|无效| E[422]
    A -->|工具请求| T[天气工具]
    T -->|ToolMessage| A
    A -->|最终回答| R[JSON 或 SSE]
```

- [执行图](app/agents/graph.py) 根据模型返回的工具请求选择下一步。[天气工具](app/agents/tools.py) 通过 HTTPX 异步查询 Open-Meteo，结果回到消息列表，模型据此生成回答。
- [普通接口](app/api/chat.py) `POST /chat` 返回最终回答。模型异常或执行步数超限时返回 502。
- [流式接口](app/api/chat.py) `POST /chat/stream` 用 `tool`、`token`、`done` 传递进度。响应头发出后若执行失败，HTTP 状态仍为 200，客户端收到 `error`，不会再收到 `done`。

## 离线演示

安装依赖后，测试不需要模型密钥或外部天气服务。以下命令适用于 Windows CMD。

```bat
git clone https://github.com/asorb-1/weather-agent-fastapi.git
cd weather-agent-fastapi
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements-dev.txt
python -m pytest -q
trace_weather.cmd
```

脚本执行一次里斯本天气查询测试。下面是追踪输出，第二次进入 Agent 时已经包含工具结果。

```text
[01] POST /chat | start graph
[02] agent | HumanMessage
[03] agent | request tools
[04] get_weather | look up city coordinates
[05] get_weather | fetch temperature and wind speed
[06] agent | HumanMessage -> AIMessage -> ToolMessage
[07] agent | return text
[08] POST /chat | return final answer
```

macOS / Linux 激活虚拟环境后，可用 `STUDY_TRACE=1 python -m pytest -s -q tests/test_api.py::test_chat_runs_the_tool_and_answers` 查看同一条追踪。追踪默认关闭，只记录步骤和消息类型，不打印用户问题、工具参数或模型回答。

若要接入真实模型，请按[上游配置说明](https://github.com/salada-dados/langgraph-fastapi-example/blob/a4e5a61880deb415b0f6991eaa36bed34d3abe2d/README.md)在本机配置模型及密钥，勿提交 `.env`。本次验证范围为本地模拟测试，未验证真实模型服务或生产部署。
