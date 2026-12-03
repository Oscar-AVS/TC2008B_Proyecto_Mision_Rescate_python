# María Fernanda Padmé Lakshmi Martinez Jara - A01713328
# rescue.py define el modelo SpaceRescue y los agentes Astronaut con modos random e intelligent
# de la simulación Misión Rescate Planeta TC2008B de María Fernanda Padmé Lakshmi Martinez Jara y Oscar Alexander Vilchis Soto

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
        # sumamos puntos de acción del turno sin pasar del máximo acumulado
        self.action_points = min(
            rules.PA_MAX_ACUMULADOS, self.action_points + rules.PA_POR_TURNO
        )
        # el astronauta actúa mientras tenga puntos de acción y el juego siga activo
        while self.action_points and self.model.running:
            options = self.model.actions(self)
            if not options:
                break
            if self.model.mode == "intelligent":
                action = self.model.plan_action(self, options)
                if action is None:
                    break
            else:
                action = self.random.choice(options)
            self.model.apply_action(self, action)


class SpaceRescue(Model):
    def __init__(self, mode="intelligent", seed=None, map_path=DEFAULT_MAP, heuristic_weight=1):
        if mode not in ("random", "intelligent"):
            raise ValueError("mode debe ser random o intelligent")
        super().__init__(rng=seed)
        self.mode = mode
        self.heuristic_weight = heuristic_weight
        self.board = Tablero(map_path)
        # asociamos cada salida con el otro extremo de su compuerta
        self.exit_doors = {
            inside: outside
            for (inside, outside), state in self.board.bordes.bordes.items()
            if inside in self.board.salidas
            and not self.board.dentro_de_limites(*outside)
            and state in (rules.PUERTA_CERRADA, rules.PUERTA_ABIERTA)
        }
        self.turn = 0
        self.rescued = 0
        self.lost = 0
        self.spent_points = 0
        self.movements = 0
        self.result = "none"
        self.end_reason = None
        self.events = []
        # cargamos los puntos de interés iniciales desde el tablero
        self.hidden_points = {(row, col): kind for row, col, kind in self.board.pdis_iniciales}
        self.claims = {}
        self.cells = [(row, col) for row in range(self.board.rows) for col in range(self.board.cols)]

        # armamos la bolsa restante de PDI descontando los que ya vienen en el mapa
        initial_kinds = list(self.hidden_points.values())
        self.point_pool = (
            [rules.POI_EXTRATERRESTRE]
            * (rules.TOTAL_EXTRATERRESTRES - initial_kinds.count(rules.POI_EXTRATERRESTRE))
            + [rules.POI_FALSA_ALARMA]
            * (rules.TOTAL_FALSAS_ALARMAS - initial_kinds.count(rules.POI_FALSA_ALARMA))
        )
        self.random.shuffle(self.point_pool)
        self.threats = GestorAmenazas(self.board, Random(seed))

        # creamos los agentes astronauta en sus posiciones iniciales
        for index in range(rules.NUM_AGENTES):
            Astronaut(self, rules.POSICIONES_INICIALES[index])

        # registramos métricas del modelo y de cada agente en cada paso
        self.datacollector = DataCollector(
            model_reporters={
                "Turno": "turn", "Rescatados": "rescued", "Fallecidos": "lost",
                "Daño estructural": "structural_damage", "Resultado": "result",
                "PA consumidos": "spent_points", "Movimientos": "movements",
            },
            agent_reporters={
                "Posición": "position", "PA": "action_points", "Carga": "carrying_alien",
            },
        )
        self.datacollector.collect(self)

    @property
    def structural_damage(self):
        # el daño estructural total viene del gestor de bordes del tablero
        return self.board.bordes.dano_total

    def hazard_at(self, cell):
        # devuelve el peligro o estado de la casilla (vacía, meteorito o radiación)
        row, col = cell
        return self.board.celdas[row][col]

    def move_cost(self, astronaut, target):
        # calcula cuánto cuesta entrar a la casilla destino
        hazard = self.hazard_at(target)
        if astronaut.carrying_alien:
            if hazard == rules.RADIACION or target in self.hidden_points:
                return None
            return rules.COSTO_MOVER_CON_CARGA
        return {
            rules.VACIA: rules.COSTO_MOVER_VACIA,
            rules.METEORITO: rules.COSTO_MOVER_METEORITO,
            rules.RADIACION: rules.COSTO_MOVER_RADIACION,
        }[hazard]

    def actions(self, astronaut):
        # reúne todas las acciones válidas que el astronauta puede pagar con sus PA actuales
        position = astronaut.position
        exit_door = self.exit_doors.get(position)
        if astronaut.carrying_alien and exit_door is not None:
            # guardamos pa si todavía no alcanza para abrir la salida
            if self.board.bordes.obtener_estado(position, exit_door) == rules.PUERTA_CERRADA:
                if astronaut.action_points < rules.COSTO_PUERTA:
                    return []
                return [("open", exit_door, rules.COSTO_PUERTA)]
        options = []
        # si hay amenaza en la casilla actual, ofrece limpiarla
        if self.hazard_at(position) in CLEAR_COST:
            options.append(("clear", position, CLEAR_COST[self.hazard_at(position)]))

        # revisa bordes y casillas vecinas adyacentes
        for target in self.board.vecinos_adyacentes(*position):
            border = self.board.bordes.obtener_estado(position, target)
            if border in WALL_STATES:
                options.append(("hit", target, rules.COSTO_ROMPER_PARED))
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
        # descuenta PA, registra el evento y aplica el cambio en el estado del juego
        kind, target, cost = action
        astronaut.action_points -= cost
        self.spent_points += cost
        row, col = target
        event = {"tipo": kind, "id": astronaut.unique_id, "row": row, "col": col}
        self.events.append(event)

        if kind == "move":
            astronaut.position = target
            self.board.celdas[row][col] = rules.VACIA
            self.movements += 1
            self.resolve_arrival(astronaut)
        elif kind == "clear":
            self.board.celdas[row][col] = rules.VACIA
        elif kind in ("open", "close"):
            position = astronaut.position
            changed = self.board.bordes.alternar_puerta(position, target)
            if changed and self.exit_doors.get(position) == target:
                # unity recibe ambos extremos del borde exterior
                event.update({
                    "rowA": position[0], "columnA": position[1],
                    "rowB": row, "columnB": col,
                    "state": self.board.bordes.obtener_estado(position, target),
                })
                self.rescue_at_exit(astronaut)
        elif kind == "hit":
            self.board.bordes.romper_pared(astronaut.position, target)

    def resolve_arrival(self, astronaut):
        # revelamos la señal al entrar en la casilla
        cell = astronaut.position
        row, col = cell
        point = self.hidden_points.pop(cell, rules.POI_NINGUNO)
        if point != rules.POI_NINGUNO:
            astronaut.carrying_alien = point == rules.POI_EXTRATERRESTRE
            self.events.append({
                "tipo": "victim" if astronaut.carrying_alien else "falseAlarm",
                "id": astronaut.unique_id, "row": row, "col": col,
            })
        self.rescue_at_exit(astronaut)

    def rescue_at_exit(self, astronaut):
        # entregamos la carga solo si la compuerta ya permite el paso
        row, col = astronaut.position
        exit_door = self.exit_doors.get(astronaut.position)
        if (
            astronaut.carrying_alien
            and exit_door is not None
            and self.board.bordes.es_transitable(astronaut.position, exit_door)
        ):
            astronaut.carrying_alien = False
            self.rescued += 1
            self.events.append({"tipo": "rescue", "id": astronaut.unique_id, "row": row, "col": col})

    def crossing_cost(self, astronaut, cell, neighbor):
        # estima el costo y la acción necesaria para pasar de cell a neighbor
        border = self.board.bordes.obtener_estado(cell, neighbor)
        if self.exit_doors.get(cell) == neighbor:
            # llegar a la nave incluye el costo de abrir la compuerta
            if border == rules.PUERTA_CERRADA:
                return rules.COSTO_PUERTA, "open"
            if self.board.bordes.es_transitable(cell, neighbor):
                return 0, None
            return None, None
        cost = self.move_cost(astronaut, neighbor)
        action = "move"
        if cost is None:
            return None, None

        if border == rules.PUERTA_CERRADA:
            cost += rules.COSTO_PUERTA
            action = "open"
        elif border in WALL_STATES:
            cost += rules.COSTO_ROMPER_PARED
            action = "hit"
        return cost, action

    def dijkstra(self, astronaut, goals):
        return self.find_path(astronaut, goals, use_heuristic=False)

    def a_star(self, astronaut, goals):
        return self.find_path(astronaut, goals, use_heuristic=True)

    def find_path(self, astronaut, goals, use_heuristic):
        # intentamos primero una ruta que no rompa paredes
        path = self.search_path(astronaut, goals, use_heuristic, allow_walls=False)
        return path or self.search_path(astronaut, goals, use_heuristic, allow_walls=True)

    def search_path(self, astronaut, goals, use_heuristic, allow_walls, max_steps=None):
        if not goals:
            return []
        start = astronaut.position
        first = (start, 0)
        queue = [(0, 0, first)]
        distances = {first: 0}
        previous = {first: None}
        while queue:
            _, distance, current = heappop(queue)
            if distance != distances[current]:
                continue
            cell, steps = current
            if cell in goals:
                path = []
                while current is not None:
                    path.append(current[0])
                    current = previous[current]
                return path[::-1]
            if max_steps is not None and steps >= max_steps:
                continue

            neighbors = self.board.vecinos_adyacentes(*cell)
            exit_door = self.exit_doors.get(cell)
            if exit_door in goals:
                neighbors.append(exit_door)
            for neighbor in neighbors:
                cost, action = self.crossing_cost(astronaut, cell, neighbor)
                if cost is None or (action == "hit" and not allow_walls):
                    continue
                new_distance = distance + cost
                state = (neighbor, steps + 1 if max_steps is not None else 0)
                if new_distance < distances.get(state, float("inf")):
                    distances[state] = new_distance
                    previous[state] = current
                    priority = new_distance
                    if use_heuristic:
                        priority += self.heuristic_weight * min(
                            self.manhattan(neighbor, goal) for goal in goals
                        )
                    heappush(queue, (priority, new_distance, state))
        return []

    @staticmethod
    def manhattan(cell, goal):
        return abs(cell[0] - goal[0]) + abs(cell[1] - goal[1])

    def assign_targets(self):
        # cada señal se reserva por costo y cada agente toma una sola
        candidates = []
        for agent in self.agents:
            if agent.carrying_alien:
                continue
            for point in self.hidden_points:
                path = self.a_star(agent, [point])
                if path:
                    cost = sum(self.crossing_cost(agent, a, b)[0] for a, b in zip(path, path[1:]))
                    candidates.append((cost, agent.unique_id, point))

        self.claims.clear()
        assigned = set()
        for _, agent_id, point in sorted(candidates):
            if point not in self.claims and agent_id not in assigned:
                self.claims[point] = agent_id
                assigned.add(agent_id)

    def plan_action(self, astronaut, options):
        if astronaut.carrying_alien:
            path = self.dijkstra(astronaut, self.exit_doors.values())
        else:
            self.assign_targets()
            goals = [point for point, owner in self.claims.items() if owner == astronaut.unique_id]
            route = self.a_star(astronaut, goals)
            path = []
            if len(route) > 1:
                # usamos la ruta global para elegir una meta a cuatro pasos
                window = route[:5]
                may_break = any(
                    self.crossing_cost(astronaut, a, b)[1] == "hit"
                    for a, b in zip(window, window[1:])
                )
                path = self.search_path(
                    astronaut, [window[-1]], True, may_break, max_steps=4
                )

        # usamos una ventana de cuatro pasos y ejecutamos solo el primero
        if len(path) > 1:
            target = path[1]
            _, kind = self.crossing_cost(astronaut, astronaut.position, target)
            for option in options:
                if option[:2] == (kind, target):
                    return option
        return None

    def on_radiation(self, row, col, events):
        # retiramos las señales y evacuamos a los astronautas aturdidos
        cell = (row, col)
        hidden = self.hidden_points.pop(cell, rules.POI_NINGUNO)
        self.claims.pop(cell, None)
        lost = int(hidden == rules.POI_EXTRATERRESTRE)
        for astronaut in self.agents:
            if astronaut.position == cell:
                if astronaut.carrying_alien:
                    lost += 1
                astronaut.carrying_alien = False
                destination = min(self.board.salidas, key=lambda exit_cell: self.manhattan(cell, exit_cell))
                astronaut.position = destination
                events.append({
                    "tipo": "stunned", "id": astronaut.unique_id,
                    "row": destination[0], "col": destination[1],
                })
        self.lost += lost
        if lost:
            events.append({"tipo": "alien_lost", "row": row, "col": col, "count": lost})

    def replenish_points(self):
        # rellena PDI faltantes en casillas vacías y libres hasta alcanzar el cupo del tablero
        occupied = self.hidden_points.keys() | set(self.board.salidas)
        occupied.update(astronaut.position for astronaut in self.agents)
        free = [cell for cell in self.cells if cell not in occupied and self.hazard_at(cell) == rules.VACIA]
        missing = rules.PDIS_EN_TABLERO - len(self.hidden_points)
        for _ in range(min(missing, len(self.point_pool), len(free))):
            cell = self.random.choice(free)
            free.remove(cell)
            self.hidden_points[cell] = self.point_pool.pop()

    def check_result(self):
        # evalúa condiciones de derrota o victoria y actualiza si la simulación sigue corriendo
        if self.structural_damage >= rules.LIMITE_DANO_ESTRUCTURAL:
            self.result, self.end_reason = "lose", "structural_damage"
        elif self.lost >= rules.LIMITE_PERDIDOS:
            self.result, self.end_reason = "lose", "alien_losses"
        elif self.rescued >= rules.META_RESCATADOS:
            self.result, self.end_reason = "win", "rescued"
        self.running = self.result == "none"

    def step(self):
        if not self.running:
            return
        # activamos a un solo astronauta en orden de id
        astronauts = list(self.agents)
        astronaut = astronauts[self.turn % len(astronauts)]
        self.turn += 1
        self.events = []
        astronaut.step()
        self.events.extend(self.threats.ejecutar_tormenta(self.on_radiation))
        self.replenish_points()
        self.check_result()
        self.datacollector.collect(self)
