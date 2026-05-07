"""
test_api.py
Suite de pruebas unitarias e de integración para la API de Búsqueda de Estaciones.

Cubre:
- Fórmula de Haversine (utils.py)
- Extracción y limpieza de precios (_extract_clean_price)
- Validación de parámetros del endpoint HTTP
- Lógica de respuesta de los 4 casos de búsqueda (con mock de la API externa)
"""

from unittest.mock import AsyncMock, patch
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.utils import calculate_haversine_distance
from app.services import BencinaService

# Cliente HTTP de prueba (no levanta el servidor real, usa ASGI directamente)
client = TestClient(app)

# ─────────────────────────────────────────────────────────────────────────────
# Datos de prueba reutilizables
# ─────────────────────────────────────────────────────────────────────────────

MOCK_STATION_SIN_TIENDA = {
    "id": "1686",
    "compania": "ARAMCO",
    "direccion": "Santa Rosa 10302",
    "comuna": "La Granja",
    "region": "Metropolitana de Santiago",
    "latitud": -33.56,
    "longitud": -70.62,
    "distancia(lineal)": 0.75,
    "precios93": 1518,
    "tienda": None,
    "tiene_tienda": False,
}

MOCK_STATION_CON_TIENDA = {
    "id": "1685",
    "compania": "COPEC",
    "direccion": "Santa Rosa / San Martín 9468",
    "comuna": "La Granja",
    "region": "Metropolitana de Santiago",
    "latitud": -33.547,
    "longitud": -70.633,
    "distancia(lineal)": 1.39,
    "precios93": 1518,
    "tienda": {
        "codigo": "1685",
        "nombre": "Pronto Copec / Punto Copec La Granja",
        "tipo": "Pronto Copec / Punto Copec",
    },
    "tiene_tienda": True,
}

# ─────────────────────────────────────────────────────────────────────────────
# Tests unitarios: Haversine
# ─────────────────────────────────────────────────────────────────────────────

class TestHaversine:
    def test_misma_ubicacion_retorna_cero(self):
        """La distancia entre el mismo punto debe ser 0."""
        distancia = calculate_haversine_distance(-33.45, -70.65, -33.45, -70.65)
        assert distancia == 0.0

    def test_distancia_conocida_santiago_valparaiso(self):
        """La distancia lineal (Haversine) entre Santiago y Valparaíso es ~100km.
        No corresponde a la distancia por ruta (~120km), sino al arco de la esfera terrestre."""
        distancia = calculate_haversine_distance(-33.4569, -70.6483, -33.0472, -71.6127)
        assert 95 < distancia < 110

    def test_distancia_es_simetrica(self):
        """La distancia de A a B debe ser igual a la de B a A."""
        dist_ab = calculate_haversine_distance(-33.45, -70.65, -23.65, -70.40)
        dist_ba = calculate_haversine_distance(-23.65, -70.40, -33.45, -70.65)
        assert abs(dist_ab - dist_ba) < 0.001

    def test_distancia_es_positiva(self):
        """La distancia entre dos puntos distintos siempre debe ser positiva."""
        distancia = calculate_haversine_distance(-33.45, -70.65, -36.82, -73.05)
        assert distancia > 0

# ─────────────────────────────────────────────────────────────────────────────
# Tests unitarios: Limpieza de precios
# ─────────────────────────────────────────────────────────────────────────────

