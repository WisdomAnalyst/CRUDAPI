import logging
from dotenv import load_dotenv
load_dotenv() 

from fastapi import FastAPI
from app.routes.triage import router as triage_router

logging.basicConfig(level=logging.INFO, format="%(message)s")  

app = FastAPI()
app.include_router(triage_router)