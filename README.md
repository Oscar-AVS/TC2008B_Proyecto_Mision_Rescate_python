# Misión Rescate

Simulación en Python y Mesa de seis astronautas que rescatan extraterrestres. Incluye una modalidad aleatoria, una inteligente y una API Flask para que Unity pueda leer el estado de la partida.

## Instalación

Usa Python 3.12 o posterior.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Cómo usarlo

Abre `SpaceRescue.ipynb` con el kernel de `.venv` y ejecuta todas las celdas para ver el tablero y comparar las dos modalidades.

Para usar la API, ejecuta `python app.py`. El servidor escucha en `http://127.0.0.1:5001`.

| Ruta | Acción |
| --- | --- |
| `POST /start` | Inicia con `{"mode":"random"}` o `{"mode":"intelligent"}`. Puedes agregar una `seed` para repetir la partida. |
| `GET /estado` | Devuelve el estado actual. |
| `POST /paso` | Avanza el turno de un astronauta. |
| `POST /reset` | Reinicia con la misma modalidad y semilla. |
