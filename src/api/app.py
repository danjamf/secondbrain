import os
import secrets
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pathlib import Path

from ..db import init_db
from .routes import router

app = FastAPI(title="Second Brain", version="0.1.0")

security = HTTPBasic()

WEB_PASSWORD = os.getenv("SECONDBRAIN_WEB_PASSWORD") or os.getenv("SECONDBRAIN_API_KEY")


def verify_password(credentials: HTTPBasicCredentials = Depends(security)):
    """Verify HTTP Basic Auth credentials."""
    if not WEB_PASSWORD:
        # No password configured = auth disabled
        return True

    # Username can be anything, we only check password
    if not secrets.compare_digest(credentials.password, WEB_PASSWORD):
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


@app.on_event("startup")
def startup():
    init_db()


@app.get("/")
async def index(request: Request, _auth: bool = Depends(verify_password)):
    return templates.TemplateResponse(request=request, name="index.html")
