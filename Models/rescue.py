"""modelo de mesa para misión rescate."""

from heapq import heappop, heappush
from pathlib import Path
from random import Random

from mesa import Agent, Model
from mesa.datacollection import DataCollector

from . import config as rules
from .board import Tablero
from .threats import GestorAmenazas


DEFAULT_MAP = Path(__file__).resolve().parents[1] / "final.txt"
WALL_STATES = (rules.PARED_INTACTA, rules.PARED_DANADA)
CLEAR_COST = {
    rules.METEORITO: rules.COSTO_QUITAR_METEORITO,
    rules.RADIACION: rules.COSTO_NEUTRALIZAR_RADIACION,
}


class Astronaut(Agent):
    def __init__(self, model, position):
        super().__init__(model)
        self.position = position
        self.action_points = 0
        self.carrying_alien = False

    def step(self):
        if not self.model.running:
            return
        # actualizamos los puntos de acción
        self.action_points = min(
            rules.PA_MAX_ACUMULADOS, self.action_points + rules.PA_POR_TURNO
        )
        while self.action_points and self.model.running:
            options = self.model.actions(self)
            if not options:
                break
            if self.model.mode == "intelligent":
                action = self.model.plan_action(self, options)
                if action is None:
                    break
            else:
                # atiende primero el objetivo que ya tiene a su alcance
                mission = [option for option in options if option[0] in ("explore", "rescue")]
                action = self.random.choice(mission or options)
            self.model.apply_action(self, action)
            self.model.check_result()


