"""Geradores de topologias P2P válidas (usados nos testes comparativos)."""
from __future__ import annotations

import random

from .network import ConfigError, Network

TOPOLOGIES = ("random", "ring", "small_world", "scale_free", "grid")


def _resources(n: int, rng: random.Random, replication: int = 2, per_node: int = 3) -> dict:
    total_slots = n * per_node
    distinct = max(1, total_slots // replication)
    pool = [f"r{i}" for i in range(1, distinct + 1)]
    slots = (pool * replication)[:total_slots]
    rng.shuffle(slots)
    res = {f"n{i}": set() for i in range(1, n + 1)}
    for idx, r in enumerate(slots):
        res[f"n{idx % n + 1}"].add(r)
    return {k: sorted(v, key=lambda x: int(x[1:])) for k, v in res.items()}


def _edges_ring(n, k):
    edges = set()
    for i in range(n):
        for j in range(1, k + 1):
            a, b = i, (i + j) % n
            edges.add((min(a, b), max(a, b)))
    return edges


def _edges_random(n, lo, hi, rng, avg):
    deg = [0] * n
    edges = set()
    order = list(range(n))
    rng.shuffle(order)
    # árvore geradora aleatória respeitando o grau máximo (garante conectividade)
    for idx in range(1, n):
        cands = [order[j] for j in range(idx) if deg[order[j]] < hi]
        u, v = order[idx], rng.choice(cands)
        edges.add((min(u, v), max(u, v)))
        deg[u] += 1
        deg[v] += 1
    target = int(avg * n / 2)
    tries = 0
    while (len(edges) < target or min(deg) < lo) and tries < 20000:
        tries += 1
        low = [i for i in range(n) if deg[i] < lo]
        u = rng.choice(low) if low else rng.randrange(n)
        cands = [v for v in range(n) if v != u and deg[v] < hi and (min(u, v), max(u, v)) not in edges]
        if deg[u] >= hi or not cands:
            continue
        v = rng.choice(cands)
        edges.add((min(u, v), max(u, v)))
        deg[u] += 1
        deg[v] += 1
    return edges


def _edges_small_world(n, k, p, hi, rng):
    edges = _edges_ring(n, k)
    deg = [2 * k] * n
    for (a, b) in sorted(edges):
        if rng.random() < p:
            cands = [c for c in range(n) if c != a and deg[c] < hi
                     and (min(a, c), max(a, c)) not in edges]
            if not cands or deg[b] <= 2:
                continue
            c = rng.choice(cands)
            edges.discard((a, b))
            deg[b] -= 1
            edges.add((min(a, c), max(a, c)))
            deg[c] += 1
    return edges


def _edges_scale_free(n, m, hi, rng):
    """Barabási–Albert com limite de grau (max_neighbors)."""
    edges = set()
    deg = [0] * n
    for i in range(m + 1):  # clique inicial
        for j in range(i + 1, m + 1):
            edges.add((i, j))
            deg[i] += 1
            deg[j] += 1
    for u in range(m + 1, n):
        targets = set()
        while len(targets) < m:
            cands = [v for v in range(u) if deg[v] < hi and v not in targets]
            weights = [deg[v] for v in cands]
            targets.add(rng.choices(cands, weights=weights)[0])
        for v in targets:
            edges.add((v, u))
            deg[u] += 1
            deg[v] += 1
    return edges


def _edges_grid(n):
    cols = int(n ** 0.5)
    while n % cols:
        cols -= 1
    edges = set()
    for i in range(n):
        r, c = divmod(i, cols)
        if c + 1 < cols:
            edges.add((i, i + 1))
        if i + cols < n:
            edges.add((i, i + cols))
    return edges


def generate(topology: str, n: int, seed: int = 0, replication: int = 2, per_node: int = 3) -> dict:
    """Gera um dicionário de configuração válido para a topologia pedida."""
    rng = random.Random(seed)
    for attempt in range(200):
        if topology == "random":
            lo, hi = 2, 5
            edges = _edges_random(n, lo, hi, rng, avg=3.2)
        elif topology == "ring":
            lo, hi = 2, 2
            edges = _edges_ring(n, 1)
        elif topology == "small_world":
            lo, hi = 2, 6
            edges = _edges_small_world(n, 2, 0.15, hi, rng)
        elif topology == "scale_free":
            lo, hi = 2, max(8, n // 4)
            edges = _edges_scale_free(n, 2, hi, rng)
        elif topology == "grid":
            lo, hi = 2, 4
            edges = _edges_grid(n)
        else:
            raise ValueError(f"topologia desconhecida: {topology}. Use: {', '.join(TOPOLOGIES)}")
        cfg = {
            "num_nodes": n,
            "min_neighbors": lo,
            "max_neighbors": hi,
            "resources": _resources(n, rng, replication, per_node),
            "edges": sorted((f"n{a + 1}", f"n{b + 1}") for a, b in edges),
        }
        cfg["edges"].sort(key=lambda e: (int(e[0][1:]), int(e[1][1:])))
        try:
            Network.from_config(cfg)
            return cfg
        except ConfigError:
            continue
    raise RuntimeError(f"não foi possível gerar topologia {topology} válida com n={n}")
