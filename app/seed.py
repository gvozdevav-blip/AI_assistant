import json
import numpy as np 

from app.db import connect, create_tables
from app.embeddings import embed
from app.store import DATA

def main():
    conn = connect()
    create_tables(conn)

    conn.execute("truncate vacancies")

    vacancies = json.loads((DATA / "vacancies.json").read_text(encoding="utf-8"))


    # vectors = embed([f"{v['title']}.{v['text']}" for v in vacancies])
    
    all_texts = [f"{v['title']}.{v['text']}" for v in vacancies]
    vectors = []
    batch_size = 4  # на CPU безопаснее начинать с 4
    for i in range(0, len(all_texts), batch_size):
        batch = all_texts[i:i + batch_size]
        vectors.extend(embed(batch))
        

    for v, vector in zip(vacancies, vectors):
        conn.execute(
            """
            INSERT INTO vacancies(id, title, company, city, format, salary_from, salary_to, currency, experience, text, embedding)
            VALUES (%(id)s, %(title)s, %(company)s, %(city)s, %(format)s, %(salary_from)s, %(salary_to)s, %(currency)s, %(experience)s, %(text)s, %(embedding)s)
            """,
            {**v, "embedding":np.array(vector)}
        )

    print(f"Загружено вакансий: {len(vacancies)}")

if __name__=="__main__":
    main()