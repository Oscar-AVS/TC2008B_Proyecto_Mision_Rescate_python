# María Fernanda Padmé Lakshmi Martinez Jara - A01713328
# api.py expone los endpoints Flask para controlar la partida y serializar el estado hacia Unity
# en la simulación Misión Rescate Planeta TC2008B de María Fernanda Padmé Lakshmi Martinez Jara y Oscar Alexander Vilchis Soto

from random import getrandbits
from threading import Lock

from flask import Flask, jsonify, request

from Models import config as rules
from Models.rescue import SpaceRescue


app = Flask(__name__)
# usamos un candado para que las peticiones no lean ni cambien la partida al mismo tiempo
game_lock = Lock()
# variables globales que guardan la partida activa y su semilla inicial
game = None
game_seed = None
# guarda el tipo base de cada borde para no perderlo si cambia su estado
edge_types = {}

EDGE_TYPES = {
    rules.BORDE_ABIERTO: "open",
    rules.PARED_INTACTA: "wall",
    rules.PARED_DANADA: "wall",
    rules.PUERTA_CERRADA: "door",
    rules.PUERTA_ABIERTA: "door",
}
HAZARD_TYPES = {rules.METEORITO: "meteorite", rules.RADIACION: "radiation"}


def new_game(mode, seed):
    # creamos el modelo y guardamos la semilla para poder repetir la partida
    global game, game_seed, edge_types
    game = SpaceRescue(mode=mode, seed=seed)
    game_seed = seed
    # conservamos el tipo original aunque se destruya una pared
    edge_types = {}
    for edge, state in game.board.bordes.bordes.items():
        # filtramos edge[0] < edge[1] para no duplicar aristas bidireccionales
        if edge[0] < edge[1]:
            edge_types[edge] = EDGE_TYPES[state]


def serialize_state(model):
    # armamos el json con los nombres que espera unity
    agents = []
    for agent in model.agents:
        row, column = agent.position
        agents.append({
            "id": agent.unique_id, "row": row, "column": column,
            "carryingAlien": agent.carrying_alien,
        })

    # enviamos cada borde una sola vez y con su estado actual
    edges = []
    for (cell_a, cell_b), edge_type in edge_types.items():
        row_a, column_a = cell_a
        row_b, column_b = cell_b
        edges.append({
            "rowA": row_a, "columnA": column_a,
            "rowB": row_b, "columnB": column_b,
            "type": edge_type, "state": model.board.bordes.obtener_estado(cell_a, cell_b),
        })

    # convertimos los pdi y las amenazas en listas para unity
    points = []
    hazards = []
    for row, column in model.cells:
        cell = (row, column)
        if cell in model.hidden_points:
            # el id identifica la casilla y se conserva al revelar el pdi
            points.append({
                "id": row * model.board.cols + column + 1, "row": row, "column": column,
                "state": "hidden",
            })
        # revisamos si hay meteorito o radiación en esta casilla
        hazard = model.hazard_at(cell)
        if hazard in HAZARD_TYPES:
            hazards.append({"row": row, "column": column, "type": HAZARD_TYPES[hazard]})

    # devolvemos todo el snapshot de la partida en formato json
    return {
        "status": "running" if model.running else "finished",
        "turn": model.turn,
        "agents": agents,
        "edges": edges,
        "pointsOfInterest": points,
        "hazards": hazards,
        "counters": {
            "rescued": model.rescued, "lost": model.lost,
            "structuralDamage": model.structural_damage,
        },
        "events": model.events,
        "result": model.result,
    }


@app.post("/start")
def start():
    # leemos la modalidad y la semilla para iniciar la partida
    data = request.get_json(silent=True)
    # validamos que el cuerpo sea un diccionario json
    if not isinstance(data, dict):
        return jsonify(error="envía un objeto JSON con mode"), 400
    mode = data.get("mode")
    # verificamos que el modo sea válido antes de crear el modelo
    if mode not in ("random", "intelligent"):
        return jsonify(error="mode debe ser random o intelligent"), 400
    seed = data.get("seed")
    # exigimos que la semilla sea un entero no negativo si se envía
    if seed is not None and (type(seed) is not int or seed < 0):
        return jsonify(error="seed debe ser un entero no negativo"), 400
    if seed is None:
        # elegimos una semilla si unity no envía una
        seed = getrandbits(32)

    # protegemos la creación del juego con el lock
    with game_lock:
        new_game(mode, seed)
        return jsonify(serialize_state(game))


@app.get("/estado")
def estado():
    # leemos el estado sin avanzar el turno
    with game_lock:
        # devolvemos 409 si aún no se ha iniciado ninguna partida
        if game is None:
            return jsonify(error="inicia una partida con POST /start"), 409
        return jsonify(serialize_state(game))


@app.post("/paso")
def paso():
    # avanzamos un turno si la partida sigue en curso
    with game_lock:
        if game is None:
            return jsonify(error="inicia una partida con POST /start"), 409
        if game.running:
            game.step()
        return jsonify(serialize_state(game))


@app.post("/reset")
def reset():
    # volvemos al turno cero con la misma modalidad y semilla
    with game_lock:
        if game is None:
            return jsonify(error="inicia una partida con POST /start"), 409
        new_game(game.mode, game_seed)
        return jsonify(serialize_state(game))


if __name__ == "__main__":
    # levantamos el servidor local en el puerto 5001
    app.run(port=5001)
