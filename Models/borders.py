# Oscar Alexander Vilchis Soto -A01713207
# borders.py es el archivo donde se describe el comportamiento de paredes, compuertas y daño estructural e la simulación  Misión  Rescate 
# Planeta TC2008B de María Fernanda Padmé Lakshmi Martinez Jara y Oscar Alexander Vilchis Soto

from .config import (
    BORDE_ABIERTO,
    PARED_INTACTA,
    PUERTA_CERRADA,
    PUERTA_ABIERTA,
    PARED_DANADA,
)

# Gestiona las paredes y compuertas entre celdas adyacentes del tablero
class GestorBordes:

    def __init__(self, rows, cols):
        self.rows = rows
        self.cols = cols
        self.bordes = {}
        self.dano_total = 0

    def establecer_borde(self, c1, c2, estado):
        self.bordes[(c1, c2)] = estado
        self.bordes[(c2, c1)] = estado

    def obtener_estado(self, c1, c2):
        return self.bordes.get((c1, c2), PARED_INTACTA)

    # Revisa si un agente o la radiación pueden pasar libremente
    def es_transitable(self, c1, c2):
        return self.obtener_estado(c1, c2) in (BORDE_ABIERTO, PUERTA_ABIERTA)

    # Abre una compuerta cerrada o cierra una abierta (devuelve True si cambia)
    def alternar_puerta(self, c1, c2):
        estado = self.obtener_estado(c1, c2)
        if estado == PUERTA_CERRADA:
            self.establecer_borde(c1, c2, PUERTA_ABIERTA)
            return True
        if estado == PUERTA_ABIERTA:
            self.establecer_borde(c1, c2, PUERTA_CERRADA)
            return True
        return False

    def romper_pared(self, c1, c2):
        # el astronauta abre la pared de un golpe y suma un daño
        if self.obtener_estado(c1, c2) in (PARED_INTACTA, PARED_DANADA):
            self.establecer_borde(c1, c2, BORDE_ABIERTO)
            self.dano_total += 1

    # Aplica 1 de daño a una pared para que pase de intacta a dañada a abierta (o None si no hay pared)
    def golpear_pared(self, c1, c2):
        estado = self.obtener_estado(c1, c2)
        if estado == PARED_INTACTA:
            self.establecer_borde(c1, c2, PARED_DANADA)
            self.dano_total += 1
            return PARED_DANADA
        if estado == PARED_DANADA:
            self.establecer_borde(c1, c2, BORDE_ABIERTO)
            self.dano_total += 1
            return BORDE_ABIERTO
        return None
