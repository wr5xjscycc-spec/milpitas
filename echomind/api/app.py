from fastapi import FastAPI

app = FastAPI(title="EchoMind")


@app.get("/health")
def health():
    return {"status": "ok"}
