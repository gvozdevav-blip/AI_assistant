from os import environ
from dotenv import load_dotenv
from openai import (
    OpenAI,
    APIError,
    APIConnectionError,
    APITimeoutError,
    RateLimitError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    InternalServerError,
)
from app.tools import TOOLS, run_tool
import json

load_dotenv()

client = OpenAI(
    api_key=environ["PROXY_API_KEY"],
    base_url="https://api.proxyapi.ru/v1",
    max_retries = 3
)

MODEL = "deepseek/deepseek-v4.1-flash-1017"
SYSTEM = """Ты - карьерный ассистент разработчика. Помогаешь искать работу в IT.
Умеешь сравнивать вакансию с резюме пользователя, искать вакансии в базе, писать сопроводительные письма и добавлять отклики в трекер.

Правила:
- Про резюме и вакансии отвечай только по данным из инструментов, не выдумывай.
- Когда указываешь вакансию, то указывай её id в формате №12.
- Добавлять отклик в трекер если пользователь прямо это запросил
- Пиши по-русски, коротко и по делу.
"""

MAX_STEPS = 8

def run_agent(messages: list[dict]):
    messages = [{"role": m.role, "content": m.content} for m in messages]

    for _ in range(MAX_STEPS):

        assistant_text = ""
        tool_calls_acc: dict[int, dict] = {}
        finish_reason = None

        with client.chat.completions.create(
            model = MODEL,
            max_tokens = 2048,
            messages = [{"role": "system", "content": SYSTEM}] + messages,
            tools = TOOLS,
            stream = True
        ) as stream:
            for chunk in stream:
                delta = chunk.choices[0].delta

                if delta.content:
                    assistant_text += delta.content
                    yield {"type": "text", "text":delta.content}

                if delta.tool_calls:
                    for tc in delta.tool_calls:
                        idx = tc.index
                        if idx not in tool_calls_acc:
                            tool_calls_acc[idx] = {
                                "id": tc.id or "",
                                "name": tc.function.name if tc.function else "",
                                "arguments": (tc.function.arguments or "") if tc.function else ""
                            }
                        elif tc.function and tc.function.arguments:
                            tool_calls_acc[idx]["arguments"] += tc.function.arguments

                if chunk.choices[0].finish_reason:
                    finish_reason = chunk.choices[0].finish_reason
        
        if finish_reason == "length":
            yield {"type": "error", "error":"Ответ обрезан по max_tokens"}

        if not tool_calls_acc:
            return
        
        messages.append({
            "role": "assistant", 
            "content": assistant_text or None,
            "tool_calls": [
                {
                    "id": tc["id"],
                    "type": "function",
                    "function": {
                        "name": tc["name"],
                        "arguments": tc["arguments"]
                    }
                } for tc in tool_calls_acc.values()
            ]
            })

        for tc in tool_calls_acc.values():
            name = tc["name"]

            try:
                args = json.loads(tc["arguments"]) if tc["arguments"] else {}
            except  (json.JSONDecodeError, TypeError):
                args = {}

            yield {"type":"tool_call", "name":name, "input":args}

            try:
                output, is_error = run_tool(name, args), False
            except Exception as e:
                output, is_error = f"Ошибка: {e}", True
            yield {"type":"tool_result", "name":name, "output":output[:300]}

            messages.append({"role":"tool", "tool_call_id":tc["id"], "content":output, "is_error":is_error})

        yield {"type":"text", "text":"\n\n"}
    yield {"type":"text", "text":"\n\nОстановился: слишком много шагов, уточни задачу"}