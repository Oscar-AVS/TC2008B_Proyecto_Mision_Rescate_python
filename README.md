# TC2008B_Proyecto_Mision_Rescate_python
Python repository for the development of the game using python &amp; mesa

## Ejecutar la simulación

Usa Python 3.12 o posterior con Mesa 3.5.0.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m jupyter nbconvert --to notebook --execute --inplace SpaceRescue.ipynb
```

El cuaderno también se puede abrir con el kernel de `.venv` y ejecutar con «Run All».
Para usar el modelo desde Python:

```python
from Models.rescue import SpaceRescue

model = SpaceRescue(mode="intelligent", seed=7)  # o mode="random"
while model.running:
    model.step()

print(model.result, model.end_reason)
print(model.datacollector.get_model_vars_dataframe().tail())
```

El modelo vive en `Models/rescue.py`. Reutiliza el tablero, los bordes, las
amenazas y las constantes del proyecto. El cuaderno importa el mismo modelo
y obtiene los datos de Mesa. Cada llamada a `step()` completa el turno de un astronauta y
`events` conserva los eventos de la último turno para una integración posterior.

## Reglas de la actividad

- Cada turno activa a un astronauta en orden rotativo por ID. Recibe 4 PA y puede
  acumular hasta 8. Después de las acciones se ejecutan la tormenta, la propagación,
  la reposición de PDI y el chequeo de fin, en ese orden.
- El mapa reproduce `SampleScene.unity`. Hay seis astronautas, cuatro salidas,
  tres PDI iniciales, diez casillas con radiación y cero meteoritos al inicio.
  Las posiciones iniciales de agentes se guardan en `Models/config.py`.
- Entrar sin carga a una casilla vacía, con meteorito o con radiación cuesta
  1, 2 o 3 PA respectivamente. Con carga el movimiento cuesta 2 PA. Se evita
  la radiación y se deja libre cualquier PDI oculto hasta que llegue un agente
  sin carga. Abrir o cerrar cuesta 1 PA. Romper una pared cuesta 4 PA y suma
  1 de daño. Las explosiones conservan el daño gradual de paredes.
- El PDI se revela al entrar. Una falsa alarma desaparece y una víctima se
  carga de inmediato. El rescate se completa desde la casilla de salida con la
  compuerta exterior abierta. Si está cerrada, abrirla cuesta 1 PA. Se reponen
  hasta tres señales ocultas mientras haya reserva y espacio.
- Una casilla que se vuelve radiactiva destruye su PDI y aturde a los
  astronautas presentes. Cada astronauta pierde la víctima que cargaba y
  vuelve a la nave más cercana por distancia Manhattan. En empate se usa
  el orden de salidas de `final.txt`. Los bordes cerrados bloquean la propagación.
- El modo aleatorio sortea entre todas las acciones legales que puede pagar.
  El inteligente reparte los PDI por costo estimado, usa A* con Manhattan para
  buscarlos y Dijkstra para volver con carga. Planea hasta cuatro pasos hacia
  el objetivo intermedio, ejecuta el primero y vuelve a evaluar. Guarda PA si
  la siguiente acción no es pagable. Rompe paredes si no hay otra ruta.
- Se gana con 7 rescatados y se pierde con 4 pérdidas o 24 puntos de daño.
  En un chequeo simultáneo, la derrota tiene prioridad.

## API local para Unity

Con el entorno virtual activado, ejecuta `python app.py` para iniciar Flask
en `http://127.0.0.1:5001`. El servidor mantiene una partida en memoria.

| Ruta | Acción |
| --- | --- |
| `POST /start` | Crea una partida con `{"mode":"random"}` o `{"mode":"intelligent","seed":7}`. La semilla es opcional. |
| `GET /estado` | Lee el estado actual. |
| `POST /paso` | Ejecuta el turno de un astronauta. Si la partida terminó, devuelve su estado final. |
| `POST /reset` | Vuelve al turno 0 con la misma modalidad y semilla. |

Las cuatro rutas devuelven el estado completo cuando tienen éxito. Un inicio
inválido devuelve HTTP 400. Consultar, avanzar o reiniciar sin partida devuelve
HTTP 409. Ambos errores devuelven un objeto con `error`.

Los campos existentes de `SimulationData.cs` conservan sus nombres. Las
coordenadas del estado usan base 0. `edges` incluye un registro por borde
físico con su tipo inicial (`wall`, `door` u `open`) y su estado actual.
Los ID de los PDI identifican casillas. Los PDI activos están ocultos. El evento `victim` registra la revelación y
`carryingAlien` indica quién transporta un extraterrestre.

`events` es un campo adicional con los eventos de la último turno. Conserva
el formato del modelo, incluidas las falsas alarmas. Las tiradas
`dado1` y `dado2` están en base 1. El DTO actual de Unity recoge el estado
y requiere un campo adicional para consumir los eventos.
