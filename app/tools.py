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
    }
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

FUNCTIONS = {
    "filter_vacancies": filter_vacancies
}

def run_tool(name: str, args: dict) -> str:
    result = FUNCTIONS[name](**args)
    return result if isinstance(result, str) else json.dumps(result, ensure_ascii = False)