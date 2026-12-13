import json
import numpy as np
from app.store import RESUME, conn, card
from app.embeddings import embed

TOOLS =[
    {
        "type": "function",
        "function": {
            "name": "filter_vacancies",
            "description": """
                Отфильтровать вакансии из базы по точным условиям: минимальная зарплата, валюта, формат работы, слова в тексте.
                Возвращает все подходящие - используй, когда нужно посчитать вакансии и нужны точные условия.
                """,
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
                "properties": {}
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
                "properties": {"vacancy_id": {"type":"integer"}},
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
                "properties": {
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
                "properties": {}
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "update_application_status",
            "description": "Изменить статус у отклика в трекере. Вызывай только когда пользователь попросил изменит статус",
            "parameters": {
                "type": "object",
                "properties": {
                    "application_id": {"type": "integer", "description":"id отклика в трекере"},
                    "status": {"type": "string", "enum":["sent","interview","offer","rejected"]}
                },
                "required": ["application_id", "status"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_application",
            "description": "Удалить отклик из трекере. Вызывай только когда пользователь попросил удалить отклик",
            "parameters": {
                "type": "object",
                "properties": {
                    "application_id": {"type": "integer", "description":"id отклика в трекере"},
                },
                "required": ["application_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_application_all",
            "description": "Удалить все отклики. Выполнять когда пользователь попросит удалить все отклики сразу",
            "parameters": {
                "type": "object",
                "properties": {},
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_vacancies",
            "description": """
                Найти вакансии по смыслу запроса, например бэкенд с нейросетями или go в финтехе. 
                Вызывай, когда пользователь описывает вакансию словами. 
                Возвращает самые похожие, а не все подходящие
                """,
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description":"Что ищем, своими словами"},
                    "limit": {"type": "integer", "description":"Сколько вакансий вернуть, по умолчанию 5"},
                },
                "required": ["query"]
            }
        }
    },
]

def filter_vacancies(min_salary=None, currency=None, format=None, keyword=None):
    sql = "select id, title, company, format, salary_from, salary_to, currency from vacancies where 1=1"
    params = []

    if min_salary is not None:
        sql += " and salary_to >= %s"
        params.append(min_salary)

    if currency:
        sql += " and currency = %s"
        params.append(currency)

    if format:
        sql += " and translate(lower(format), 'ё', 'е') = %s"
        params.append(format.lower().replace("ё", "е"))

    if keyword:
        kw = f"%{keyword.lower().replace('ё', 'е').strip()}%"
        sql += """ and (
            translate(lower(title), 'ё', 'е') like %s
            or translate(lower(text), 'ё', 'е') like %s
        )"""
        params += [kw, kw]

    rows = conn.execute(sql + " order by id", params).fetchall()
    return [card(r) for r in rows]

    # result = []
    # for v in VACANCIES:
    #     if min_salary is not None and (v["salary_to"] is None or v["salary_to"] < min_salary):
    #         continue
    #     if currency and v["currency"] != currency:
    #         continue
    #     if format:
    #         db_format = v["format"].lower().replace("ё", "е")
    #         req_format = format.lower().replace("ё", "е")
    #         if db_format != req_format:
    #             continue
    #     if keyword:
    #         search_str = (v["title"] + " " + v["text"]).lower().replace("ё", "е")
    #         if keyword.lower().replace("ё", "е").strip() not in search_str:
    #             continue
    #     result.append({"id":v["id"], "title":v["title"], "company":v["company"], "format":v["format"], "salary":short_salary(v)})
    # return result

def get_resume():
    return RESUME

def get_vacancy(vacancy_id:int):
    row = conn.execute("SELECT text FROM vacancies where id = %s limit 1", (vacancy_id,)).fetchone() 
    return row["text"] if row else "Вакансия не найдена"
    # for v in VACANCIES:
    #     if vacancy_id == v["id"]:
    #         return v["text"]
    # return "Вакансия не найдена"

def add_application(company:str, position:str, vacancy_id:int=None, note:str=""):
    row = conn.execute("""
        INSERT INTO applications (company, position, vacancy_id, note)
        VALUES (%s, %s, %s, %s)
        RETURNING id, company, position, vacancy_id, status, note
    """, (company, position, vacancy_id, note)).fetchone()
    return {"added": row}

    # for a in APPLICATIONS:
    #     if a["company"] == company and a["vacancy_id"] == vacancy_id:
    #         return {"already_exists": a}
    # app = {"id": len(APPLICATIONS) + 1, "company": company, "position": position, "vacancy_id": vacancy_id, "note":note, "status":"sent"}
    # APPLICATIONS.append(app)
    # return {"added": app}

def list_application():
    return conn.execute("SELECT id, company, position, vacancy_id, status, note from applications order by id desc").fetchall()
    # return APPLICATIONS

def update_application_status(application_id:int, status:str):
    row = conn.execute(
        "SELECT status FROM applications WHERE id = %s",
        (application_id,)
    ).fetchone()
    if not row:
        return {"update_status_error": "Отклик не найден"}
    old_status = row["status"]
    conn.execute(
        "UPDATE applications SET status = %s WHERE id = %s",
        (status, application_id)
    )
    return {"update_status": f"У отклика изменен статус с {old_status} на {status}"}

    # for a in APPLICATIONS:
    #     if a["id"] == application_id:
    #         prev_status = a["status"]
    #         a["status"] = status
    #         return {"update_status":f"У отклика изменен статус с {prev_status} на {a["status"]} "}
    # return {"update_status_error":"Отклик не найден"}

def delete_application(application_id:int):
    row = conn.execute("""
        DELETE FROM applications
        WHERE id = %s
        RETURNING id, company, position, vacancy_id, status, note;
    """, (application_id,)).fetchone()
    if row:
        return {"deleted": row}
    return {"deleted_error": "Отклик не найден"}

    # for i, a in enumerate(APPLICATIONS):
    #     if a["id"] == application_id:
    #         del_app = {"id": a["id"], "company": a["company"], "position": a["position"], "vacancy_id": a["vacancy_id"]}
    #         del APPLICATIONS[i]
    #         return {"deleted": del_app}
    # return {"deleted_error": "Отклик не найден"}

def delete_application_all():
    row = conn.execute("TRUNCATE applications;")
    return {"deleted": "Удалены все отклики"}
    

def search_vacancies(query:str, limit:int=5):
    query_vector = np.array(embed(query)[0])
    rows = conn.execute(
        """
        SELECT id, title, company, format, salary_from, salary_to, currency, 1 - (embedding <=> %s) as similarity
        FROM vacancies
        ORDER BY embedding <=> %s
        LIMIT %s
        """,
        (query_vector, query_vector, limit)
    ).fetchall()

    # return [{**card(r), "similarity":round(r["similarity"],2)} for r in rows]
    return [{"id": r["id"], "title": r["title"], "similarity":round(r["similarity"],2)} for r in rows]

FUNCTIONS = {
    "filter_vacancies": filter_vacancies,
    "get_resume": get_resume,
    "get_vacancy": get_vacancy,
    "add_application": add_application,
    "list_application": list_application,
    "update_application_status": update_application_status,
    "delete_application": delete_application,
    "delete_application_all": delete_application_all,
    "search_vacancies": search_vacancies,
}

def run_tool(name: str, args: dict) -> str:
    result = FUNCTIONS[name](**args)
    return result if isinstance(result, str) else json.dumps(result, ensure_ascii = False)