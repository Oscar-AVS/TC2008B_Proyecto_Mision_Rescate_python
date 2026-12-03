# Oscar Alexander Vilchis Soto -A01713207
# config.py  es el archivo donde se declaran constantes y reglas de la simulación  Misión  Rescate 
# Planeta TC2008B de María Fernanda Padmé Lakshmi Martinez Jara y Oscar Alexander Vilchis Soto

ROWS = 6
COLS = 8
NUM_AGENTES = 6

# posiciones iniciales de unity en orden de id
POSICIONES_INICIALES = [(1, 1), (2, 3), (1, 6), (3, 1), (4, 6), (4, 3)]

# Estados de casilla
VACIA = 0
METEORITO = 1
RADIACION = 2

# Tipos de POI (Punto de Interés)
POI_NINGUNO = 0
POI_FALSA_ALARMA = 1
POI_EXTRATERRESTRE = 2

# Estados de borde (paredes y compuertas)
BORDE_ABIERTO = 0
PARED_INTACTA = 1
PUERTA_CERRADA = 2
PUERTA_ABIERTA = 3
PARED_DANADA = 4

# Costos en Puntos de Acción (PA)
PA_POR_TURNO = 4
PA_MAX_ACUMULADOS = 8

COSTO_MOVER_VACIA = 1
COSTO_MOVER_METEORITO = 2      # 1 mover + 1 contener
COSTO_MOVER_RADIACION = 3      # 1 mover + 2 contener (solo sin carga)
COSTO_MOVER_CON_CARGA = 2      # Nunca entra a radiación

COSTO_PUERTA = 1               # Abrir o cerrar compuerta
COSTO_QUITAR_METEORITO = 1
COSTO_NEUTRALIZAR_RADIACION = 2
COSTO_GOLPE_PARED = 2          # 2 golpes (4 PA total) destruyen una pared intacta

# Bolsa de POIs y condiciones de victoria/derrota
TOTAL_EXTRATERRESTRES = 10
TOTAL_FALSAS_ALARMAS = 5
PDIS_EN_TABLERO = 3

META_RESCATADOS = 7
LIMITE_PERDIDOS = 4
LIMITE_DANO_ESTRUCTURAL = 24
MAX_TURNOS = 300
