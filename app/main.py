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

class Match(BaseModel):
    score: int
    strengths: list[str]
    gaps: list[str]
    questions: list[str]

class VacancyAnalysis(BaseModel):
    title: str
    company: str
    seniority: str
    salary_from: int | None
    salary_to: int | None
    currency: str | None
    format :str | None
    skills: list[str]
    match: Match

class AnalyzeRequest(BaseModel):
    text: str

@app.post("/api/vacancies/analyze", response_model=VacancyAnalysis)
def analyze_vacancy(req: AnalyzeRequest) -> VacancyAnalysis:
    # для антропик
    # response = client.messages.parse(
    #     model = MODEL,
    #     max_tokens = 1500,
    #     message = [
    #         {
    #             "role": "user", 
    #             "content":
    #                 "Разбери вакансию и сравни с резюме. Оценку score ставь честно. \n\n"
    #                 f"<vacancy>\n{req.text}\n<vacancy>\n\n<resume>\n{RESUME}\n<resume>"
    #          }
    #     ],
    #     output_format = VacancyAnalysis
    # )
    # return response.parsed_output
    try:
        response = client.beta.chat.completions.parse(
            model = MODEL,
            max_tokens = 1500,
            messages = [
                {
                    "role": "user", 
                    "content":
                        "Разбери вакансию и сравни с резюме. Оценку score ставь честно. \n\n"
                        f"<vacancy>\n{req.text}\n<vacancy>\n\n"
                        f"<resume>\n{RESUME}\n<resume>"
                    }
            ],
            response_format = VacancyAnalysis        
        )
    except BadRequestError as e:
        #Модель/провайдер не поддержал response_format или схему
        raise HTTPException(
            status_code = 502,      #переделываем на 502, чтобы было понятно что проблема на строне ProxyApi
            detail = f"Модель не приняла схему ответа: {e.message}"
        )
    except (AuthenticationError, NotFoundError, RateLimitError,
            APITimeoutError, APIConnectionError, InternalServerError, APIError) as e:
        raise HTTPException(
            status_code = 502,
            detail = f"Ошибка API: {e.message}"
        )        

    message = response.choices[0].message

    # 1) Модель отказалась отвечать по схеме
    if getattr(message, "refusal", None):
        raise HTTPException(
            status_code=422,
            detail=f"Модель отказалась анализировать вакансию: {message.refusal}",
        )

    # 2) SDK не смог распарсить в Pydantic
    parsed = getattr(message, "parsed", None)
    if parsed is None:
        # Пробуем распарсить сырой JSON вручную — иногда SDK не заполняет .parsed,
        # но content содержит валидный JSON
        raw = message.content or ""
        try:
            parsed = VacancyAnalysis.model_validate_json(raw)
        except (ValidationError, ValueError) as e:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Не удалось разобрать ответ модели как VacancyAnalysis. "
                    f"Причина: {e}. Сырой ответ: {raw[:500]!r}"
                ),
            )

    # 3) Дополнительная бизнес-валидация (пример: score в диапазоне)
    if not (0 <= parsed.match.score <= 100):
        raise HTTPException(
            status_code=502,
            detail=f"Модель вернула score вне диапазона 0..100: {parsed.math.score}",
        )

    return parsed


def event(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

@app.post("/api/chat")
def chat(req: ChatRequest):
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