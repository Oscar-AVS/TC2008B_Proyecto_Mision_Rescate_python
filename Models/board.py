# Oscar Alexander Vilchis Soto -A01713207
# board.py es el archivo en donde se modela el tablero 6x8 y lectura del archivo de configuración inicial de
# la simulación  Misión  Rescate Planeta TC2008B de María Fernanda Padmé Lakshmi Martinez Jara y Oscar Alexander Vilchis Soto

from .config import (
    ROWS, 
    COLS, 
    VACIA, 
    RADIACION,
    BORDE_ABIERTO, 
    PARED_INTACTA, 
    PUERTA_CERRADA,
    POI_FALSA_ALARMA, 
    POI_EXTRATERRESTRE,
)
from .borders import GestorBordes


class Tablero:
    def __init__(self, ruta_mapa="final.txt"):
        self.rows = ROWS
        self.cols = COLS
        # Matriz 6x8 llena de ceros / casillas vacías
        self.celdas = [[VACIA] * self.cols for _ in range(self.rows)]
        self.bordes = GestorBordes(self.rows, self.cols)
        self.salidas = []
        self.pdis_iniciales = []
        self._leer_mapa(ruta_mapa)

    def _leer_mapa(self, ruta):
        with open(ruta, "r", encoding="utf-8") as f:
            lineas = [l.strip() for l in f if l.strip() and not l.startswith("(")]

        #  Paredes de cada celda (orden: arriba, izq, abajo, der)
        matriz_paredes = [fila.split() for fila in lineas[0:6]]

        # Los 3 PDI iniciales 
        for linea in lineas[6:9]:
            f_str, c_str, tipo_str = linea.split()
            tipo = POI_FALSA_ALARMA if tipo_str == "f" else POI_EXTRATERRESTRE
            self.pdis_iniciales.append((int(f_str) - 1, int(c_str) - 1, tipo))

        #  Las 10 casillas iniciales con radiación
        for linea in lineas[9:19]:
            f_str, c_str = linea.split()
            self.celdas[int(f_str) - 1][int(c_str) - 1] = RADIACION

        #  Las 8 puertas cerradas entre dos celdas vecinas
        puertas = set()
        for linea in lineas[19:27]:
            f1, c1, f2, c2 = [int(x) - 1 for x in linea.split()]
            puertas.add(((f1, c1), (f2, c2)))
            puertas.add(((f2, c2), (f1, c1)))

        # Conectamos los bordes entre celdas vecinas (solo derecha y abajo para no repetir)
        for r in range(self.rows):
            for c in range(self.cols):
                bits = matriz_paredes[r][c]  
                if c + 1 < self.cols:
                    self._configurar_borde((r, c), (r, c + 1), bits[3] == "1", puertas)

                if r + 1 < self.rows:
                    self._configurar_borde((r, c), (r + 1, c), bits[2] == "1", puertas)

        # Las 4 salidas 
        for linea in lineas[27:31]:
            f_str, c_str = linea.split()
            self.salidas.append((int(f_str) - 1, int(c_str) - 1))

        # registramos el perímetro sin agregar casillas transitables
        direcciones = [(-1, 0), (0, -1), (1, 0), (0, 1)]
        for r in range(self.rows):
            for c in range(self.cols):
                for bit, (dr, dc) in zip(matriz_paredes[r][c], direcciones):
                    vecino = (r + dr, c + dc)
                    if not self.dentro_de_limites(*vecino):
                        estado = PARED_INTACTA
                        if bit == "0":
                            estado = PUERTA_CERRADA if (r, c) in self.salidas else BORDE_ABIERTO
                        self.bordes.establecer_borde((r, c), vecino, estado)

    def _configurar_borde(self, celda_a, celda_b, tiene_pared, puertas):
        if (celda_a, celda_b) in puertas:
            estado = PUERTA_CERRADA
        elif tiene_pared:
            estado = PARED_INTACTA
        else:
            estado = BORDE_ABIERTO
        self.bordes.establecer_borde(celda_a, celda_b, estado)

    def dentro_de_limites(self, r, c):
        return 0 <= r < self.rows and 0 <= c < self.cols

    def vecinos_adyacentes(self, r, c):
        # Devuelve los vecinos adyacentes a los 4 puntos cardinales (arriba, abajo, izquierda y derecha) 
        movimientos = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        return [(r + dr, c + dc) for dr, dc in movimientos if self.dentro_de_limites(r + dr, c + dc)]
