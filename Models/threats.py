# Oscar Alexander Vilchis Soto -A01713207
# threats.py es el archivo en donde se modelan y se describe el comportamiento de las
# amenazas en el tablero cómo Tormenta, meteoritos, radiación, explosiones y propagación en
# la simulación Misión Rescate Planeta TC2008B de María Fernanda Padmé Lakshmi Martinez Jara y Oscar Alexander Vilchis Soto

from models.config import (
    VACIA,
    METEORITO,
    RADIACION,
    PARED_INTACTA,
    PARED_DANADA,
    PUERTA_CERRADA,
)


# Controla la fase automática de tormenta, explosiones y propagación de radiación
class GestorAmenazas:

    def __init__(self, tablero, rng):
        self.tablero = tablero
        self.rng = rng

    # Tira dados y aplica el impacto (vacía -> meteorito -> radiación -> explosión) y propaga radiación
    def ejecutar_tormenta(self, al_convertir_a_radiacion):
        r = self.rng.randrange(self.tablero.rows)
        c = self.rng.randrange(self.tablero.cols)
        eventos = [{"tipo": "tirar_dados", "dado1": r + 1, "dado2": c + 1}]

        estado = self.tablero.celdas[r][c]
        if estado == VACIA:
            self.tablero.celdas[r][c] = METEORITO
            eventos.append({"tipo": "meteorito_cae", "row": r, "col": c})
        elif estado == METEORITO:
            self._activar_radiacion(r, c, al_convertir_a_radiacion, eventos)
        elif estado == RADIACION:
            self._explosion(r, c, al_convertir_a_radiacion, eventos)

        self._propagar_radiacion(al_convertir_a_radiacion, eventos)
        return eventos

    def _activar_radiacion(self, r, c, callback_radiacion, eventos):
        self.tablero.celdas[r][c] = RADIACION
        eventos.append({"tipo": "radiacion_aparece", "row": r, "col": c})
        callback_radiacion(r, c, eventos)

    def _explosion(self, r0, c0, callback_radiacion, eventos):
        pasos_explosion = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            r, c = r0, c0
            while True:
                nr, nc = r + dr, c + dc
                if not self.tablero.dentro_de_limites(nr, nc):
                    break

                borde = self.tablero.bordes.obtener_estado((r, c), (nr, nc))
                if borde in (PARED_INTACTA, PARED_DANADA, PUERTA_CERRADA):
                    if borde in (PARED_INTACTA, PARED_DANADA):
                        nuevo_borde = self.tablero.bordes.golpear_pared((r, c), (nr, nc))
                        pasos_explosion.append({
                            "esPared": True,
                            "c1": (r, c),
                            "c2": (nr, nc),
                            "estadoNuevo": nuevo_borde,
                        })
                    break  # La onda de choque se detiene contra pared o puerta cerrada

                celda_destino = self.tablero.celdas[nr][nc]
                if celda_destino in (VACIA, METEORITO):
                    self._activar_radiacion(nr, nc, callback_radiacion, eventos)
                    pasos_explosion.append({
                        "esPared": False,
                        "row": nr,
                        "col": nc,
                        "estadoNuevo": RADIACION,
                    })
                    break
                # Si ya había radiación la onda continúa viajando en línea recta
                r, c = nr, nc

        eventos.append({"tipo": "explosion", "row": r0, "col": c0, "pasos": pasos_explosion})

    def _propagar_radiacion(self, callback_radiacion, eventos):
        hubo_cambio = True
        while hubo_cambio:
            hubo_cambio = False
            por_convertir = []
            for r in range(self.tablero.rows):
                for c in range(self.tablero.cols):
                    if self.tablero.celdas[r][c] == METEORITO:
                        for nr, nc in self.tablero.vecinos_adyacentes(r, c):
                            if (
                                self.tablero.celdas[nr][nc] == RADIACION
                                and self.tablero.bordes.es_transitable((r, c), (nr, nc))
                            ):
                                por_convertir.append((r, c))
                                break
            for r, c in por_convertir:
                self._activar_radiacion(r, c, callback_radiacion, eventos)
                hubo_cambio = True
