import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # lê o arquivo .env e coloca a GEMINI_API_KEY no ambiente

cliente = OpenAI(
    api_key=os.environ["GEMINI_API_KEY"],
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
)

# 1. Quais modelos a sua chave pode usar?
for modelo in cliente.models.list():
    if "flash" in modelo.id:
        print(modelo.id)

# 2. A primeira conversa
resposta = cliente.chat.completions.create(
    model="gemini-3.5-flash",
    messages=[
        {"role": "system", "content": "Você é um atendente de app de delivery. Responda em uma frase."},
        {"role": "user", "content": "Por que paguei mais do que o preço do cardápio?"},
    ],
    temperature=0,
)
print(resposta.choices[0].message.content)
print("Tokens usados:", resposta.usage.prompt_tokens, "+", resposta.usage.completion_tokens)