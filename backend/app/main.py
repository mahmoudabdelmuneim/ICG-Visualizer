from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .routes import router


app = FastAPI(title="ICG Visualizer", description="An educational intermediate code generator for a scalar subset of C.")
app.include_router(router)

frontend = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if (frontend / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=frontend / "assets"), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    def workspace():
        return FileResponse(frontend / "index.html", headers={"Cache-Control": "no-cache"})
else:
    @app.get("/", include_in_schema=False)
    def backend_status():
        return {"message": "ICG Visualizer API is running. Start the Vite frontend or build frontend/dist.", "api_docs": "/docs"}
