"""Adaptive Landslide Intelligence & Early Response System — API entry point.

Start:  uvicorn app.main:app --reload
Docs:   http://127.0.0.1:8000/docs

PROTOTYPE. Sensor readings, deformation data, public warnings, SOS delivery,
emergency calls and messages are all SIMULATED. There is no government,
telecom or emergency-service integration.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .core.platform import platform
from .database.mongo import mongo
from .ml.predictor import predictor
from .ops.demo_director import director
from .routes import emergency, intelligence, labs, legacy, operations, zones

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-7s %(name)s: %(message)s")
log = logging.getLogger("alie")

TICK_SECONDS = 1.0


async def _ticker() -> None:
    """Drives simulated sensors, delivery receipts, call progress, response teams
    and demo auto-advance. A failed tick is logged and never stops the loop."""
    while True:
        try:
            await asyncio.sleep(TICK_SECONDS)
            platform.advance_timers()
            director.tick(platform)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("Background tick failed; continuing")


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("Starting Adaptive Landslide Intelligence & Early Response System (prototype)")
    mongo.connect()
    if not predictor.ready:
        log.warning("Trained model not loaded — run 'python -m app.ml.train_model'. Using fallback scoring.")
    platform.seed()
    log.info("Seeded %d simulated monitoring zones", len(platform.zones))
    task = asyncio.create_task(_ticker())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    mongo.close()


app = FastAPI(
    title="Adaptive Landslide Intelligence & Early Response System",
    version="2.0.0-prototype",
    lifespan=lifespan,
    description=("Prototype by Idea2Forge. Two-engine landslide risk assessment (susceptibility + trigger), "
                 "multi-signal confirmation, explainable warnings and a simulated two-way emergency response "
                 "workflow. All sensor data and all communication are SIMULATED. Not an official warning system."),
)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins or ["*"], allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])
for r in (zones.router, operations.router, emergency.router, labs.router, intelligence.router, legacy.router):
    app.include_router(r)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    problems = [f"{'.'.join(str(p) for p in e['loc'][1:]) or 'body'}: {e['msg']}" for e in exc.errors()]
    return JSONResponse(status_code=422, content={"error": "Some values were outside the accepted range.", "details": problems})


@app.exception_handler(Exception)
async def unhandled_handler(request: Request, exc: Exception):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"error": "The service could not complete that request.",
                                                  "hint": "Check the backend console for details, then retry."})


@app.get("/", include_in_schema=False)
def root():
    return {"service": "Adaptive Landslide Intelligence & Early Response System", "docs": "/docs",
            "disclaimer": "Prototype. All sensor data and communication are simulated."}