class TestExtractCleanPrice:
    def setup_method(self):
        self.service = BencinaService()

    def test_precio_como_string_con_decimales(self):
        """Debe convertir '1518.000' correctamente a entero 1518."""
        station = {"combustibles": [{"nombre_largo": "Gasolina 93", "precio": "1518.000"}]}
        assert self.service._extract_clean_price(station, "Gasolina 93") == 1518

    def test_precio_nulo_retorna_cero(self):
        """Si el precio es null, debe retornar 0 (indicador de producto no disponible)."""
        station = {"combustibles": [{"nombre_largo": "Gasolina 93", "precio": None}]}
        assert self.service._extract_clean_price(station, "Gasolina 93") == 0

    def test_combustible_ausente_retorna_cero(self):
        """Si el producto no existe en la estación, debe retornar 0."""
        station = {"combustibles": [{"nombre_largo": "Gasolina 95", "precio": "1578.000"}]}
        assert self.service._extract_clean_price(station, "Gasolina 93") == 0

    def test_lista_combustibles_vacia_retorna_cero(self):
        """Si la estación no tiene combustibles registrados, debe retornar 0."""
        station = {"combustibles": []}
        assert self.service._extract_clean_price(station, "Gasolina 93") == 0

    def test_multiples_precios_retorna_el_minimo(self):
        """Si hay varias entradas para el mismo producto (autoservicio/asistido), retorna el menor."""
        station = {
            "combustibles": [
                {"nombre_largo": "Gasolina 93", "precio": "1539.000"},
                {"nombre_largo": "Gasolina 93", "precio": "1518.000"},
            ]
        }
        assert self.service._extract_clean_price(station, "Gasolina 93") == 1518

# ─────────────────────────────────────────────────────────────────────────────
# Tests de integración: Validación de parámetros HTTP
# ─────────────────────────────────────────────────────────────────────────────

class TestValidacionParametros:
    def test_falta_lat_retorna_422(self):
        """Una petición sin 'lat' debe retornar 422 Unprocessable Entity."""
        response = client.get("/api/stations/search?lng=-70.65&product=93")
        assert response.status_code == 422

    def test_falta_lng_retorna_422(self):
        """Una petición sin 'lng' debe retornar 422 Unprocessable Entity."""
        response = client.get("/api/stations/search?lat=-33.45&product=93")
        assert response.status_code == 422

    def test_falta_product_retorna_422(self):
        """Una petición sin 'product' debe retornar 422 Unprocessable Entity."""
        response = client.get("/api/stations/search?lat=-33.45&lng=-70.65")
        assert response.status_code == 422

    def test_producto_invalido_retorna_400_con_formato_uniforme(self):
        """Un producto no reconocido debe retornar 400 con formato {success, error}."""
        with patch("app.main.bencina_service.find_optimal_station", new_callable=AsyncMock) as mock:
            mock.side_effect = ValueError("Producto inválido")
            response = client.get("/api/stations/search?lat=-33.45&lng=-70.65&product=gasolina")
        assert response.status_code == 400
        body = response.json()
        assert body["success"] is False
        assert "error" in body

    def test_lat_no_numerico_retorna_422(self):
        """Si 'lat' no es un número, FastAPI debe rechazarlo con 422."""
        response = client.get("/api/stations/search?lat=abc&lng=-70.65&product=93")
        assert response.status_code == 422

    def test_lat_fuera_de_rango_retorna_422(self):
        """Una latitud fuera del rango válido (-90 a 90) debe retornar 422."""
        response = client.get("/api/stations/search?lat=999&lng=-70.65&product=93")
        assert response.status_code == 422

    def test_lng_fuera_de_rango_retorna_422(self):
        """Una longitud fuera del rango válido (-180 a 180) debe retornar 422."""
        response = client.get("/api/stations/search?lat=-33.45&lng=999&product=93")
        assert response.status_code == 422

    def test_errores_usan_formato_uniforme(self):
        """Todos los errores deben retornar {success: false, error: '...'} consistente en español."""
        response = client.get("/api/stations/search?lat=999&lng=-70.65&product=93")
        body = response.json()
        assert "success" in body
        assert body["success"] is False
        assert "error" in body
        assert "lat" in body["error"]  # El mensaje debe mencionar el campo problemático

# ─────────────────────────────────────────────────────────────────────────────
# Tests de integración: Los 4 casos de búsqueda
# ─────────────────────────────────────────────────────────────────────────────

