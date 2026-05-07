# API de Búsqueda de Estaciones de Combustible

API REST desarrollada en **Python + FastAPI** que permite buscar la estación de combustible más óptima de Chile, integrando datos en tiempo real desde la [API de Bencina en Línea](https://bencinaenlinea.cl).

---

## Tabla de Contenidos

- [Requisitos](#requisitos)
- [Instalación](#instalación)
- [Ejecución](#ejecución)
- [Estructura del Proyecto](#estructura-del-proyecto)
- [Uso de la API](#uso-de-la-api)
- [Casos de Búsqueda](#casos-de-búsqueda)
- [Manejo de Errores](#manejo-de-errores)
- [Pruebas](#pruebas)

---

## Requisitos y Stack Tecnológico

- **Python 3.10+** (Testeado en 3.12)
- **FastAPI (`>=0.111.0`)**: Framework web principal, moderno y asíncrono.
- **Pydantic v2 (`>=2.7.1`)**: Para validación robusta de contratos de datos y configuraciones.
- **HTTPX (`>=0.27.0`)**: Cliente HTTP asíncrono de alto rendimiento para el consumo de la API externa.
- **Uvicorn (`>=0.30.1`)**: Servidor ASGI en producción.
- **Pytest (`>=8.0.0`)**: Para la suite de pruebas unitarias y de integración.

> Todas las dependencias están configuradas con rangos de versiones modernas y compatibles entre sí para garantizar estabilidad.

---

## Instalación

```bash
# 1. Clonar o descomprimir el proyecto
cd "Prueba Técnica API de Búsqueda de Estaciones de Combustible"

# 2. Crear entorno virtual
python -m venv venv

# 3. Activar el entorno virtual
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# 4. Instalar dependencias
pip install -r requirements.txt
```

---

## Ejecución

```bash
# Iniciar el servidor en modo desarrollo (con auto-recarga)
uvicorn app.main:app --reload

# El servidor estará disponible en:
# http://127.0.0.1:8000
```

Una vez iniciado, la documentación interactiva (Swagger UI) estará disponible en:
- **Swagger UI:** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc

---

## Estructura del Proyecto

```
proyecto/
├── .github/
│   └── workflows/
│       └── tests.yml   # Pipeline CI/CD para ejecutar tests en GitHub Actions
├── app/
│   ├── __init__.py     # Marca el directorio como paquete Python
│   ├── main.py         # Punto de entrada: define endpoints y manejo de errores
│   ├── config.py       # Configuración global (URLs, timeouts)
│   ├── schemas.py      # Modelos Pydantic para validación del contrato de respuesta
│   ├── services.py     # Lógica de negocio: algoritmo de búsqueda y llamadas HTTP
│   └── utils.py        # Fórmula de Haversine para cálculo de distancias
├── test/
│   └── test_api.py     # Suite de 24 pruebas unitarias e de integración
├── .gitignore          # Archivos excluidos de control de versiones
├── conftest.py         # Configuración de pytest para resolución de módulos
├── requirements.txt    # Dependencias del proyecto
└── README.md           # Este archivo
```

---

## Uso de la API

### Endpoint principal

```
GET /api/stations/search
```

### Parámetros

| Parámetro | Tipo    | Requerido | Descripción |
|-----------|---------|-----------|-------------|
| `lat`     | float   | ✅         | Latitud de origen (entre -90 y 90) |
| `lng`     | float   | ✅         | Longitud de origen (entre -180 y 180) |
| `product` | string  | ✅         | Combustible: `93`, `95`, `97`, `diesel`, `kerosene` |
| `nearest` | boolean | ❌         | `true` para priorizar cercanía |
| `store`   | boolean | ❌         | `true` para filtrar estaciones con tienda |
| `cheapest`| boolean | ❌         | `true` para priorizar menor precio |

### Formato de respuesta exitosa

```json
{
    "success": true,
    "data": {
        "id": "1685",
        "compania": "COPEC",
        "direccion": "Santa Rosa / San Martín 9468",
        "comuna": "La Granja",
        "region": "Metropolitana de Santiago",
        "latitud": -33.54754678247875,
        "longitud": -70.63307762145996,
        "distancia(lineal)": 0.12,
        "precios93": 1518,
        "tienda": {
            "codigo": "1685",
            "nombre": "Pronto Copec / Punto Copec La Granja",
            "tipo": "Pronto Copec / Punto Copec"
        },
        "tiene_tienda": true
    }
}
```

---

## Casos de Búsqueda

### Caso 1 — Estación más cercana

Retorna la estación más próxima a las coordenadas dadas que venda el producto solicitado.

```
GET /api/stations/search?lat=-33.5474&lng=-70.6331&product=93&nearest=true
```

**Resultado:** La estación a menor distancia lineal.

---

### Caso 2 — Estación con menor precio

Retorna la estación con el precio más bajo para el combustible solicitado. En caso de empate, prioriza la más cercana.

```
GET /api/stations/search?lat=-33.5474&lng=-70.6331&product=93&cheapest=true
```

**Resultado:** La estación con `precios93` más bajo en Chile.

---

### Caso 3 — Estación más cercana con tienda de conveniencia

Retorna la estación más próxima que tenga tienda de conveniencia asociada (verificado en tiempo real via API de detalle).

```
GET /api/stations/search?lat=-33.5474&lng=-70.6331&product=93&store=true
```

**Resultado:** La estación más cercana con `tiene_tienda: true`.

---

### Caso 4 — Estación más barata con tienda de conveniencia

Retorna la estación con menor precio que además tenga tienda de conveniencia.

```
GET /api/stations/search?lat=-33.5474&lng=-70.6331&product=93&store=true&cheapest=true
```

**Resultado:** Óptima en precio y con `tiene_tienda: true`.

---

## Manejo de Errores

Todos los errores siguen el mismo formato JSON:

```json
{
    "success": false,
    "error": "Descripción del error"
}
```

| Código HTTP | Causa |
|-------------|-------|
| `400` | Producto inválido (ej: `product=gasolina`) |
| `404` | No se encontraron estaciones con los criterios dados |
| `422` | Parámetros faltantes o fuera de rango (ej: `lat=999`) |
| `500` | Error interno del servidor |

---

## Pruebas

La suite cubre 24 casos de prueba (unitarios e de integración) sin depender de la API externa (uso de mocks).

```bash
# Ejecutar todas las pruebas
pytest test/ -v

# Resultado esperado:
# 24 passed in ~0.35s
```

### Cobertura de pruebas

| Clase | Tests | Qué verifica |
|-------|-------|-------------|
| `TestHaversine` | 4 | Corrección matemática de la fórmula de distancia |
| `TestExtractCleanPrice` | 5 | Limpieza de precios nulos, strings y múltiples entradas |
| `TestValidacionParametros` | 8 | Parámetros faltantes, tipos inválidos, rangos de coordenadas |
| `TestCasosBusqueda` | 7 | Los 4 casos de búsqueda, errores 404 y tipos de datos |

---

## Detalles Técnicos

### Algoritmo de búsqueda

1. **Obtención masiva:** Se descarga la lista completa de estaciones desde la API de Bencina en Línea.
2. **Filtrado por producto:** Se descartan estaciones que no vendan el combustible solicitado. La búsqueda usa `nombre_largo` (ej: `"Gasolina 93"`) en lugar de `nombre_corto` (que varía por estación: `"93"`, `"A93"`, etc.).
3. **Cálculo de distancias:** Se aplica la fórmula de **Haversine** para calcular la distancia geodésica en kilómetros.
4. **Ordenamiento:** Por distancia (`nearest`), precio (`cheapest`), o ambos.
5. **Verificación de tienda (Lazy Loading):** Solo para búsquedas con `store=true`, se consulta el endpoint de detalle de cada candidata hasta encontrar la primera con servicio ID 4 (Tienda de conveniencia). Esto minimiza las peticiones HTTP externas.

### API externa utilizada

- **Listado masivo:** `GET https://api.bencinaenlinea.cl/api/busqueda_estacion_filtro`
- **Detalle de estación:** `GET https://api.bencinaenlinea.cl/api/estacion_ciudadano/{id}`
- **Catálogo de marcas:** `GET https://api.bencinaenlinea.cl/api/marca_ciudadano`

---

## Posibles Mejoras Futuras (Escalabilidad)

Dado que este proyecto fue desarrollado como una prueba técnica de alcance acotado, se priorizó la correctitud del algoritmo, la arquitectura del código y el manejo de errores. En un escenario de paso a producción real, se implementarían las siguientes mejoras:

1. **Caché en Memoria (Ej: Redis o `asyncache`)**
   - **Por qué:** Actualmente, el endpoint masivo de estaciones se consulta en cada petición. Dado que los precios de los combustibles y las ubicaciones no cambian cada segundo, cachear la respuesta masiva (por ejemplo, con un TTL de 5 a 10 minutos) reduciría drásticamente la latencia de la API (de ~1s a milisegundos) y aliviaría la carga hacia el servidor de Bencina en Línea.
   - **Razón de exclusión actual:** Para evitar sobreingeniería y mantener el entorno de despliegue local simple, sin requerir servicios adicionales o manejo de estado complejo en memoria.

2. **Rate Limiting (Ej: `slowapi`)**
   - **Por qué:** Al actuar como un proxy de una API pública, es fundamental proteger tanto nuestro servidor como el servicio original contra abusos (DDoS o scraping masivo) limitando la cantidad de peticiones por IP/minuto.
   - **Razón de exclusión actual:** El foco de la evaluación recae sobre la lógica de filtrado y el diseño de la API REST. Un Rate Limit añadiría una capa de middleware innecesaria para el entorno de validación de la prueba.
