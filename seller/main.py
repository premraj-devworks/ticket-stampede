from fastapi import FastAPI
from sqlalchemy import text

from seller.database import engine


app = FastAPI(title="Ticket Stampede Seller")


@app.get("/")
def root():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    return {"message": "Seller service is running"}