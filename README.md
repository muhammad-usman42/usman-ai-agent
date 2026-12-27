# Usman AI Agent

A personal AI agent built with Python, FastAPI, and the Groq API.

## What it can do

- Answer questions using an LLM
- Check live weather for any city
- Do calculations
- Save and read notes
- Remember past conversations

## Tech used

- Python
- FastAPI
- Groq API (Llama model)
- HTML, CSS, JavaScript

## How to run

1. Install the required packages:

   pip install -r backend/requirements.txt

2. Create a file named `.env` inside the `backend` folder and add your Groq API key:

   GROQ_API_KEY=your_key_here

3. Start the server:

   cd backend
   uvicorn main:app --reload

4. Open `frontend/index.html` in your browser.

## Author

Muhammad Usman

