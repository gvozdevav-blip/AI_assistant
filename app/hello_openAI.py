import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    api_key=os.environ["PROXY_API_KEY"],
    base_url="https://api.proxyapi.ru/v1",
)

response = client.chat.completions.create(
    model = "deepseek/deepseek-v4.1-flash-1017",
    max_tokens = 500,
    messages = [
        {"role":"user", "content": "Объясни в 2 предложениях, что такое API"}
    ]
)

print(response.choices[0].message.content)

print("Токенов на входе:", response.usage.prompt_tokens)
print("Токенов на выходе:", response.usage.completion_tokens)