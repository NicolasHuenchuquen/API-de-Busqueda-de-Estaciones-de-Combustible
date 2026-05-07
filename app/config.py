from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """
    Configuración global de la aplicación.
    Heredar de BaseSettings permite que FastAPI lea automáticamente 
    variables de entorno si existen.
    """
    PROJECT_NAME: str = "API Búsqueda de Estaciones de Combustible"
    
    # URLs de la API externa. 
    # Al ser endpoints públicos (sin token ni autenticación) proporcionados 
    # por un portal de acceso libre (bencinaenlinea.cl), se exponen aquí
    # como valores por defecto.
    API_BENCINA_FILTRO_URL: str = "https://api.bencinaenlinea.cl/api/busqueda_estacion_filtro"
    API_BENCINA_CIUDADANO_URL: str = "https://api.bencinaenlinea.cl/api/estacion_ciudadano/{id}"
    API_BENCINA_MARCAS_URL: str = "https://api.bencinaenlinea.cl/api/marca_ciudadano"
    
    # Tiempo máximo de espera para peticiones externas (en segundos)
    HTTP_TIMEOUT_SECONDS: float = 15.0

    # Lee las variables de entorno desde un archivo .env (en caso de existir)
    model_config = SettingsConfigDict(env_file=".env")

# Instanciamos la clase una sola vez. 
# Luego importaremos 'settings' en otros archivos.
settings = Settings()
