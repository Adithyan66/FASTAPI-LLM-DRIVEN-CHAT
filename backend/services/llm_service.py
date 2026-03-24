import json
import os
from dotenv import load_dotenv
load_dotenv()
from openai import OpenAI

from models.schemas import LLMExtraction

SYSTEM_PROMPT = """You are a strict data extractor.

Extract ONLY the following fields from the user message:

- intent: "greeting" | "add_user" | "change_field" | "unknown"
- country
- state
- district
- ward
- name
- change_field (if intent is change_field)
- change_value

Rules:
- Output ONLY valid JSON
- No assumptions
- No corrections
- If not present → null
- Convert everything to lowercase
- Remove commas and extra spaces
- intent is "greeting" for messages like "hi", "hello", "hey", "good morning", etc.
- intent is "add_user" for messages like "add user", "create user", "add a new user", "add user named roy", etc.
- intent is "change_field" for messages like "change country to china", "change ward to ward2", etc.
- intent is "unknown" for anything that doesn't match the above intents but contains data fields like country/state/district/ward/name (treat as continuation of flow)

Example Output:
{
  "intent": "add_user",
  "country": "india",
  "state": null,
  "district": "alappuzha",
  "ward": null,
  "name": "roy",
  "change_field": null,
  "change_value": null
}"""


def extract_fields(user_message: str) -> LLMExtraction:
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return LLMExtraction()

    # Normalize all string values to lowercase, stripped, no commas
    for key in ["country", "state", "district", "ward", "name", "change_field", "change_value"]:
        val = data.get(key)
        if isinstance(val, str):
            data[key] = val.strip().lower().replace(",", "")
        else:
            data[key] = None

    intent = data.get("intent", "unknown")
    if intent not in ("greeting", "add_user", "change_field"):
        intent = "unknown"
    data["intent"] = intent

    return LLMExtraction(**data)
