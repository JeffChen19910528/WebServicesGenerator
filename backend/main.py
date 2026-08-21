from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import generate, database

app = FastAPI(title="Web Services Generator API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(generate.router)
app.include_router(database.router)
