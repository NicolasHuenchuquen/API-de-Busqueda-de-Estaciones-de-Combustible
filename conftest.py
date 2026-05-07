import sys
import os

# Agrega la raíz del proyecto al path de Python para que pytest
# pueda resolver correctamente el paquete 'app' y sus módulos.
sys.path.insert(0, os.path.dirname(__file__))
