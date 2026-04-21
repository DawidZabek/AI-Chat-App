from dotenv import load_dotenv
from google import genai
import os

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

while True:
    user_input = input("Ty: ")
    
    if user_input.lower() in ["exit", "quit"]:
        break

    response = client.models.generate_content(
        #model="gemini-3.1-flash-lite-preview",
        #model="gemma-3-27B",
        #model="gemini-2.5-flash-preview",
        model="gemini-2.5-flash-preview",
        contents=user_input
    )

    print("AI:", response.text)