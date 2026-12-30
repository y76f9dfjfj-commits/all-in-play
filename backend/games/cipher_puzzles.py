from random import Random

from .base import View


def rotate(points: list[list[int]]) -> list[list[int]]:
    """Поворачивает фигуру на четверть оборота и нормализует координаты."""
    turned = [[-y, x] for x, y in points]
    left = min(x for x, y in turned)
    top = min(y for x, y in turned)
    return sorted([[x - left, y - top] for x, y in turned])


def generate(kind: str, level: int, rng: Random) -> tuple[View, str]:
    """Создаёт визуальную задачу с четырьмя различными ответами."""
    data: View = {}
    answer: int | list[int] | list[list[int]]
    choices: list[int | list[int] | list[list[int]]]
    if kind == "sequence":
        period = 2 if level == 0 else 3
        shapes = rng.sample(range(4), period)
        offset = rng.randrange(period)

        def item(i: int) -> list[int]:
            return [shapes[(i + offset) % period], i % 2 if level == 2 else 0, 0]

        length = 6 if level < 2 else 8
        data["row"] = [item(i) for i in range(length)]
        answer = item(length)
        choices = [[i, answer[1], 0] for i in range(4)]
        if level == 2:
            choices = [
                answer,
                [answer[0], 1 - answer[1], 0],
                [(answer[0] + 1) % 4, answer[1], 0],
                [(answer[0] + 1) % 4, 1 - answer[1], 0],
            ]
    elif kind == "pattern":
        shape = rng.randrange(4)
        stripe = rng.randrange(2)

        def tile(row: int, col: int) -> list[int]:
            return [
                (shape + row + col) % 4,
                (row + stripe) % 2 if level >= 1 else 0,
                col + 1 if level == 2 else 0,
            ]

        data["grid"] = [tile(i // 3, i % 3) for i in range(8)]
        answer = tile(2, 2)
        choices = [[i, answer[1], answer[2]] for i in range(4)]
        if level:
            choices[(answer[0] + 1) % 4] = [answer[0], 1 - answer[1], answer[2]]
        if level == 2:
            choices[(answer[0] + 2) % 4] = [answer[0], answer[1], 2]
    elif kind == "shape":
        size = 4 + level
        original = [[0, i] for i in range(size - 1)] + [[1, size - 2]]
        for _ in range(rng.randrange(4)):
            original = rotate(original)
        answer = original
        for _ in range(rng.randint(1, 3)):
            answer = rotate(answer)
        mirror = sorted([[max(x for x, y in original) - x, y] for x, y in original])
        choices = [answer, mirror]
        while len(choices) < 4:
            mirror = rotate(mirror)
            if mirror not in choices:
                choices.append(mirror)
        data["shape"] = original
    else:
        size = [4, 5, 7][level]
        exits = [row * size + size - 1 for row in rng.sample(range(size), 4)]
        winner = rng.randrange(4)
        blocked = set(exits) - {exits[winner]}
        seen = {0}
        edges: list[list[int]] = []
        stack = [0]
        while stack:
            current = stack[-1]
            x, y = current % size, current // size
            neighbors = [
                ny * size + nx
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
                if 0 <= nx < size and 0 <= ny < size and ny * size + nx not in seen | blocked
            ]
            if not neighbors:
                stack.pop()
                continue
            nxt = rng.choice(neighbors)
            edges.append([current, nxt])
            seen.add(nxt)
            stack.append(nxt)
        data.update(size=size, edges=edges, exits=exits)
        answer = winner
        choices = list(range(4))
    rng.shuffle(choices)
    correct = str(choices.index(answer))
    return {
        "type": kind,
        "data": data,
        "options": [{"id": str(i), "drawing": value} for i, value in enumerate(choices)],
    }, correct
