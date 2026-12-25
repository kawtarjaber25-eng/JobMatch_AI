import os
from dotenv import load_dotenv
from google import genai

# Charger la clé API depuis le fichier .env
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("API Key introuvable dans .env")

# Connexion à Gemini
client = genai.Client(api_key=api_key)

# Tester la connexion
response = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="Réponds simplement : JobMatch AI fonctionne correctement !"
)

print(response.text)