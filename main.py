from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
import logging
logging.basicConfig(level=logging.INFO, force=True)

from app.db import engine, Base
from app.api import router

# Création des tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="EasyCompta")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 1️⃣ API en premier (prioritaire)
app.include_router(router, prefix="/api")

# 2️⃣ Dossier frontend
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"  # Ajustez si nécessaire (ex. Path(__file__).parent / "frontend")
print(f"📁 Dossier frontend : {FRONTEND_DIR}")

# 3️⃣ Montage statique sur "/static" (évite les conflits avec les routes)
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
    print("✅ Fichiers statiques montés sur /static")
else:
    print("❌ Dossier frontend introuvable ! Vérifiez que 'frontend/' existe à la racine avec app.js, factures.html, etc.")

# 4️⃣ Route principale – Sert factures.html depuis le dossier frontend
@app.get("/")
async def serve_factures():
    factures_file = FRONTEND_DIR / "factures.html"
    if factures_file.exists():
        return FileResponse(factures_file)
    return {"error": "factures.html non trouvé"}


@app.get("/auth")
async def serve_auth():
    auth_file = FRONTEND_DIR / "auth.html"
    if auth_file.exists():
        return FileResponse(auth_file)
    return {"error": "auth.html non trouvé"}
