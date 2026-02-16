from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from gtts import gTTS
import os
import time
import hashlib
from datetime import datetime

# -----------------------
# App Setup
# -----------------------
app = FastAPI()

CACHE_DIR = "multi_user_cache"
os.makedirs(CACHE_DIR, exist_ok=True)

# -----------------------
# Fake Database (Users)
# -----------------------
users = {
    "user1-key": {
        "username": "user1",
        "monthly_limit": 5000,
        "used_characters": 0,
        "last_request_time": 0,
        "request_count": 0
    },
    "user2-key": {
        "username": "user2",
        "monthly_limit": 3000,
        "used_characters": 0,
        "last_request_time": 0,
        "request_count": 0
    },
    "admin-key": {
        "username": "admin",
        "role": "admin"
    }
}

usage_logs = []

# -----------------------
# Request Model
# -----------------------
class TTSRequest(BaseModel):
    text: str

# -----------------------
# Helper Functions
# -----------------------
def validate_user(api_key: str):
    if api_key not in users:
        raise HTTPException(status_code=401, detail="Invalid API Key")
    return users[api_key]

RATE_LIMIT = 5

def check_rate_limit(user):
    current_time = time.time()

    if current_time - user["last_request_time"] > 60:
        user["request_count"] = 0
        user["last_request_time"] = current_time

    if user["request_count"] >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    user["request_count"] += 1

def check_monthly_limit(user, text_length):
    if user["used_characters"] + text_length > user["monthly_limit"]:
        raise HTTPException(status_code=403, detail="Monthly usage limit exceeded")

# -----------------------
# TTS Endpoint
# -----------------------
@app.post("/tts")
def generate_tts(request: TTSRequest, x_api_key: str = Header(...)):

    start_time = time.time()

    user = validate_user(x_api_key)

    if user.get("role") == "admin":
        raise HTTPException(status_code=403, detail="Admin cannot generate TTS")

    text_length = len(request.text)

    check_rate_limit(user)
    check_monthly_limit(user, text_length)

    text_hash = hashlib.sha256(request.text.encode()).hexdigest()
    file_path = os.path.join(CACHE_DIR, f"{text_hash}.mp3")

    if not os.path.exists(file_path):
        tts = gTTS(text=request.text, lang="en")
        tts.save(file_path)

    file_size = os.path.getsize(file_path)

    user["used_characters"] += text_length

    end_time = time.time()

    usage_logs.append({
        "username": user["username"],
        "text_length": text_length,
        "file_size": file_size,
        "time_taken": round(end_time - start_time, 4),
        "timestamp": str(datetime.now())
    })

    return FileResponse(file_path, media_type="audio/mpeg", filename="speech.mp3")

# -----------------------
# Admin Report Endpoint
# -----------------------
@app.get("/admin/report")
def admin_report(x_api_key: str = Header(...)):

    user = validate_user(x_api_key)

    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")

    return {
        "total_requests": len(usage_logs),
        "usage_logs": usage_logs
    }
