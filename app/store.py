import json
from pathlib import Path
from app.db import connect

DATA = Path("data")

conn = connect()

#VACANCIES = json.loads((DATA / "vacancies.json").read_text(encoding="utf-8"))
RESUME  = (DATA / "resume.md").read_text(encoding="utf-8")
#APPLICATIONS = []

def short_salary(v:dict) -> str:
    sign = {"RUB": "₽", "USD": "$", "EUR": "€"}[v["currency"]]
    return f"{v['salary_from']:,}-{v['salary_to']:,} {sign}".replace(",", " ")

def card(v:dict)->dict:
    return {"id":v["id"], "title":v["title"], "company":v["company"], "format":v["format"], "salary":short_salary(v)}