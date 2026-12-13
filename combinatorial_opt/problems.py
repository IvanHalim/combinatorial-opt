"""Problem contracts: validate feasibility before measuring quality."""
from collections import Counter
from dataclasses import dataclass, field
import math
import random


def integer(value, name, low=0, high=1_000_000):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer in [{low}, {high}]")
    return value


def permutation(order, n):
    if len(order) != n or any(type(x) is not int for x in order) or set(order) != set(range(n)):
        raise ValueError("solution must be a permutation of all indices")


@dataclass(frozen=True)
class TSP:
    points: tuple
    name: str = "Euclidean route"
    metric: str = "euclidean"
    distances: tuple = field(init=False, repr=False)
    kind: str = field(default="tsp", init=False)
    sense: str = field(default="min", init=False)

    def __post_init__(self):
        integer(len(self.points), "city count", 2, 200)
        if self.metric not in ("euclidean", "EUC_2D"):
            raise ValueError("metric must be euclidean or TSPLIB EUC_2D")
        points = []
        for p in self.points:
            if len(p) != 2 or any(type(x) not in (int, float) or not math.isfinite(x) or abs(x) > 1e9 for x in p):
                raise ValueError("each point needs two finite coordinates within ±1e9")
            points.append(tuple(float(x) for x in p))
        object.__setattr__(self, "points", tuple(points))
        matrix = []
        for a in points:
            row = []
            for b in points:
                d = math.hypot(a[0]-b[0], a[1]-b[1])
                row.append(float(math.floor(d+0.5)) if self.metric == "EUC_2D" else d)
            matrix.append(tuple(row))
        object.__setattr__(self, "distances", tuple(matrix))

    def evaluate(self, tour):
        permutation(tour, len(self.points))
        return sum(self.distances[tour[i-1]][tour[i]] for i in range(len(tour)))

    def to_dict(self):
        return dict(kind=self.kind, name=self.name, points=self.points, metric=self.metric)


@dataclass(frozen=True)
class Knapsack:
    weights: tuple
    values: tuple
    capacity: int
    name: str = "Capacity allocation"
    kind: str = field(default="knapsack", init=False)
    sense: str = field(default="max", init=False)

    def __post_init__(self):
        integer(len(self.weights), "item count", 1, 500)
        if len(self.weights) != len(self.values):
            raise ValueError("weights and values must have equal length")
        for w in self.weights:
            integer(w, "weight", 1)
        for v in self.values:
            integer(v, "value", 0)
        integer(self.capacity, "capacity", 0)
        object.__setattr__(self, "weights", tuple(self.weights))
        object.__setattr__(self, "values", tuple(self.values))

    def evaluate(self, selected):
        if len(selected) != len(self.weights) or any(type(x) is not int or x not in (0, 1) for x in selected):
            raise ValueError("selection must contain one integer 0 or 1 per item")
        if sum(w*x for w, x in zip(self.weights, selected)) > self.capacity:
            raise ValueError("selection exceeds capacity")
        return float(sum(v*x for v, x in zip(self.values, selected)))

    def to_dict(self):
        return dict(kind=self.kind, name=self.name, weights=self.weights, values=self.values, capacity=self.capacity)


