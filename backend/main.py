import uvicorn
import json
import os
import ast
import operator
import shutil
import webbrowser
import urllib.request
import urllib.parse
from datetime import datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from groq import Groq

os.chdir(os.path.dirname(os.path.abspath(__file__)))
load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "openai/gpt-oss-120b"

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_private_network=True,
)

class ChatRequest(BaseModel):
    message: str

@app.get("/")
def home():
    return {"status": "Agent chal raha hai"}

history = json.load(open("/tmp/memory.json")) if __import__("os").path.exists("/tmp/memory.json") else []

# ---------- Tools ----------

def get_time():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def calculator(expression):
    ops = {ast.Add: operator.add, ast.Sub: operator.sub,
           ast.Mult: operator.mul, ast.Div: operator.truediv,
           ast.Pow: operator.pow, ast.Mod: operator.mod,
           ast.USub: operator.neg}
    def ev(node):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.BinOp):
            return ops[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp):
            return ops[type(node.op)](ev(node.operand))
        raise ValueError("Galat expression")
    return str(ev(ast.parse(expression, mode="eval").body))

def save_note(text):
    with open("notes.txt", "a", encoding="utf-8") as f:
        f.write(f"[{get_time()}] {text}\n")
    return "Note save ho gaya"

def read_notes():
    if not os.path.exists("notes.txt"):
        return "Abhi koi note nahi hai"
    return open("notes.txt", encoding="utf-8").read()

def list_files():
    return ", ".join(os.listdir("."))

def read_file(filename):
    if not filename.endswith((".txt", ".md", ".json", ".csv", ".py")):
        return "Sirf txt, md, json, csv, py file parh sakta hoon"
    if not os.path.exists(filename):
        return "Ye file nahi mili"
    return open(filename, encoding="utf-8").read()[:4000]

def create_file(filename, content):
    if not filename.endswith((".txt", ".md")):
        return "Sirf txt ya md file bana sakta hoon"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(content)
    return f"{filename} ban gayi"

def get_weather(city):
    q = urllib.parse.quote(city)
    url = f"https://geocoding-api.open-meteo.com/v1/search?name={q}&count=1"
    data = json.load(urllib.request.urlopen(url))
    if not data.get("results"):
        return "Ye sheher nahi mila"
    r = data["results"][0]
    url2 = (f"https://api.open-meteo.com/v1/forecast?latitude={r['latitude']}"
            f"&longitude={r['longitude']}&current=temperature_2m,wind_speed_10m")
    w = json.load(urllib.request.urlopen(url2))["current"]
    return f"{r['name']}: {w['temperature_2m']}C, hawa {w['wind_speed_10m']} km/h"

def open_website(url):
    if not url.startswith("http"):
        url = "https://" + url
    webbrowser.open(url)
    return f"{url} khol diya"

def system_info():
    total, used, free = shutil.disk_usage(".")
    return f"Disk total {total//2**30} GB, khali {free//2**30} GB"

FUNCTIONS = {
    "get_time": get_time,
    "calculator": calculator,
    "save_note": save_note,
    "read_notes": read_notes,
    "list_files": list_files,
    "read_file": read_file,
    "create_file": create_file,
    "get_weather": get_weather,
    "open_website": open_website,
    "system_info": system_info,
}

def tool(name, desc, props=None, required=None):
    return {"type": "function", "function": {
        "name": name, "description": desc,
        "parameters": {"type": "object", "properties": props or {},
                       "required": required or []}}}

S = {"type": "string"}
tools = [
    tool("get_time", "Abhi ka waqt aur tareekh batata hai"),
    tool("calculator", "Hisaab karta hai", {"expression": S}, ["expression"]),
    tool("save_note", "Note save karta hai", {"text": S}, ["text"]),
    tool("read_notes", "Saaray save kiye hue notes parhta hai"),
    tool("list_files", "Is folder ki files dikhata hai"),
    tool("read_file", "Koi file parh kar batata hai", {"filename": S}, ["filename"]),
    tool("create_file", "Nayi txt ya md file banata hai",
         {"filename": S, "content": S}, ["filename", "content"]),
    tool("get_weather", "Kisi sheher ka mausam batata hai", {"city": S}, ["city"]),
    tool("open_website", "Browser mein website kholta hai", {"url": S}, ["url"]),
    tool("system_info", "Computer ki disk ki maloomat batata hai"),
]

# ---------- Chat ----------

@app.post("/chat")
def chat(req: ChatRequest):
    history.append({"role": "user", "content": req.message})
    messages = [{"role": "system", "content":
                 "Tum Usman ke AI agent ho. User jis zuban mein baat kare usi mein jawab do. "
                 "Jab kaam ke liye tool chahiye ho to tool istemal karo, andaza mat lagao."}] + history

    for _ in range(5):
        response = client.chat.completions.create(
            model=MODEL, messages=messages, tools=tools)
        msg = response.choices[0].message
        if not msg.tool_calls:
            break
        messages.append(msg.model_dump(exclude={"annotations", "reasoning", "executed_tools","function_call"}))
        for tc in msg.tool_calls:
            args = json.loads(tc.function.arguments or "{}")
            try:
                result = FUNCTIONS[tc.function.name](**args)
            except Exception as e:
                result = f"Error: {e}"
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "content": str(result)})

    reply = response.choices[0].message.content
    history.append({"role": "assistant", "content": reply})
    json.dump(history, open("/tmp/memory.json", "w"))
    return {"reply": reply}

@app.get("/history")
def get_history():
    return history

@app.post("/clear")
def clear_history():
    global history
    if history:
        json.dump(history, open("backup.json", "w"))
    history = []
    json.dump(history, open("/tmp/memory.json", "w"))
    return {"ok": True}

@app.post("/restore")
def restore_history():
    global history
    try:
        history = json.load(open("backup.json"))
    except:
        return {"ok": False}
    json.dump(history, open("/tmp/memory.json", "w"))
    return {"ok": True}
if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)





    

    



