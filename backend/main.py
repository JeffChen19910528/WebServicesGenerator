from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

import config
from middleware import BodySizeLimitMiddleware, SecurityHeadersMiddleware
from routers import generate, database

app = FastAPI(title="Web Services Generator API", version="1.0.0")

# add_middleware 後加的在外層：SecurityHeaders → TrustedHost → CORS → BodySizeLimit
app.add_middleware(BodySizeLimitMiddleware, max_bytes=config.MAX_BODY_BYTES)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=config.ALLOWED_HOSTS)
app.add_middleware(SecurityHeadersMiddleware)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """回傳單一可讀字串，且不把使用者送來的原始內容原封不動回傳。"""
    errors = exc.errors()
    messages = [
        f"{'.'.join(str(p) for p in e['loc'] if p != 'body')}: {e['msg'].replace('Value error, ', '')}"
        for e in errors[:5]
    ]
    if len(errors) > 5:
        messages.append(f"...另有 {len(errors) - 5} 項錯誤")
    return JSONResponse({"detail": "；".join(messages)}, status_code=422)


app.include_router(generate.router)
app.include_router(database.router)