class TestCasosBusqueda:
    BASE_URL = "/api/stations/search?lat=-33.45&lng=-70.65&product=93"

    def test_caso1_mas_cercana_retorna_200_y_estructura(self):
        """Caso 1: Más cercana — debe retornar 200 con la estructura de respuesta correcta."""
        with patch("app.main.bencina_service.find_optimal_station", new_callable=AsyncMock) as mock:
            mock.return_value = MOCK_STATION_SIN_TIENDA
            response = client.get(f"{self.BASE_URL}&nearest=true")

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert "data" in body
        data = body["data"]
        # Verifica campos obligatorios del contrato de datos
        for campo in ["id", "compania", "direccion", "comuna", "region",
                       "latitud", "longitud", "distancia(lineal)", "tiene_tienda", "tienda"]:
            assert campo in data, f"Campo '{campo}' ausente en la respuesta"

    def test_caso2_mas_barata_sin_tienda(self):
        """Caso 2: Más barata — debe retornar success=true con tiene_tienda=false."""
        with patch("app.main.bencina_service.find_optimal_station", new_callable=AsyncMock) as mock:
            mock.return_value = MOCK_STATION_SIN_TIENDA
            response = client.get(f"{self.BASE_URL}&cheapest=true")

        assert response.status_code == 200
        assert response.json()["data"]["tiene_tienda"] is False

    def test_caso3_mas_cercana_con_tienda(self):
        """Caso 3: Más cercana con tienda — debe retornar tiene_tienda=true y objeto tienda completo."""
        with patch("app.main.bencina_service.find_optimal_station", new_callable=AsyncMock) as mock:
            mock.return_value = MOCK_STATION_CON_TIENDA
            response = client.get(f"{self.BASE_URL}&store=true")

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["tiene_tienda"] is True
        assert data["tienda"] is not None
        assert "codigo" in data["tienda"]
        assert "nombre" in data["tienda"]
        assert "tipo" in data["tienda"]

    def test_caso4_mas_barata_con_tienda(self):
        """Caso 4: Más barata con tienda — debe retornar tienda con los 3 campos y precio."""
        with patch("app.main.bencina_service.find_optimal_station", new_callable=AsyncMock) as mock:
            mock.return_value = MOCK_STATION_CON_TIENDA
            response = client.get(f"{self.BASE_URL}&store=true&cheapest=true")

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["tiene_tienda"] is True
        assert data["tienda"]["tipo"] is not None

    def test_sin_resultados_retorna_404(self):
        """Si no hay estaciones que cumplan los criterios, debe retornar 404."""
        with patch("app.main.bencina_service.find_optimal_station", new_callable=AsyncMock) as mock:
            mock.return_value = None
            response = client.get(f"{self.BASE_URL}&nearest=true")

        assert response.status_code == 404
        body = response.json()
        assert body["success"] is False
        assert "error" in body

    def test_precio_del_producto_aparece_en_respuesta(self):
        """El campo de precio dinámico (ej: 'precios93') debe estar presente en la respuesta."""
        with patch("app.main.bencina_service.find_optimal_station", new_callable=AsyncMock) as mock:
            mock.return_value = MOCK_STATION_SIN_TIENDA
            response = client.get(f"{self.BASE_URL}&nearest=true")

        data = response.json()["data"]
        assert "precios93" in data
        assert isinstance(data["precios93"], int)

    def test_latitud_y_longitud_son_float(self):
        """Los campos latitud y longitud deben ser números decimales, no strings."""
        with patch("app.main.bencina_service.find_optimal_station", new_callable=AsyncMock) as mock:
            mock.return_value = MOCK_STATION_SIN_TIENDA
            response = client.get(f"{self.BASE_URL}&nearest=true")

        data = response.json()["data"]
        assert isinstance(data["latitud"], float)
        assert isinstance(data["longitud"], float)
