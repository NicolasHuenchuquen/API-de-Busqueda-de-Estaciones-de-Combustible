import logging
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from typing import Optional

from app.config import settings
from app.schemas import SearchResponse
from app.services import bencina_service

# Configuración de logging estándar para trazabilidad de errores
logging.basicConfig(level=logging.ERROR, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="API REST para buscar la estación de combustible más óptima en Chile.",
    version="1.0.0"
)

# Configuración de Middlewares (CORS) para permitir acceso desde clientes web
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────────────────────────────────────
# Manejadores globales de error: garantizan un formato de respuesta uniforme
# {"success": false, "error": "..."} para todos los tipos de fallo.
# ─────────────────────────────────────────────────────────────────────────────

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc):
    """
    Intercepta los errores de validación de FastAPI (422 Unprocessable Entity)
    y los convierte al formato estándar de la API con mensajes en español.
    """
    mensajes = []
    for error in exc.errors():
        campo = error["loc"][-1]
        tipo = error["type"]

        if tipo in ("float_parsing", "int_parsing", "decimal_parsing"):
            mensajes.append(f"El parámetro '{campo}' debe ser un número decimal válido.")
        elif tipo in ("greater_than_equal",):
            ctx = error.get("ctx", {})
            mensajes.append(f"El parámetro '{campo}' debe ser mayor o igual a {ctx.get('ge', '')}.")
        elif tipo in ("less_than_equal",):
            ctx = error.get("ctx", {})
            mensajes.append(f"El parámetro '{campo}' debe ser menor o igual a {ctx.get('le', '')}.")
        elif tipo == "missing":
            mensajes.append(f"El parámetro '{campo}' es requerido.")
        else:
            mensajes.append(f"El parámetro '{campo}' contiene un valor inválido.")

    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": " ".join(mensajes)
        }
    )

# ─────────────────────────────────────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.get(
    "/api/stations/search",
    response_model=SearchResponse,
    summary="Búsqueda de estación óptima",
    description="Busca y retorna la estación de servicio que mejor se ajusta a los criterios especificados."
)
async def search_stations(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Latitud de origen (entre -90 y 90)"),
    lng: float = Query(..., ge=-180.0, le=180.0, description="Longitud de origen (entre -180 y 180)"),
    product: str = Query(..., description="Tipo de combustible (93, 95, 97, diesel, kerosene)"),
    nearest: Optional[bool] = Query(False, description="Priorizar cercanía"),
    store: Optional[bool] = Query(False, description="Filtrar estaciones con tienda de conveniencia"),
    cheapest: Optional[bool] = Query(False, description="Priorizar el menor precio disponible")
):
    try:
        station_data = await bencina_service.find_optimal_station(
            lat=lat,
            lng=lng,
            product=product,
            nearest=nearest,
            store=store,
            cheapest=cheapest
        )

        if not station_data:
            return JSONResponse(
                status_code=404,
                content={
                    "success": False,
                    "error": "No se encontraron estaciones que coincidan con los criterios de búsqueda."
                }
            )

        # Se construye la respuesta.
        # Se usa JSONResponse directamente para evitar que Pydantic reordene.
        price_key = next((k for k in station_data if k.startswith("precios")), None)
        data_payload = {
            "id": station_data["id"],
            "compania": station_data["compania"],
            "direccion": station_data["direccion"],
            "comuna": station_data["comuna"],
            "region": station_data["region"],
            "latitud": station_data["latitud"],
            "longitud": station_data["longitud"],
            "distancia(lineal)": station_data["distancia(lineal)"],
        }
        if price_key:
            data_payload[price_key] = station_data[price_key]
        data_payload["tienda"] = station_data.get("tienda")
        data_payload["tiene_tienda"] = station_data.get("tiene_tienda", False)

        return JSONResponse(content={"success": True, "data": data_payload})

    except ValueError as e:
        # Error controlado (ej: producto inválido)
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": str(e)}
        )
    except Exception as e:
        # Error inesperado: se registra con logger para trazabilidad
        logger.error("Error crítico en search_stations: %s", e, exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Error interno del servidor. Por favor intente nuevamente."
            }
        )

@app.get("/", include_in_schema=False)
def root():
    """Endpoint de health-check básico."""
    return {
        "message": f"Bienvenido a {settings.PROJECT_NAME}",
        "docs_url": "/docs"
    }
