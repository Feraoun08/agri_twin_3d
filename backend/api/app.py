from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse

from backend.agritwin.application import (
    AgriTwinApplication,
    ApplicationError,
    CommandQueueFullError,
    ResourceNotFoundError,
    ServiceUnavailableError,
)
from backend.api.schemas import ActuatorCommandRequest, SpeedRequest

logger = logging.getLogger(__name__)


def create_app(
    application: AgriTwinApplication | None = None,
    *,
    config_dir: str | Path = "config",
    physics_config_path: str | Path | None = None,
    mqtt_config_path: str | Path | None = None,
) -> FastAPI:
    """Create the FastAPI application; composition occurs at lifespan startup."""

    @asynccontextmanager
    async def lifespan(api: FastAPI):
        service = application or AgriTwinApplication(
            config_dir=config_dir,
            physics_config_path=physics_config_path,
            mqtt_config_path=mqtt_config_path,
        )
        api.state.agritwin = service
        try:
            service.start()
            yield
        finally:
            service.shutdown()

    api = FastAPI(
        title="AgriTwin API",
        description="Operational API for the AgriTwin greenhouse digital twin.",
        version="1.0.0",
        lifespan=lifespan,
    )

    def get_service(request: Request) -> AgriTwinApplication:
        service = getattr(request.app.state, "agritwin", None)
        if service is None:
            raise HTTPException(status_code=503, detail="Application is not initialized.")
        return service

    @api.exception_handler(ResourceNotFoundError)
    async def not_found_handler(_: Request, exc: ResourceNotFoundError):
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": str(exc)})

    @api.exception_handler(CommandQueueFullError)
    async def queue_full_handler(_: Request, exc: CommandQueueFullError):
        return JSONResponse(status_code=503, content={"error": "command_queue_full", "detail": str(exc)})

    @api.exception_handler(ServiceUnavailableError)
    async def unavailable_handler(_: Request, exc: ServiceUnavailableError):
        return JSONResponse(status_code=503, content={"error": "service_unavailable", "detail": str(exc)})

    @api.exception_handler(ValueError)
    async def value_error_handler(_: Request, exc: ValueError):
        return JSONResponse(status_code=422, content={"error": "validation_error", "detail": str(exc)})

    @api.exception_handler(RuntimeError)
    async def runtime_error_handler(_: Request, exc: RuntimeError):
        return JSONResponse(status_code=409, content={"error": "invalid_state", "detail": str(exc)})

    # Request-based lookup avoids global application instances and makes
    # independent app instances straightforward to test.
    @api.get("/health", tags=["operations"])
    def health_route(request: Request):
        return get_service(request).health()

    @api.get("/api/simulation/status", tags=["simulation"])
    def simulation_status(request: Request):
        return get_service(request).runtime_status()

    @api.post("/api/simulation/start", tags=["simulation"])
    def simulation_start(request: Request):
        service = get_service(request)
        service.start_simulation()
        return service.runtime_status()

    @api.post("/api/simulation/pause", tags=["simulation"])
    def simulation_pause(request: Request):
        service = get_service(request)
        service.pause_simulation()
        return service.runtime_status()

    @api.post("/api/simulation/resume", tags=["simulation"])
    def simulation_resume(request: Request):
        service = get_service(request)
        service.resume_simulation()
        return service.runtime_status()

    @api.post("/api/simulation/stop", tags=["simulation"])
    def simulation_stop(request: Request):
        service = get_service(request)
        service.stop_simulation()
        return service.runtime_status()

    @api.post("/api/simulation/reset", tags=["simulation"])
    def simulation_reset(request: Request):
        service = get_service(request)
        service.reset_simulation()
        return service.runtime_status()

    @api.post("/api/simulation/speed", tags=["simulation"])
    def simulation_speed(payload: SpeedRequest, request: Request):
        service = get_service(request)
        return {"speed_multiplier": service.set_speed(payload.speed_multiplier)}

    @api.post("/api/simulation/step", tags=["simulation"])
    def simulation_step(request: Request):
        return get_service(request).advance_one_step()

    @api.get("/api/farms", tags=["topology"])
    def farms(request: Request):
        return {"items": get_service(request).list_farms()}

    @api.get("/api/farms/{farm_id}", tags=["topology"])
    def farm(farm_id: str, request: Request):
        return get_service(request).get_farm(farm_id)

    @api.get("/api/farms/{farm_id}/greenhouses", tags=["topology"])
    def farm_greenhouses(farm_id: str, request: Request):
        return {"items": get_service(request).list_greenhouses(farm_id)}

    @api.get("/api/greenhouses", tags=["topology"])
    def greenhouses(request: Request):
        return {"items": get_service(request).list_greenhouses_all()}

    @api.get("/api/greenhouses/{greenhouse_id}/zones", tags=["topology"])
    def greenhouse_zones(greenhouse_id: str, request: Request):
        return {"items": get_service(request).list_zones(greenhouse_id)}

    @api.get("/api/zones", tags=["topology"])
    def zones(request: Request):
        return {"items": get_service(request).list_zones_all()}

    @api.get("/api/zones/{zone_id}/devices", tags=["topology"])
    def zone_devices(zone_id: str, request: Request):
        return get_service(request).list_zone_devices(zone_id)

    @api.post("/api/actuators/{actuator_id}/commands", status_code=status.HTTP_202_ACCEPTED, tags=["devices"])
    def actuator_command(actuator_id: str, payload: ActuatorCommandRequest, request: Request):
        return get_service(request).submit_actuator_command(actuator_id, payload.target_value)

    @api.get("/api/commands/status", tags=["operations"])
    def command_queue_status(request: Request):
        return get_service(request).command_queue_status()

    @api.get("/api/commands/{command_id}", tags=["devices"])
    def command_status(command_id: str, request: Request):
        return get_service(request).get_command(command_id)

    @api.get("/api/mqtt/status", tags=["operations"])
    def mqtt_status(request: Request):
        return get_service(request).mqtt_status()

    return api


app = create_app()
