import os
from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

client = Anthropic(
    api_key=os.environ["PROXY_API_KEY"],
    base_url="https://api.proxyapi.ru",  # Без /v1 в конце
)

response = client.messages.create(
    model = "deepseek/deepseek-v4.1-flash-1017",
    max_tokens = 500,
    messages = [
        {"role":"user", "content": "Объясни в 2 предложениях, что такое API"}
    ]
)

for block in response.content:
    if block.type == "text":
        print(block.text)

print("Токенов на входе:", response.usage.input_tokens)
print("Токенов на выходе:", response.usage.output_tokens)