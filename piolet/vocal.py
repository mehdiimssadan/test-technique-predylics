import os

def transcrire_gemini(audio: bytes, mime: str) -> str:
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    reponse = client.models.generate_content(
        model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash"),
        contents=[types.Part.from_bytes(data=audio, mime_type=mime.split(";")[0].strip()),
                  "Transcris fidèlement ce message vocal en français. Réponds uniquement par la transcription."],
        config=types.GenerateContentConfig(temperature=0))
    return (reponse.text or "").strip()