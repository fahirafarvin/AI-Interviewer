from contextlib import asynccontextmanager
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from dotenv import load_dotenv

load_dotenv()

from app.api.auth_routes import router as auth_router
from app.api.interview_routes import router as interview_router
from app.api.resume_routes import router as resume_router
from app.api.result_routes import router as result_router
from app.database.connection import get_db
from app.database.db_setup import init_db
from app.services.auth_service import get_session

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI Interview Practice Platform", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "frontend" / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "frontend" / "templates")


@app.get("/_stcore/health", include_in_schema=False)
def streamlit_health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def home(request: Request):
    return templates.TemplateResponse(request=request, name="landing.html", context={})


@app.get("/login", include_in_schema=False)
def login_page(request: Request):
    next_path = request.query_params.get("next", "")
    if not next_path.startswith("/") or next_path.startswith("//") or "\\" in next_path:
        next_path = "/practice"
    return templates.TemplateResponse(
        request=request, name="login.html", context={"next_path": next_path}
    )


@app.get("/signup", include_in_schema=False)
def signup_page(request: Request):
    return templates.TemplateResponse(request=request, name="signup.html", context={})


@app.get("/practice", include_in_schema=False)
def practice_page(request: Request, db: Session = Depends(get_db)):
    if not get_session(request, db):
        return RedirectResponse("/login?next=%2Fpractice", status_code=303)
    return templates.TemplateResponse(request=request, name="index.html", context={})


def require_access(request: Request, db: Session = Depends(get_db)):
    if not get_session(request, db):
        raise HTTPException(status_code=401, detail="Please sign in or try the demo to continue.")


app.include_router(auth_router, prefix="/api")
app.include_router(interview_router, prefix="/api", dependencies=[Depends(require_access)])
app.include_router(resume_router, prefix="/api", dependencies=[Depends(require_access)])
app.include_router(result_router, prefix="/api", dependencies=[Depends(require_access)])
