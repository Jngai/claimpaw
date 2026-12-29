import uvicorn

uvicorn.run("claimpaw.api.app:app", host="127.0.0.1", port=8001, reload=False)
