import httpx
from typing import List, Dict, Any, Optional

from app.config import settings
from app.utils import calculate_haversine_distance

# Mapeo del producto al valor de 'nombre_largo'
# usado por la API de Bencina en Línea. Se usa 'nombre_largo' porque es
# consistente entre estaciones, a diferencia de 'nombre_corto' que varía
# (ej: '93', 'A93'; '95', 'A95'; 'DI', 'ADI').
PRODUCT_MAP = {
    "93": "Gasolina 93",
    "95": "Gasolina 95",
    "97": "Gasolina 97",
    "diesel": "Petroleo Diesel",
    "kerosene": "Kerosene"
}

# ID del servicio "Tienda de conveniencia" en la API de Bencina en Línea
STORE_SERVICE_IDS = [4]

# Mapeo de marca_id a la marca comercial de su tienda de conveniencia
STORE_BRAND_MAP: Dict[int, str] = {
    5:  "Pronto Copec / Punto Copec",  # COPEC
    4:  "upa! / upita",                # SHELL
    3:  "Altoque",                     # TERPEL
}

class BencinaService:
    """
    Servicio encargado de la integración con la API de Bencina en Línea.
    Aplica el principio de Responsabilidad Única (SRP) encapsulando la lógica de 
    negocio y las comunicaciones HTTP.
    """
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
            'Accept': 'application/json'
        }
        
    def _extract_clean_price(self, station: Dict[str, Any], product_name: str) -> int:
        """
        Extrae y normaliza el precio del combustible desde la estructura de datos externa.
        Busca por 'nombre_largo' para garantizar compatibilidad con las variantes de
        'nombre_corto' que usa la API (ej: '93' y 'A93' mapean al mismo producto).
        Cuando existen múltiples entradas (ej: AutoServicio y Asistido), retorna el menor precio.
        Maneja casos de datos inconsistentes (nulls o strings mal formateados).
        """
        combustibles = station.get('combustibles', [])
        if not combustibles:
            return 0

        prices = []
        for c in combustibles:
            if c.get('nombre_largo') == product_name:
                precio_bruto = c.get('precio')
                if precio_bruto is None:
                    continue
                try:
                    prices.append(int(float(precio_bruto)))
                except ValueError:
                    continue

        return min(prices) if prices else 0

    async def get_all_stations(self) -> List[Dict[str, Any]]:
        """
        Consume el endpoint principal para obtener la lista masiva de estaciones.
        """
        headers = {**self.headers, 'Accept-Encoding': 'gzip'}
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    settings.API_BENCINA_FILTRO_URL, 
                    headers=headers, 
                    timeout=settings.HTTP_TIMEOUT_SECONDS
                )
                response.raise_for_status()
                data = response.json()
                return data.get('data', [])
            except Exception as e:
                print(f"Error HTTP al obtener estaciones generales: {e}")
                return []

    async def get_brands(self) -> Dict[int, str]:
        """
        Obtiene el catálogo de marcas desde la API externa y construye
        un diccionario de mapeo {id_marca: nombre_marca}.
        """
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(
                    settings.API_BENCINA_MARCAS_URL,
                    headers=self.headers,
                    timeout=settings.HTTP_TIMEOUT_SECONDS
                )
                response.raise_for_status()
                data = response.json()
                brands = data.get('data', [])
                # Construimos el diccionario {5: "COPEC", 23: "ABASTIBLE", ...}
                return {b['id']: b['nombre'] for b in brands if b.get('id') and b.get('nombre')}
            except Exception as e:
                print(f"Error HTTP al obtener marcas: {e}")
                return {}

    async def get_station_detail(self, station_id: int) -> Optional[Dict[str, Any]]:
        """
        Obtiene información detallada de una estación específica, requerida para
        verificar servicios específicos que no vienen en el payload masivo.
        """
        url = settings.API_BENCINA_CIUDADANO_URL.format(id=station_id)
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, headers=self.headers, timeout=settings.HTTP_TIMEOUT_SECONDS)
                response.raise_for_status()
                data = response.json()
                return data.get('data', None)
            except Exception as e:
                print(f"Error HTTP al obtener detalle de la estación {station_id}: {e}")
                return None

    async def find_optimal_station(
        self, lat: float, lng: float, product: str, 
        nearest: bool = False, store: bool = False, cheapest: bool = False
    ) -> Optional[Dict[str, Any]]:
        """
        Algoritmo central de filtrado y optimización.
        Evalúa las estaciones disponibles basándose en la distancia de Haversine y los
        parámetros de búsqueda proporcionados por el cliente.
        """
        product_code = PRODUCT_MAP.get(product.lower())
        if not product_code:
            raise ValueError(f"Producto inválido. Las opciones válidas son: {list(PRODUCT_MAP.keys())}")
            
        stations = await self.get_all_stations()
        brands = await self.get_brands()
        if not stations:
            return None

        candidates = []
        
        # Filtro inicial y cálculo de distancias
        for st in stations:
            price = self._extract_clean_price(st, product_code)
            
            if price <= 0:
                continue
                
            # Nota: No se aplica pre-filtro por servicios desde la API masiva.
            # La API de Bencina en Línea devuelve todos los IDs de servicios como null
            # en este endpoint. La verificación real se hace en el endpoint de detalle.
                
            try:
                st_lat = float(st.get('latitud', 0))
                st_lng = float(st.get('longitud', 0))
            except ValueError:
                continue
                
            dist = calculate_haversine_distance(lat, lng, st_lat, st_lng)
            
            candidates.append({
                'station': st,
                'distance': dist,
                'price': price
            })
            
        if not candidates:
            return None
            
        # Ordenamiento basado en criterios
        if cheapest and store:
            candidates.sort(key=lambda x: (x['price'], x['distance']))
        elif cheapest:
            candidates.sort(key=lambda x: (x['price'], x['distance']))
        else:
            candidates.sort(key=lambda x: x['distance'])
            
        # --- CASO SIN TIENDA: Retornar el primer candidato directamente ---
        # No se necesita llamar al detalle. El candidato [0] ya es el óptimo (más cercano o más barato).
        if not store:
            best = candidates[0]
            st = best['station']
            marca_id = st.get('marca')
            compania = brands.get(marca_id) or str(marca_id)
            return {
                "id": str(st.get('id')),
                "compania": compania,
                "direccion": st.get('direccion', ''),
                "comuna": st.get('comuna', ''),
                "region": st.get('region', '').upper(),
                "latitud": float(st.get('latitud', 0)),
                "longitud": float(st.get('longitud', 0)),
                "distancia(lineal)": best['distance'],
                f"precios{product}": best['price'],
                "tienda": None,
                "tiene_tienda": False
            }

        # --- CASO CON TIENDA: Verificación detallada mediante Lazy Loading ---
        # Se itera desde el mejor candidato hacia abajo llamando al endpoint de detalle
        # solo hasta encontrar el primero que confirme tener Tienda de Conveniencia (ID 4).
        for cand in candidates:
            st_id = cand['station'].get('id')
            
            detail = await self.get_station_detail(st_id)
            if not detail:
                continue
                
            tiene_tienda = False
            tienda_info = None
            
            marca_id = detail.get('marca')
            compania = brands.get(marca_id) or detail.get('razon_social', {}).get('razon_social', str(marca_id))

            for srv in detail.get('servicios', []):
                if srv.get('id') in STORE_SERVICE_IDS:
                    tiene_tienda = True
                    store_brand = STORE_BRAND_MAP.get(marca_id, "Tienda de conveniencia")
                    tienda_info = {
                        "codigo": str(st_id),
                        "nombre": f"{store_brand} {detail.get('comuna', '')}",
                        "tipo": store_brand
                    }
                    break

            if not tiene_tienda:
                continue

                
            return {
                "id": str(detail.get('id')),
                "compania": compania,
                "direccion": detail.get('direccion', ''),
                "comuna": detail.get('comuna', ''),
                "region": detail.get('region', '').upper(),
                "latitud": float(detail.get('latitud', 0)),
                "longitud": float(detail.get('longitud', 0)),
                "distancia(lineal)": cand['distance'],
                f"precios{product}": cand['price'],
                "tienda": tienda_info,
                "tiene_tienda": tiene_tienda
            }
            
        return None

bencina_service = BencinaService()