@dataclass(frozen=True)
class JobShop:
    jobs: tuple
    name: str = "Machine scheduling"
    kind: str = field(default="jobshop", init=False)
    sense: str = field(default="min", init=False)

    def __post_init__(self):
        integer(len(self.jobs), "job count", 1, 50)
        jobs = []
        for job in self.jobs:
            integer(len(job), "operations per job", 1, 20)
            clean = []
            for op in job:
                if len(op) != 2:
                    raise ValueError("operation must be [machine, duration]")
                integer(op[0], "machine", 0, 19)
                integer(op[1], "duration", 1, 10000)
                clean.append(tuple(op))
            jobs.append(tuple(clean))
        object.__setattr__(self, "jobs", tuple(jobs))

    @property
    def tokens(self):
        return [j for j, job in enumerate(self.jobs) for _ in job]

    def decode(self, order, decoder="append"):
        # The kth occurrence of job j schedules its kth operation.
        if any(type(j) is not int for j in order) or Counter(order) != Counter(self.tokens):
            raise ValueError("job sequence must preserve each job's operation count")
        if decoder not in ("append", "insertion"):
            raise ValueError("decoder must be append or insertion")
        next_op = [0]*len(self.jobs)
        ready = [0]*len(self.jobs)
        machine_ready = {}
        calendars = {}
        schedule = []
        for j in order:
            k = next_op[j]
            machine, duration = self.jobs[j][k]
            if decoder == "append":
                start = max(ready[j], machine_ready.get(machine, 0))
                machine_ready[machine] = start + duration
            else:
                # First open machine interval long enough after the job becomes ready.
                start = ready[j]
                bookings = calendars.setdefault(machine, [])
                position = 0
                for left, right in bookings:
                    if start + duration <= left:
                        break
                    start = max(start, right)
                    position += 1
                bookings.insert(position, (start, start+duration))
            end = start + duration
            schedule.append(dict(job=j, operation=k, machine=machine, start=start, end=end))
            ready[j] = end
            next_op[j] += 1
        return schedule

    def evaluate(self, order, decoder="append"):
        return float(max(op["end"] for op in self.decode(order, decoder)))

    def lower_bound(self):
        loads = {}
        for job in self.jobs:
            for machine, duration in job:
                loads[machine] = loads.get(machine, 0) + duration
        return float(max(max(loads.values()), max(sum(t for _, t in job) for job in self.jobs)))

    def to_dict(self):
        return dict(kind=self.kind, name=self.name, jobs=self.jobs)


def validate_schedule(problem, schedule):
    """Verify a schedule without calling a decoder. Return its makespan."""
    by_task, machines = {}, {}
    for op in schedule:
        j, k, m, start, end = (op[key] for key in ("job", "operation", "machine", "start", "end"))
        if any(type(x) is not int for x in (j, k, m, start, end)):
            raise ValueError("schedule fields must be integers")
        if not (0 <= j < len(problem.jobs) and 0 <= k < len(problem.jobs[j])) or (j, k) in by_task:
            raise ValueError("unknown or repeated operation")
        if start < 0 or (m, end-start) != problem.jobs[j][k]:
            raise ValueError("invalid machine, start or duration")
        by_task[j, k] = (start, end)
        machines.setdefault(m, []).append((start, end))
    for j, job in enumerate(problem.jobs):
        ready = 0
        for k in range(len(job)):
            if (j, k) not in by_task or by_task[j, k][0] < ready:
                raise ValueError("missing operation or job precedence violation")
            ready = by_task[j, k][1]
    for intervals in machines.values():
        intervals.sort()
        if any(a[1] > b[0] for a, b in zip(intervals, intervals[1:])):
            raise ValueError("machine overlap")
    return max(end for _, end in by_task.values())


def problem_from_dict(data):
    if not isinstance(data, dict):
        raise ValueError("instance must be a JSON object")
    classes = {"tsp": TSP, "knapsack": Knapsack, "jobshop": JobShop}
    kind = data.get("kind")
    if kind not in classes:
        raise ValueError("kind must be tsp, knapsack or jobshop")
    try:
        return classes[kind](**{k: v for k, v in data.items() if k != "kind"})
    except (TypeError, KeyError) as exc:
        raise ValueError(f"invalid {kind} instance: {exc}") from exc


def demo_problem(kind="tsp", size=12, seed=7):
    integer(seed, "instance seed", 0, 2**32-1)
    rng = random.Random(seed)
    if kind == "tsp":
        integer(size, "cities", 2, 80)
        return TSP(tuple((round(rng.uniform(0, 100), 2), round(rng.uniform(0, 100), 2)) for _ in range(size)), f"Route · {size} cities · instance {seed}")
    if kind == "knapsack":
        integer(size, "items", 1, 100)
        weights = tuple(rng.randint(2, 25) for _ in range(size))
        values = tuple(rng.randint(5, 100) for _ in range(size))
        return Knapsack(weights, values, sum(weights)//3, f"Allocation · {size} items · instance {seed}")
    if kind == "jobshop":
        integer(size, "jobs", 1, 12)
        jobs = []
        for _ in range(size):
            machines = rng.sample(range(3), 3)
            jobs.append(tuple((m, rng.randint(1, 12)) for m in machines))
        return JobShop(tuple(jobs), f"Schedule · {size} jobs × 3 machines · instance {seed}")
    raise ValueError("unknown problem kind")
