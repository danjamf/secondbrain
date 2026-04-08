import os
import secrets
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pathlib import Path

from .routes import router

app = FastAPI(title="Second Brain", version="0.2.0")

security = HTTPBasic()

PASSWORD = os.getenv("SECONDBRAIN_PASSWORD")


def verify_password(credentials: HTTPBasicCredentials = Depends(security)):
    """Verify HTTP Basic Auth credentials."""
    if not PASSWORD:
        return True

    if not secrets.compare_digest(credentials.password, PASSWORD):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return True


app.include_router(router, prefix="/api")

static_path = Path(__file__).parent.parent / "web" / "static"
templates_path = Path(__file__).parent.parent / "web" / "templates"

app.mount("/static", StaticFiles(directory=static_path), name="static")
templates = Jinja2Templates(directory=templates_path)


@app.get("/")
async def index(request: Request, _auth: bool = Depends(verify_password)):
    return templates.TemplateResponse(request=request, name="index.html")
