import json
from app.store import VACANCIES, RESUME, APPLICATIONS, short_salary

TOOLS =[
    {
        "type": "function",
        "function": {
            "name": "filter_vacancies",
            "description": "Отфильтровать вакансии из базы по точным условиям: минимальная зарплата, валюта, формат работы, слова в тексте",
            "parameters": {
                "type": "object",
                "properties": {
                    "min_salary": {"type": "integer", "description":"Нижняя граница зарплаты в валюте currency, указанная в вакансии"},
                    "currency": {"type": "string", "enum":["USD", "RUB", "EUR"]},
                    "format": {"type": "string", "enum":["удаленно", "гибрид", "офис"] },
                    "keyword": {"type": "string", "description":"слово, которое должно быть в названии или тексте, например GO или Python"}
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_resume",
            "description": "Вернуть резюме пользователя. Вызывай когда нужно сравнить вакансию с опытом пользователя или написать сопроводительное письмо.",
            "parameters": {
                "type": "object",
                "property": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_vacancy",
            "description": "Вернуть полный текст вакансии по id",
            "parameters": {
                "type": "object",
                "property": {"vacancy_id": {"type":"integer"}},
                "required": ["vacancy_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "add_application",
            "description": "Добавить отклик в трекер откликов. Вызывай только когда пользователь попросил откликнуться или добавть вакансию в трекер",
            "parameters": {
                "type": "object",
                "property": {
                    "company": {"type":"string"},
                    "position": {"type":"string"},
                    "vacancy_id": {"type":"integer", "description":"id вакансии из базы, если она там есть"},
                    "note": {"type":"string", "description":"Короткая заметка, почему подходит, на что обратить внимание"},
                },
                "required": ["company", "position"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_application",
            "description": "Показать все отклики пользователя из трекера",
            "parameters": {
                "type": "object",
                "property": {}
            }
        }
    },
]

def filter_vacancies(min_salary=None, currency=None, format=None, keyword=None):
    result = []
    for v in VACANCIES:
        if min_salary is not None and (v["salary_to"] is None or v["salary_to"] < min_salary):
            continue
        if currency and v["currency"] != currency:
            continue
        if format and v["format"] != format:
            continue
        if keyword and keyword.lower() not in (v["title"] + v["text"]).lower():
            continue
        result.append({"id":v["id"], "title":v["title"], "company":v["company"], "format":v["format"], "salary":short_salary(v)})
    return result

def get_resume():
    return RESUME

def get_vacancy(vacancy_id:int):
    for v in VACANCIES:
        if vacancy_id == v["id"]:
            return v["text"]
    return "Вакансия не найдена"

def add_application(company:str, position:str, vacancy_id:int=None, note:str=""):
    app = {"id": len(APPLICATIONS) + 1, "company": company, "position": position, "vacancy_id": vacancy_id, "note":note, "status":"send"}
    APPLICATIONS.append(app)
    return {"added": app}

def list_application():
    return APPLICATIONS

FUNCTIONS = {
    "filter_vacancies": filter_vacancies,
    "get_resume": get_resume,
    "get_vacancy": get_vacancy,
    "add_application": add_application,
    "list_application": list_application
}

def run_tool(name: str, args: dict) -> str:
    result = FUNCTIONS[name](**args)
    return result if isinstance(result, str) else json.dumps(result, ensure_ascii = False)