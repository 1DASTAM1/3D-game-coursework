from collections import Counter, deque
import heapq
import json
import math
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[1]
SIZE = 30
ROOMS = ((1, 1, 6, 6), (23, 23, 28, 28))
WOOD_GATES = ((6, 3), (23, 25))
METAL_GATES = ((10, 12), (20, 18))
START = (3, 3)
EXIT = (28, 25)
EXIT_APPROACH = (27, 25)
ENEMIES = {
    1: {1: 5, 2: 5, 3: 0, 4: 1, 5: 1},
    2: {1: 8, 2: 7, 3: 1, 4: 2, 5: 2},
    3: {1: 11, 2: 11, 3: 4, 4: 3, 5: 3},
}
ITEMS = {
    1: {1: 5, 2: 10, 3: 0, 4: 0, 5: 5},
    2: {1: 7, 2: 14, 3: 1, 4: 7, 5: 7},
    3: {1: 13, 2: 23, 3: 1, 4: 14, 5: 13},
}

class InvalidMap(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise InvalidMap(message)

def neighbors(point):
    x, y = point
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if 0 <= x + dx < SIZE and 0 <= y + dy < SIZE:
            yield x + dx, y + dy

def wood(x, y):
    return any(x1 <= x <= x2 and y1 <= y <= y2 for x1, y1, x2, y2 in ROOMS)

def distances(grid, start=START, opened=None):
    queue = deque([start])
    result = {start: 0}
    while queue:
        point = queue.popleft()
        for x, y in neighbors(point):
            if (x, y) in result or grid[y][x] in '#S':
                continue
            if grid[y][x] == 'd' and opened is not None and (x, y) not in opened:
                continue
            result[x, y] = result[point] + 1
            queue.append((x, y))
    return result

def sight(grid, start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    steps = max(1, math.ceil(math.hypot(dx, dy) / 0.05))
    for i in range(steps + 1):
        x = math.floor(start[0] + 0.5 + dx * i / steps)
        y = math.floor(start[1] + 0.5 + dy * i / steps)
        if grid[y][x] in '#S':
            return False
    return True

def prepare_geometry(raw):
    require(len(raw) == SIZE and all(len(row) == SIZE for row in raw), 'GAN must output 30x30')
    require(all(c in '.#' for row in raw for c in row), 'Invalid GAN token')
    grid = [list(row) for row in raw]
    protected = set()
    for y in range(SIZE):
        for x in range(SIZE):
            if x in (0, SIZE - 1) or y in (0, SIZE - 1):
                grid[y][x] = '#'
                protected.add((x, y))
    for x1, y1, x2, y2 in ROOMS:
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                grid[y][x] = '#' if x in (x1, x2) or y in (y1, y2) else '.'
                protected.add((x, y))
    for x, y in WOOD_GATES:
        grid[y][x] = 'd'

        for xx in (x - 1, x + 1):
            grid[y][xx] = '.'
            protected.add((xx, y))
    grid[EXIT[1]][EXIT[0]] = 'S'
    for x, y in METAL_GATES:
        for dy in (-1, 0, 1):
            grid[y + dy][x] = 'd' if dy == 0 else '#'
            protected.add((x, y + dy))
        for xx in (x - 1, x + 1):
            grid[y][xx] = '.'
            protected.add((xx, y))

    carved = 0
    for _ in range(SIZE * SIZE):
        reached = distances(grid)
        remaining = {(x, y) for y in range(SIZE) for x in range(SIZE)
                     if grid[y][x] in '.d' and (x, y) not in reached}
        if not remaining:
            break
        costs = {p: 0 for p in reached}
        parent = {}
        queue = [(0, p) for p in reached]
        heapq.heapify(queue)
        goal = None
        while queue:
            cost, point = heapq.heappop(queue)
            if cost != costs[point]:
                continue
            if point in remaining:
                goal = point
                break
            for nxt in neighbors(point):
                x, y = nxt
                if grid[y][x] in '#S' and nxt in protected:
                    continue
                new_cost = cost + (10 if grid[y][x] == '#' else 1)
                if new_cost < costs.get(nxt, math.inf):
                    costs[nxt], parent[nxt] = new_cost, point
                    heapq.heappush(queue, (new_cost, nxt))
        require(goal is not None, 'Cannot connect all regions without breaking protected rooms')
        while goal not in reached:
            x, y = goal
            if grid[y][x] == '#':
                grid[y][x] = '.'
                carved += 1
            goal = parent[goal]
    else:
        raise InvalidMap('Connectivity repair exceeded its bound')
    require(carved <= 120, 'Too many repairs: reject this GAN sample')
    outside = [grid[y][x] for y in range(1, 29) for x in range(1, 29) if not wood(x, y)]
    density = outside.count('#') / len(outside)
    require(0.10 <= density <= 0.55, f'Unusable wall density: {density:.3f}')
    return grid, {'carved_cells': carved, 'wall_density': density,
                  'changed_cells': sum(grid[y][x] != raw[y][x] for y in range(SIZE) for x in range(SIZE))}

def make_level(raw, level, seed, model_hash):
    rng = random.Random(seed)
    grid, repair = prepare_geometry(raw)
    distance = distances(grid)
    enemies = [[0] * SIZE for _ in range(SIZE)]
    items = [[0] * SIZE for _ in range(SIZE)]
    gates = WOOD_GATES + METAL_GATES
    candidates = [(x, y) for (x, y), d in distance.items()
                  if grid[y][x] == '.' and not wood(x, y) and d >= 9
                  and all(abs(x - gx) + abs(y - gy) > 2 for gx, gy in gates)]
    occupied = set()

    for kind in (3, 4, 5, 1, 2):
        for _ in range(ENEMIES[level][kind]):
            eligible = [(x, y) for x, y in candidates if (x, y) not in occupied
                        and all(abs(x - ox) + abs(y - oy) >= 2 for ox, oy in occupied)
                        and (kind not in (3, 4) or
                             (distance[x, y] >= 16 and not sight(grid, (7, 3), (x, y))))]
            require(eligible, f'No valid spawn for enemy {kind}')

            rng.shuffle(eligible)
            point = max(eligible, key=lambda p: min((abs(p[0]-q[0])+abs(p[1]-q[1])
                        for q in occupied), default=10))
            occupied.add(point)
            enemies[point[1]][point[0]] = kind

    remaining = ITEMS[level].copy()
    for kind, x, y in [(2, 4, 4), (5, 4, 2), (1, 26, 25)] + ([(3, 4, 3), (4, 5, 4)] if level >= 2 else []):
        items[y][x] = kind
        occupied.add((x, y))
        remaining[kind] -= 1
    occupied.add(START)

    free = [(x, y) for x, y in distance if grid[y][x] == '.' and (x, y) not in occupied
            and not wood(x, y) and all(abs(x-gx)+abs(y-gy) > 1 for gx, gy in gates)]
    free.sort(key=lambda p: (distance[p], p))
    bands = [free[i * len(free)//4:(i+1) * len(free)//4] for i in range(4)]
    for band in bands:
        rng.shuffle(band)
    for kind in (2, 4, 1, 5):
        for index in range(remaining[kind]):
            band = bands[index % 4]
            require(band, 'Insufficient space for supplies')
            x, y = band.pop()
            items[y][x] = kind
    walls, floor, ceiling = [], [], []
    for y in range(SIZE):
        walls.append([5 if (x, y) == EXIT else (6 if wood(x, y) else 4) if grid[y][x] == 'd'
                      else 7 if wood(x, y) else 1 for x in range(SIZE)])
        floor.append([2 if wood(x, y) else 8 for x in range(SIZE)])
        ceiling.append([9 if wood(x, y) else 10 if grid[y][x] == 'd' else 3 for x in range(SIZE)])
    encode = lambda layer: [' '.join(map(str, row)) for row in layer]
    result = {'textureCatalog': '../textures.json', 'enemyCatalog': '../enemies.json',
              'entityCatalog': '../entities.json', 'player': {'hp': 100, 'x': 3.5, 'y': 3.5, 'angle': 0},
              'geometry': [''.join(row) for row in grid], 'walls': encode(walls), 'floor': encode(floor),
              'ceiling': encode(ceiling), 'enemies': encode(enemies), 'entities': encode(items),
              'exit': {'nextLevel': f'level{level+1}.json'} if level < 3 else {'victory': True},
              'generation': {'generator': 'TOAD-GAN + deterministic constraints', 'seed': seed,
                             'checkpoint_sha256': model_hash, 'repair': repair}}
    validate_level(result, level)
    return result

def layer(data, name):
    rows = data.get(name)
    require(isinstance(rows, list) and len(rows) == SIZE, f'{name}: wrong height')
    try:
        values = [[int(n) for n in row.split()] for row in rows]
    except (ValueError, AttributeError):
        raise InvalidMap(f'{name}: expected rows of integer IDs')
    require(all(len(row) == SIZE for row in values), f'{name}: wrong width')
    return values

def validate_level(data, level):
    require(level in ENEMIES, 'Unknown level')
    grid = data.get('geometry')
    require(isinstance(grid, list) and len(grid) == SIZE and
            all(isinstance(row, str) and len(row) == SIZE for row in grid), 'geometry must be 30x30')
    require(all(c in '#.dS' for row in grid for c in row), 'Unknown geometry token')
    require(all(grid[y][x] == '#' for y in range(SIZE) for x in range(SIZE)
                if x in (0, SIZE-1) or y in (0, SIZE-1)), 'Open perimeter')
    require(sum(row.count('S') for row in grid) == 1 and grid[EXIT[1]][EXIT[0]] == 'S', 'Invalid exit')
    require(data.get('player') == {'hp': 100, 'x': 3.5, 'y': 3.5, 'angle': 0}, 'Invalid player start')
    expected_exit = {'nextLevel': f'level{level+1}.json'} if level < 3 else {'victory': True}
    require(data.get('exit') == expected_exit, 'Broken level transition')
    layers = {name: layer(data, name) for name in ('walls', 'floor', 'ceiling', 'enemies', 'entities')}
    for key, file in (('textureCatalog', 'textures.json'), ('enemyCatalog', 'enemies.json'), ('entityCatalog', 'entities.json')):
        require(data.get(key) == '../' + file, f'Invalid {key}')
    catalog = json.loads((ROOT / 'textures.json').read_text(encoding='utf-8'))['textures']
    enemy_catalog = json.loads((ROOT / 'enemies.json').read_text(encoding='utf-8'))['enemies']
    entity_catalog = json.loads((ROOT / 'entities.json').read_text(encoding='utf-8'))
    for path in list(catalog.values()) + [v['texture'] for v in enemy_catalog.values()] + [v['texture'] for v in entity_catalog['entities'].values()] + list(entity_catalog['effects'].values()):
        require((ROOT / path).is_file(), f'Missing asset: {path}')
    for x1, y1, x2, y2 in ROOMS:
        for y in range(y1, y2+1):
            for x in range(x1, x2+1):
                expected = 'S' if (x, y) == EXIT else 'd' if (x, y) in WOOD_GATES else '#' if x in (x1, x2) or y in (y1, y2) else '.'
                require(grid[y][x] == expected, 'Broken wooden room')
    gates = {(x, y) for y in range(SIZE) for x in range(SIZE) if grid[y][x] == 'd'}
    require(gates == set(WOOD_GATES + METAL_GATES), 'Unexpected/missing doors')
    approaches = {}
    for x, y in gates:
        horizontal = grid[y][x-1] in '#S' and grid[y][x+1] in '#S'
        vertical = grid[y-1][x] in '#S' and grid[y+1][x] in '#S'
        require(horizontal != vertical, 'Door must have exactly two opposite wall supports')
        sides = ((x, y-1), (x, y+1)) if horizontal else ((x-1, y), (x+1, y))
        require(all(grid[yy][xx] == '.' for xx, yy in sides), 'Blocked door approach')
        approaches[x, y] = sides

    opened = set()
    while True:
        reached = distances(grid, opened=opened)
        available = {door for door, sides in approaches.items() if any(p in reached for p in sides)}
        if available <= opened:
            break
        opened |= available
    require(opened == gates, 'A gate cannot be opened from the reachable area')
    traversable = {(x, y) for y in range(SIZE) for x in range(SIZE) if grid[y][x] in '.d'}
    require(set(reached) == traversable, 'Unreachable region')
    require(EXIT_APPROACH in reached and reached[EXIT_APPROACH] >= 35, 'Exit unreachable or route too short')

    counts, supplies, enemy_positions = Counter(), Counter(), []
    for y in range(SIZE):
        for x in range(SIZE):
            w = wood(x, y)
            require(layers['floor'][y][x] == (2 if w else 8), 'Wrong floor material')
            require(layers['ceiling'][y][x] == (9 if w else 10 if (x, y) in gates else 3), 'Wrong ceiling')
            expected_wall = 5 if (x, y) == EXIT else (6 if w else 4) if (x, y) in gates else 7 if w else 1
            require(layers['walls'][y][x] == expected_wall, 'Wrong wall/gate material')
            enemy, item = layers['enemies'][y][x], layers['entities'][y][x]
            require(enemy in (0, 1, 2, 3, 4, 5) and item in (0, 1, 2, 3, 4, 5), 'Unknown entity ID')
            require(not (enemy and item), 'Overlapping enemy and pickup')
            if enemy or item:
                require(grid[y][x] == '.' and (x, y) in reached and (x, y) != START, 'Invalid object position')
            if enemy:
                counts[enemy] += 1
                enemy_positions.append((x, y))
                require(not w and reached[x, y] >= 9, 'Unsafe enemy spawn')
                require(all(abs(x-gx)+abs(y-gy) > 2 for gx, gy in gates), 'Enemy blocks gate')
                if enemy in (3, 4):
                    require(reached[x, y] >= 16 and not sight(grid, (7, 3), (x, y)), 'Boss/sniper ambush at spawn')
            if item:
                supplies[item] += 1
                if item == 3:
                    require((x, y) == (4, 3) and level >= 2, 'Shotgun must be in arrival room')
    require(all(counts[k] == n for k, n in ENEMIES[level].items()), 'Wrong enemy composition')
    require(all(supplies[k] == n for k, n in ITEMS[level].items()), 'Wrong pickup composition')
    require(sum(counts.values()) <= 32 and sum(supplies.values()) <= 64, 'Engine capacity exceeded')
    require(all(abs(x-u)+abs(y-v) >= 2 for i, (x, y) in enumerate(enemy_positions)
                for u, v in enemy_positions[i+1:]), 'Enemies too close together')
    require(layers['entities'][4][4] == 2 and layers['entities'][2][4] == 5, 'Missing starting supplies')
    require(layers['entities'][25][26] == 1, 'Missing exit-room medkit')
    if level >= 2:
        require(layers['entities'][3][4] == 3 and layers['entities'][4][5] == 4, 'Missing starting shotgun/shells')

    rounds_needed = sum(counts[k] * math.ceil(enemy_catalog[str(k)]['hp'] / 25) for k in counts)
    rounds_available = 20 + supplies[2] * entity_catalog['entities']['2']['amount']
    require(rounds_available >= math.ceil(rounds_needed * 1.3), 'Insufficient ammunition reserve')

def validate_campaign(maps):
    require(len(maps) == 3, 'Campaign must have three maps')
    for i, data in enumerate(maps):
        validate_level(data, i+1)
    require(len({tuple(data['geometry']) for data in maps}) == 3, 'Repeated map layouts')
