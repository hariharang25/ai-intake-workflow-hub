import os
from dotenv import set_key

print("AI Workflow Hub - API Key Setup Utility")
print("========================================")
key = input("Enter your Gemini API Key (should start with AIzaSy): ").strip()

if not key:
    print("Error: Key cannot be empty.")
    exit(1)

if not key.startswith("AIzaSy"):
    print("Warning: Standard Gemini API keys usually start with 'AIzaSy'.")
    print(f"You entered a key starting with: {key[:8]}...")

# Save key to .env file
set_key(".env", "GEMINI_API_KEY", key)
print("Success: API key saved to .env file successfully!")
