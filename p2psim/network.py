"""Leitura, validação e representação de uma rede P2P não estruturada."""
from __future__ import annotations

import json
import os
import re
from collections import deque
from dataclasses import dataclass, field


class ConfigError(Exception):
    """Erro de leitura/validação do arquivo de configuração."""

    def __init__(self, errors):
        if isinstance(errors, str):
            errors = [errors]
        self.errors = list(errors)
        super().__init__("\n".join(self.errors))


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #
def _split_list(value: str) -> list[str]:
    value = value.strip().strip("[]")
    return [v.strip().strip("'\"") for v in value.split(",") if v.strip()]


def _parse_edge(text: str) -> tuple[str, str]:
    text = text.strip()
    if text.startswith("-"):
        text = text[1:].strip()
    text = text.strip("[]()")
    parts = [p.strip().strip("'\"") for p in re.split(r"\s*(?:,|<->|--|->|\s)\s*", text) if p.strip()]
    if len(parts) != 2:
        raise ValueError(f"aresta inválida: '{text}'")
    return parts[0], parts[1]


def parse_text_config(text: str) -> dict:
    """Lê o formato texto do enunciado (estilo YAML simplificado).

    num_nodes: 12
    min_neighbors: 2
    max_neighbors: 4
    resources:
       n1: r1, r2, r3
    edges:
       n1, n2
    """
    data: dict = {"resources": {}, "edges": []}
    section = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip() or line.strip() in ("…", "..."):
            continue
        indented = raw[:1] in (" ", "\t")
        stripped = line.strip()
        try:
            if not indented:
                key, _, value = stripped.partition(":")
                key = key.strip().lower()
                value = value.strip()
                if key in ("resources", "edges"):
                    section = key
                    if value:  # forma inline: edges: [[n1,n2],...]  -> tenta JSON
                        data[key] = json.loads(value)
                    continue
                section = None
                if key in ("num_nodes", "min_neighbors", "max_neighbors"):
                    data[key] = int(value)
                else:
                    data[key] = value
            elif section == "resources":
                node, _, res = stripped.lstrip("- ").partition(":")
                data["resources"][node.strip()] = _split_list(res)
            elif section == "edges":
                data["edges"].append(list(_parse_edge(stripped)))
            else:
                raise ValueError(f"linha indentada fora de uma seção: '{stripped}'")
        except (ValueError, json.JSONDecodeError) as exc:
            raise ConfigError(f"linha {lineno}: {exc}") from None
    return data


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ConfigError(f"JSON inválido: {exc}") from None
    elif ext in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore
        except ImportError:
            data = parse_text_config(text)  # o formato texto é um subconjunto
        else:
            try:
                data = yaml.safe_load(text)
            except yaml.YAMLError:
                data = parse_text_config(text)
    else:
        data = parse_text_config(text)
    return normalize_config(data)


def normalize_config(data: dict) -> dict:
    """Converte variações aceitas (listas, strings) para um formato canônico."""
    if not isinstance(data, dict):
        raise ConfigError("o arquivo de configuração deve ser um mapeamento chave/valor")
    errors = []
    for key in ("num_nodes", "min_neighbors", "max_neighbors", "resources", "edges"):
        if key not in data:
            errors.append(f"campo obrigatório ausente: '{key}'")
    if errors:
        raise ConfigError(errors)
    resources = {}
    for node, res in (data["resources"] or {}).items():
        if isinstance(res, str):
            res = _split_list(res)
        resources[str(node)] = [str(r) for r in (res or [])]
    edges = []
    for e in data["edges"] or []:
        try:
            a, b = _parse_edge(e) if isinstance(e, str) else (str(e[0]), str(e[1]))
            if isinstance(e, (list, tuple)) and len(e) != 2:
                raise ValueError(f"aresta inválida: {e}")
        except (ValueError, IndexError, TypeError):
            raise ConfigError(f"aresta inválida: {e!r}") from None
        edges.append((a, b))
    try:
        return {
            "num_nodes": int(data["num_nodes"]),
            "min_neighbors": int(data["min_neighbors"]),
            "max_neighbors": int(data["max_neighbors"]),
            "resources": resources,
            "edges": edges,
        }
    except (TypeError, ValueError):
        raise ConfigError("num_nodes, min_neighbors e max_neighbors devem ser inteiros") from None


