"""The app and what it is made of."""

from fastapi import FastAPI

from app.routes import orders

app = FastAPI()
app.include_router(orders.router, prefix="/api")


@app.get("/health")
async def health():
    return {"ok": True}
