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
y obtiene los datos de Mesa. Cada llamada a `step()` completa una ronda y
`events` conserva los eventos de la última ronda para una integración posterior.

## Reglas adoptadas

- Una ronda activa a cada astronauta una vez en orden aleatorio. Cada uno
  gana 4 PA y puede acumular hasta 8. Después hay una tormenta y se reponen PDI.
  Las tiradas de tormenta tienen un generador separado para que ambas estrategias
  reciban las mismas tiradas por ronda con la misma semilla.
- El mapa reproduce la distribución de `SampleScene.unity`. Los astronautas
  empiezan en las posiciones de la escena, guardadas en `Models/config.py` por
  orden de ID. Pueden compartir casilla y permanecen dentro del tablero.
  Las cuatro compuertas exteriores empiezan cerradas como en Unity. Un rescate
  se completa desde la casilla interior de salida, sin cruzar el perímetro.
  Las posiciones iniciales de los PDI y la radiación se conservan del reto.
- El movimiento usa los costos de configuración e incluye contener el peligro
  de destino. Con carga, entrar en meteorito cuesta 2 PA de movimiento más
  1 PA de contención y entrar a radiación está prohibido. También se puede
  despejar la casilla propia o una vecina a través de un borde transitable.
- Explorar, recoger a un extraterrestre revelado y completar su rescate cuestan
  1 PA cada uno. Una falsa alarma desaparece tras revelarse. Se repone hasta
  tres PDI en casillas libres con la bolsa restante, respetando los totales
  de 10 extraterrestres y 5 falsas alarmas.
- La radiación recién generada elimina a los extraterrestres del PDI afectado
  y a los que se estén transportando en esa casilla. Los astronautas permanecen
  activos. Los eventos conservan la revelación, incluso cuando el PDI se retira.
- En modo aleatorio, los astronautas priorizan explorar, recoger y rescatar
  cuando pueden hacerlo y sortean entre las demás acciones legales. En modo
  inteligente, comparten reservas de objetivos durante la ronda, usan Dijkstra
  para escoger un objetivo alcanzable y A* con distancia Manhattan para ir a
  una salida al transportar una víctima. Penalizan los golpes al planear rutas.
  El modo inteligente abre compuertas al planear un cruce y puede cerrarlas
  frente a radiación cuando otros astronautas ya atienden los objetivos.
  Ambos modos tienen las mismas acciones y costos disponibles.
- Se gana al rescatar a 7 extraterrestres. La partida termina en derrota al
  acumular 24 de daño, 4 pérdidas o completar 300 rondas sin ganar. En una
  comprobación simultánea, daño y pérdidas tienen prioridad sobre victoria,
  y una victoria en la última ronda tiene prioridad sobre el límite de tiempo.
