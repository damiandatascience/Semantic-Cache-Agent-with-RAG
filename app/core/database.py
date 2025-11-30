import redis
from app.core.config import settings

redis_client = redis.Redis.from_url(
    settings.REDIS_URL,
    decode_responses=False
)

# hago el ping para estar seguro
redis_client.ping()

def get_redis_client():
    """
    Retorna la conexión singleton a Redis.
    
    Returns:
        redis.Redis: Conexión activa a Redis (singleton compartido)
    """
    return redis_client

"""
NOTA DE ARQUITECTURA:
1. - database.py: Maneja la CONEXIÓN real (sockets, red).
   - la variable debe estar afuera de la función para que no se cree 
   una nueva conexión cada vez que se llama a la función.
   - y para que se cumpla el patron singleton.

2. Patrón Singleton:
   - Al crear 'redis_client' como variable global en este módulo, Python asegura
   que solo exista UNA conexión en toda la app. Cuando otros archivos importen
   'redis_client', recibirán esta misma instancia ya conectada.
"""


