#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from .core.translator_instance import translator
from .api.routes import router as api_router

app = FastAPI(
    title="PyQTrans API Backend",
    description="Backend dịch Trung - Việt và quản lý từ điển",
    version="1.0.0"
)

# CORS middleware to allow communication from Vue.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for local dev convenience
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Wire the API router
app.include_router(api_router)

# Locate dictionaries
BASE_DIR = Path(__file__).resolve().parent.parent  # E:\LT\Transtesst
DATA_DIR = BASE_DIR / "data"
han_viet_path = DATA_DIR / "ChinesePhienAmWords.txt"
vietphrase_path = DATA_DIR / "VietPhrase.txt"
names_path = DATA_DIR / "Names.txt"
luat_nhan_path = DATA_DIR / "LuatNhan.txt"
cedict_path = DATA_DIR / "cedict_ts.u8"
thieuchuu_path = DATA_DIR / "ThieuChuu.txt"

@app.on_event("startup")
async def startup_event():
    print(f"Loading dictionaries from {DATA_DIR}...")
    try:
        translator.load_dictionaries(
            han_viet_path=han_viet_path,
            vietphrase_path=vietphrase_path,
            names_path=names_path,
            luat_nhan_path=luat_nhan_path,
            cedict_path=cedict_path,
            thieuchuu_path=thieuchuu_path
        )
        print("Dictionaries loaded successfully!")
    except Exception as e:
        print(f"CRITICAL: Failed to load dictionaries: {e}")

@app.get("/health")
def health_check():
    return {"status": "ok", "loaded": translator._is_loaded}

# Mount frontend production build static files if built
frontend_dist = BASE_DIR / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
else:
    @app.get("/")
    def index():
        return {
            "message": "PyQTrans API Backend is running. Please start the frontend dev server or build the frontend project."
        }
