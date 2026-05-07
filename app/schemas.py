from pydantic import BaseModel, Field, ConfigDict
from typing import Optional

class TiendaInfo(BaseModel):
    """
    Modelo de datos para representar la información de una tienda asociada a la estación.
    """
    codigo: str
    nombre: str
    tipo: str

class StationData(BaseModel):
    """
    Modelo de datos que define la estructura de una estación en la respuesta de la API.
    Utiliza Pydantic para asegurar la integridad y tipo de los datos.
    """
    id: str
    compania: str
    direccion: str
    comuna: str
    region: str
    latitud: float
    longitud: float
    
    # Se utiliza 'alias' para cumplir con la respuesta JSON requerida,
    # manteniendo nombres de variables válidos en Python.
    distancia_lineal: float = Field(..., alias="distancia(lineal)") 
    
    tiene_tienda: bool
    tienda: Optional[TiendaInfo] = None

    # Permite poblar el modelo usando el alias ('distancia(lineal)') además del nombre Python.
    # 'extra=allow' admite campos dinámicos como precios93, preciosdiesel, etc.
    model_config = ConfigDict(populate_by_name=True, extra="allow")

class SearchResponse(BaseModel):
    """
    Wrapper estándar para las respuestas de la API, encapsulando los metadatos de éxito
    y los datos subyacentes solicitados.
    """
    success: bool
    data: Optional[StationData] = None
    error: Optional[str] = None