# --------------------------------------------------------------------------- #
# Rede
# --------------------------------------------------------------------------- #
@dataclass
class Network:
    num_nodes: int
    min_neighbors: int
    max_neighbors: int
    resources: dict[str, set[str]]
    adj: dict[str, list[str]]
    cache: dict[str, dict[str, str]] = field(default_factory=dict)  # nó -> {recurso: dono}
    warnings: list[str] = field(default_factory=list)

    # ---- construção --------------------------------------------------------
    @classmethod
    def from_config(cls, cfg: dict) -> "Network":
        errors, warnings = [], []
        nodes = set(cfg["resources"])
        for a, b in cfg["edges"]:
            nodes.update((a, b))

        # 4. arestas de um nó para ele mesmo
        for a, b in cfg["edges"]:
            if a == b:
                errors.append(f"[auto-laço] aresta de '{a}' para ele mesmo")

        adj: dict[str, list[str]] = {n: [] for n in nodes}
        seen_edges = set()
        for a, b in cfg["edges"]:
            if a == b:
                continue
            key = frozenset((a, b))
            if key in seen_edges:
                warnings.append(f"aresta duplicada ignorada: {a} - {b}")
                continue
            seen_edges.add(key)
            adj[a].append(b)
            adj[b].append(a)

        # consistência com num_nodes
        if len(nodes) != cfg["num_nodes"]:
            errors.append(
                f"[num_nodes] declarado {cfg['num_nodes']}, mas o arquivo define {len(nodes)} nós"
            )
        if cfg["min_neighbors"] < 0 or cfg["max_neighbors"] < cfg["min_neighbors"]:
            errors.append("[vizinhos] exige 0 <= min_neighbors <= max_neighbors")

        # 3. nós sem recursos
        for n in sorted(nodes, key=natural_key):
            if not cfg["resources"].get(n):
                errors.append(f"[sem recursos] o nó '{n}' não possui recursos")

        # 2. limites de vizinhos
        for n in sorted(nodes, key=natural_key):
            deg = len(adj[n])
            if deg < cfg["min_neighbors"] or deg > cfg["max_neighbors"]:
                errors.append(
                    f"[grau] o nó '{n}' tem {deg} vizinho(s); permitido "
                    f"[{cfg['min_neighbors']}, {cfg['max_neighbors']}]"
                )

        # 1. rede não particionada
        if nodes:
            comps = connected_components(adj)
            if len(comps) > 1:
                desc = "; ".join(
                    "{" + ", ".join(sorted(c, key=natural_key)[:6]) + (", …" if len(c) > 6 else "") + "}"
                    for c in comps
                )
                errors.append(f"[partição] a rede possui {len(comps)} componentes desconexas: {desc}")
        else:
            errors.append("a rede não possui nós")

        if errors:
            raise ConfigError(errors)

        for n in adj:
            adj[n].sort(key=natural_key)
        return cls(
            num_nodes=cfg["num_nodes"],
            min_neighbors=cfg["min_neighbors"],
            max_neighbors=cfg["max_neighbors"],
            resources={n: set(r) for n, r in cfg["resources"].items()},
            adj=adj,
            cache={n: {} for n in nodes},
            warnings=warnings,
        )

    @classmethod
    def from_file(cls, path: str) -> "Network":
        return cls.from_config(load_config(path))

    # ---- consultas ---------------------------------------------------------
    @property
    def nodes(self) -> list[str]:
        return sorted(self.adj, key=natural_key)

    @property
    def edges(self) -> list[tuple[str, str]]:
        return sorted(
            {tuple(sorted((a, b), key=natural_key)) for a in self.adj for b in self.adj[a]},
            key=lambda e: (natural_key(e[0]), natural_key(e[1])),
        )

    @property
    def all_resources(self) -> list[str]:
        return sorted({r for rs in self.resources.values() for r in rs}, key=natural_key)

    def holders(self, resource: str) -> list[str]:
        return [n for n in self.nodes if resource in self.resources[n]]

    def clear_cache(self) -> None:
        for n in self.cache:
            self.cache[n].clear()

    def summary(self) -> str:
        degs = [len(v) for v in self.adj.values()]
        return (
            f"{len(self.adj)} nós, {len(self.edges)} arestas, "
            f"grau min/méd/máx = {min(degs)}/{sum(degs) / len(degs):.2f}/{max(degs)}, "
            f"{len(self.all_resources)} recursos distintos, diâmetro = {self.diameter()}"
        )

    def diameter(self) -> int:
        best = 0
        for s in self.adj:
            dist = bfs_distances(self.adj, s)
            best = max(best, max(dist.values()))
        return best

    def to_config(self) -> dict:
        return {
            "num_nodes": len(self.adj),
            "min_neighbors": self.min_neighbors,
            "max_neighbors": self.max_neighbors,
            "resources": {n: sorted(self.resources[n], key=natural_key) for n in self.nodes},
            "edges": [list(e) for e in self.edges],
        }


# --------------------------------------------------------------------------- #
# utilidades
# --------------------------------------------------------------------------- #
def natural_key(s: str):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(s))]


def bfs_distances(adj: dict[str, list[str]], start: str) -> dict[str, int]:
    dist = {start: 0}
    q = deque([start])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in dist:
                dist[v] = dist[u] + 1
                q.append(v)
    return dist


def connected_components(adj: dict[str, list[str]]) -> list[set[str]]:
    seen, comps = set(), []
    for n in adj:
        if n in seen:
            continue
        comp = set(bfs_distances(adj, n))
        seen |= comp
        comps.append(comp)
    return comps


def write_text_config(cfg: dict, path: str) -> None:
    lines = [
        f"num_nodes: {cfg['num_nodes']}",
        f"min_neighbors: {cfg['min_neighbors']}",
        f"max_neighbors: {cfg['max_neighbors']}",
        "resources:",
    ]
    for n, rs in cfg["resources"].items():
        lines.append(f"   {n}: {', '.join(rs)}")
    lines.append("edges:")
    for a, b in cfg["edges"]:
        lines.append(f"   {a}, {b}")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
