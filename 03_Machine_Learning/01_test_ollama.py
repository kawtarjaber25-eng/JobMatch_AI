import requests

url = "http://localhost:11434/api/generate"

data = {
    "model": "qwen2.5:3b",
    "prompt": """
    Classe cette offre dans un domaine professionnel :

    Titre : Comptable confirmé

    Description : Gestion de la comptabilité générale,
    préparation des bilans et suivi des opérations financières.

    Domaines possibles :
    Informatique, Finance, Marketing, Design,
    RH, Commerce, Administration.

    Donne le domaine et une justification courte.
    """,
    "stream": False
}

response = requests.post(url, json=data)

print(response.json()["response"])