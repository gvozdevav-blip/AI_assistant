import os
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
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
from dotenv import load_dotenv
from pydantic import BaseModel
import json
from pathlib import Path

load_dotenv()

client = OpenAI(
    api_key=os.environ["PROXY_API_KEY"],
    base_url="https://api.proxyapi.ru/v1",
    max_retries = 3
)

MODEL = "deepseek/deepseek-v4.1-flash-1017"
SYSTEM = """Ты - карьерный ассистент разработчика. Помогаешь искать работу в IT:
разбирать вакансии, готовиться к собеседованиям, писать сопроводительные письма.
Пиши по-русски, коротко и по делу.
"""

DATA = Path("data")
VACANCIES = json.loads((DATA / "vacancies.json").read_text(encoding="utf-8"))
RESUME  = (DATA / "resume.md").read_text(encoding="utf-8")

app = FastAPI()

class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: list[Message]

# class ChatRequest(BaseModel):
#     messages: list[dict]

def event(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

@app.post("/api/chat")
def chat(req: ChatRequest):
    # без стриминга
    # def events():
    #     response = client.chat.completions.create(
    #         model = MODEL,            
    #         max_tokens = 1024,
    #         messages = [{"role": "system", "content": SYSTEM}] + req.messages
    #         )
        
    #     text = response.choices[0].message.content
    #     yield event({"type":"text", "text":text})
    #     yield event({"type":"done"})

    # со стримингом
    def events():
        try:
            with client.chat.completions.create(
                model = MODEL,            
                max_tokens = 1024,
                messages = [{"role": "system", "content": SYSTEM}] + [
                    {"role": m.role, "content": m.content} for m in req.messages
                ],
                stream = True
            ) as stream:
                for chunk in stream:
                    delta = chunk.choices[0].delta.content
                    if delta:
                        yield event({"type":"text", "text":delta})
        except AuthenticationError as e:
            yield event({"type": "error", "error": f"Неверный API-ключ: {e.message}"})
        except NotFoundError as e:
            yield event({"type": "error", "error": f"Модель не найдена: {e.message}"})
        except BadRequestError as e:
            yield event({"type": "error", "error": f"Некорректный запрос: {e.message}"})
        except RateLimitError as e:
            yield event({"type": "error", "error": f"Лимит запросов: {e.message}"})
        except APITimeoutError:
            yield event({"type": "error", "error": "Таймаут запроса к API"})
        except APIConnectionError as e:
            yield event({"type": "error", "error": f"Нет связи с API: {e}"})
        except InternalServerError as e:
            yield event({"type": "error", "error": f"Ошибка на стороне API: {e.message}"})
        except APIError as e:
            yield event({"type": "error", "error": f"Ошибка API ({e.status_code}): {e.message}"})
        finally:
            yield event({"type":"done"})

    return StreamingResponse(
        events(), 
        media_type = "text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )

@app.get("/api/vacancies")
def list_vacancies():
    return [
        {
            "id":v["id"],
            "title":v["title"],
            "company":v["company"],
            "city":v["city"],
            "format":v["format"],
            "salary":short_salary(v)
        } for v in VACANCIES
    ]

@app.get("/api/vacancies/{vacancy_id}")
def get_vacancy(vacancy_id: int):
    for v in VACANCIES:
        if v["id"] == vacancy_id:
            return v
    raise HTTPException(404, "Вакансия не найдена")

@app.get("/api/resume")
def get_resume():
    return {"text": RESUME}

def short_salary(v:dict) -> str:
    sign = {"RUB": "₽", "USD": "$", "EUR": "€"}[v["currency"]]
    return f"{v["salary_from"]:,}-{v["salary_to"]:,} {sign}".replace(",", " ")

app.mount("/", StaticFiles(directory="web",html = True), name = "web")