class SpaceRescue(Model):
    def __init__(self, mode="intelligent", seed=None, map_path=DEFAULT_MAP):
        if mode not in ("random", "intelligent"):
            raise ValueError("mode debe ser random o intelligent")
        super().__init__(rng=seed)
        self.mode = mode
        self.board = Tablero(map_path)
        self.turn = 0
        self.rescued = 0
        self.lost = 0
        self.result = "none"
        self.end_reason = None
        self.events = []
        self.hidden_points = {(row, col): kind for row, col, kind in self.board.pdis_iniciales}
        self.revealed_aliens = set()
        self.claims = {}
        self.cells = [(row, col) for row in range(self.board.rows) for col in range(self.board.cols)]

        initial_kinds = list(self.hidden_points.values())
        self.point_pool = (
            [rules.POI_EXTRATERRESTRE]
            * (rules.TOTAL_EXTRATERRESTRES - initial_kinds.count(rules.POI_EXTRATERRESTRE))
            + [rules.POI_FALSA_ALARMA]
            * (rules.TOTAL_FALSAS_ALARMAS - initial_kinds.count(rules.POI_FALSA_ALARMA))
        )
        self.random.shuffle(self.point_pool)
        self.threats = GestorAmenazas(self.board, Random(seed))

        # se inicializan los agentes en las casillas de unity
        for index in range(rules.NUM_AGENTES):
            Astronaut(self, rules.POSICIONES_INICIALES[index])

        # guardamos el estado inicial y los resultados de cada ronda
        self.datacollector = DataCollector(
            model_reporters={
                "Turno": "turn", "Rescatados": "rescued", "Fallecidos": "lost",
                "Daño estructural": "structural_damage", "Resultado": "result",
            },
            agent_reporters={
                "Posición": "position", "PA": "action_points", "Carga": "carrying_alien",
            },
        )
        self.datacollector.collect(self)

    @property
    def structural_damage(self):
        return self.board.bordes.dano_total

    def hazard_at(self, cell):
        row, col = cell
        return self.board.celdas[row][col]

    def move_cost(self, astronaut, target):
        hazard = self.hazard_at(target)
        if astronaut.carrying_alien:
            if hazard == rules.RADIACION:
                return None
            return rules.COSTO_MOVER_CON_CARGA + CLEAR_COST.get(hazard, 0)
        return {
            rules.VACIA: rules.COSTO_MOVER_VACIA,
            rules.METEORITO: rules.COSTO_MOVER_METEORITO,
            rules.RADIACION: rules.COSTO_MOVER_RADIACION,
        }[hazard]

    def actions(self, astronaut):
        position = astronaut.position
        options = []
        if astronaut.carrying_alien and position in self.board.salidas:
            options.append(("rescue", position, 1))
        if not astronaut.carrying_alien and (
            position in self.hidden_points or position in self.revealed_aliens
        ):
            options.append(("explore", position, 1))

        if self.hazard_at(position) in CLEAR_COST:
            options.append(("clear", position, CLEAR_COST[self.hazard_at(position)]))
        # revisamos las acciones posibles en las casillas vecinas
        for target in self.board.vecinos_adyacentes(*position):
            border = self.board.bordes.obtener_estado(position, target)
            if border in WALL_STATES:
                options.append(("hit", target, rules.COSTO_GOLPE_PARED))
            elif border == rules.PUERTA_CERRADA:
                options.append(("open", target, rules.COSTO_PUERTA))
            else:
                if border == rules.PUERTA_ABIERTA:
                    options.append(("close", target, rules.COSTO_PUERTA))
                hazard = self.hazard_at(target)
                if hazard in CLEAR_COST:
                    options.append(("clear", target, CLEAR_COST[hazard]))
                cost = self.move_cost(astronaut, target)
                if cost is not None:
                    options.append(("move", target, cost))
        return [option for option in options if option[2] <= astronaut.action_points]

    def apply_action(self, astronaut, action):
        kind, target, cost = action
        astronaut.action_points -= cost
        row, col = target
        self.events.append({"tipo": kind, "id": astronaut.unique_id, "row": row, "col": col})
        if kind == "move":
            astronaut.position = target
            self.board.celdas[row][col] = rules.VACIA
        elif kind == "clear":
            self.board.celdas[row][col] = rules.VACIA
        elif kind in ("open", "close"):
            self.board.bordes.alternar_puerta(astronaut.position, target)
        elif kind == "hit":
            self.board.bordes.golpear_pared(astronaut.position, target)
        elif kind == "rescue":
            astronaut.carrying_alien = False
            self.rescued += 1
        elif target in self.revealed_aliens:
            self.revealed_aliens.remove(target)
            self.claims.pop(target, None)
            astronaut.carrying_alien = True
        else:
            point = self.hidden_points.pop(target)
            self.claims.pop(target, None)
            if point == rules.POI_EXTRATERRESTRE:
                self.revealed_aliens.add(target)
            self.events.append({
                "tipo": "victim" if point == rules.POI_EXTRATERRESTRE else "falseAlarm",
                "row": row, "col": col,
            })

    def crossing_cost(self, astronaut, cell, neighbor):
        # calculamos qué hay que hacer antes de cruzar el borde
        border = self.board.bordes.obtener_estado(cell, neighbor)
        cost = self.move_cost(astronaut, neighbor)
        action = "move"
        if cost is None:
            cost = rules.COSTO_NEUTRALIZAR_RADIACION + rules.COSTO_MOVER_CON_CARGA
            action = "clear"

        if border == rules.PUERTA_CERRADA:
            cost += rules.COSTO_PUERTA
            action = "open"
        elif border in WALL_STATES:
            hits = 2 if border == rules.PARED_INTACTA else 1
            # sumamos una penalización al plan para evitar daño innecesario
            cost += hits * (rules.COSTO_GOLPE_PARED + 4)
            action = "hit"
        return cost, action

    def dijkstra(self, astronaut, goals):
        return self.find_path(astronaut, goals, use_heuristic=False)

    def a_star(self, astronaut, goals):
        return self.find_path(astronaut, goals, use_heuristic=True)

    def find_path(self, astronaut, goals, use_heuristic):
        # guardamos distancias y predecesores como en path planning
        start = astronaut.position
        queue = [(0, 0, start)]
        distances = {start: 0}
        previous = {start: None}
        while queue:
            _, distance, cell = heappop(queue)
            if distance != distances[cell]:
                continue
            if cell in goals:
                path = []
                while cell is not None:
                    path.append(cell)
                    cell = previous[cell]
                path.reverse()
                return path

            for neighbor in self.board.vecinos_adyacentes(*cell):
                cost, _ = self.crossing_cost(astronaut, cell, neighbor)
                new_distance = distance + cost
                if new_distance < distances.get(neighbor, float("inf")):
                    distances[neighbor] = new_distance
                    previous[neighbor] = cell
                    priority = new_distance
                    if use_heuristic:
                        row, col = neighbor
                        priority += min(abs(row - r) + abs(col - c) for r, c in goals)
                    heappush(queue, (priority, new_distance, neighbor))

        return []

    def available_targets(self, astronaut):
        # usamos las reservas del equipo para repartir los objetivos
        available = []
        for cell in self.hidden_points.keys() | self.revealed_aliens:
            owner = self.claims.get(cell)
            if owner is None or owner == astronaut.unique_id:
                available.append(cell)
        return available

    def reserve_target(self, astronaut, target):
        for cell, owner in list(self.claims.items()):
            if owner == astronaut.unique_id:
                del self.claims[cell]
        self.claims[target] = astronaut.unique_id

    def plan_action(self, astronaut, options):
        for option in options:
            if option[0] in ("explore", "rescue"):
                return option

        if astronaut.carrying_alien:
            path = self.a_star(astronaut, self.board.salidas)
        else:
            goals = self.available_targets(astronaut)
            if not goals:
                # despejamos amenazas mientras el equipo atiende los pdi
                for option in options:
                    kind, target, _ = option
                    if kind == "clear" or (
                        kind == "close" and self.hazard_at(target) == rules.RADIACION
                    ):
                        return option
                return None
            path = self.dijkstra(astronaut, goals)
            if path:
                self.reserve_target(astronaut, path[-1])

        # ejecutamos solo la primera acción y volvemos a revisar el tablero
        if len(path) > 1:
            target = path[1]
            _, kind = self.crossing_cost(astronaut, astronaut.position, target)
            for option in options:
                if option[:2] == (kind, target):
                    return option
        return None

    def on_radiation(self, row, col, events):
        cell = (row, col)
        hidden = self.hidden_points.pop(cell, rules.POI_NINGUNO)
        self.claims.pop(cell, None)
        lost = int(hidden == rules.POI_EXTRATERRESTRE)
        if cell in self.revealed_aliens:
            self.revealed_aliens.remove(cell)
            lost += 1
        for astronaut in self.agents:
            if astronaut.position == cell and astronaut.carrying_alien:
                astronaut.carrying_alien = False
                lost += 1
        self.lost += lost
        if lost:
            events.append({"tipo": "alien_lost", "row": row, "col": col, "count": lost})

    def replenish_points(self):
        occupied = self.hidden_points.keys() | self.revealed_aliens | set(self.board.salidas)
        occupied.update(astronaut.position for astronaut in self.agents)
        free = [cell for cell in self.cells if cell not in occupied and self.hazard_at(cell) == rules.VACIA]
        missing = rules.PDIS_EN_TABLERO - len(self.hidden_points) - len(self.revealed_aliens)
        for _ in range(min(missing, len(self.point_pool), len(free))):
            cell = self.random.choice(free)
            free.remove(cell)
            self.hidden_points[cell] = self.point_pool.pop()

    def check_result(self, check_timeout=False):
        if self.structural_damage >= rules.LIMITE_DANO_ESTRUCTURAL:
            self.result, self.end_reason = "lose", "structural_damage"
        elif self.lost >= rules.LIMITE_PERDIDOS:
            self.result, self.end_reason = "lose", "alien_losses"
        elif self.rescued >= rules.META_RESCATADOS:
            self.result, self.end_reason = "win", "rescued"
        elif check_timeout and self.turn >= rules.MAX_TURNOS:
            self.result, self.end_reason = "lose", "turn_limit"
        self.running = self.result == "none"

    def step(self):
        if not self.running:
            return
        self.turn += 1
        self.events = []
        self.claims.clear()
        # primero actúan los astronautas y después llega la tormenta
        self.agents.shuffle_do("step")
        if self.running:
            self.events.extend(self.threats.ejecutar_tormenta(self.on_radiation))
            self.check_result(check_timeout=True)
            if self.running:
                self.replenish_points()
        self.datacollector.collect(self)
