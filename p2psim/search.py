"""Algoritmos de busca em redes P2P não estruturadas.

Modelo de simulação (síncrono, em rodadas):
  * Cada mensagem atravessa exatamente uma aresta por rodada.
  * Mensagem de BUSCA (query) carrega o TTL restante. A origem envia com TTL = ttl;
    ao receber, um nó sem o recurso só retransmite se (ttl - 1) > 0.
  * Quando um nó possui o recurso (ou, nas buscas informadas, conhece a localização
    pelo cache), ele gera uma RESPOSTA que volta à origem pelo caminho reverso
    (cada salto da resposta também é contabilizado como mensagem).
  * A busca termina na rodada em que a resposta chega ao nó de origem, ou quando não
    há mais mensagens em trânsito (recurso não encontrado / TTL esgotado).
  * Total de mensagens = mensagens de busca (incluindo duplicadas descartadas)
    + mensagens de resposta.
  * Nós envolvidos = nós que enviaram ou receberam pelo menos uma mensagem
    (incluindo a origem).
  * Busca informada: cada nó mantém um cache {recurso: dono}. Todo nó por onde a
    resposta passa (incluindo a origem) aprende a localização do recurso. O cache é
    persistente entre buscas, até ser limpo explicitamente.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .network import Network

ALGORITHMS = ("flooding", "informed_flooding", "random_walk", "informed_random_walk")


@dataclass
class Message:
    step: int
    src: str
    dst: str
    kind: str  # "query" | "response"
    ttl: int = 0
    duplicate: bool = False


@dataclass
class SearchResult:
    algo: str
    origin: str
    resource: str
    ttl: int
    found: bool = False
    owner: str | None = None
    answered_by: str | None = None  # nó que respondeu (dono ou nó com cache)
    via_cache: bool = False
    query_messages: int = 0
    response_messages: int = 0
    duplicate_messages: int = 0
    rounds: int = 0
    involved: set[str] = field(default_factory=set)
    response_path: list[str] = field(default_factory=list)  # do respondente até a origem
    messages: list[Message] = field(default_factory=list)

    @property
    def total_messages(self) -> int:
        return self.query_messages + self.response_messages

    @property
    def nodes_involved(self) -> int:
        return len(self.involved)

    def steps(self) -> list[list[Message]]:
        out: list[list[Message]] = [[] for _ in range(self.rounds)]
        for m in self.messages:
            out[m.step - 1].append(m)
        return out

    def report(self) -> str:
        if self.found:
            how = f"cache do nó {self.answered_by}" if self.via_cache else f"nó {self.owner}"
            status = f"ENCONTRADO — recurso '{self.resource}' está em {self.owner} (resposta via {how})"
            if self.total_messages == 0:
                status += " [local, sem mensagens]"
        else:
            status = f"NÃO ENCONTRADO — recurso '{self.resource}'"
        return (
            f"[{self.algo}] origem={self.origin} recurso={self.resource} ttl={self.ttl}\n"
            f"  {status}\n"
            f"  mensagens totais : {self.total_messages} "
            f"(busca={self.query_messages}, resposta={self.response_messages}, "
            f"duplicadas={self.duplicate_messages})\n"
            f"  nós envolvidos   : {self.nodes_involved}\n"
            f"  rodadas (tempo)  : {self.rounds}"
            + (f"\n  caminho resposta : {' -> '.join(self.response_path)}" if len(self.response_path) > 1 else "")
        )


# --------------------------------------------------------------------------- #
def _local_hit(net: Network, node: str, resource: str, informed: bool):
    """Retorna (dono, via_cache) se o nó pode responder, senão None."""
    if resource in net.resources[node]:
        return node, False
    if informed and resource in net.cache[node]:
        return net.cache[node][resource], True
    return None


def _learn(net: Network, nodes, resource: str, owner: str, informed: bool) -> None:
    if informed:
        for n in nodes:
            if n != owner:
                net.cache[n][resource] = owner


def search(net: Network, origin: str, resource: str, ttl: int, algo: str,
           rng: random.Random | None = None) -> SearchResult:
    if origin not in net.adj:
        raise ValueError(f"nó desconhecido: '{origin}'")
    if algo not in ALGORITHMS:
        raise ValueError(f"algoritmo inválido: '{algo}'. Use: {', '.join(ALGORITHMS)}")
    if ttl < 0:
        raise ValueError("ttl deve ser >= 0")
    rng = rng or random.Random()
    informed = algo.startswith("informed")
    res = SearchResult(algo=algo, origin=origin, resource=resource, ttl=ttl)
    res.involved.add(origin)

    hit = _local_hit(net, origin, resource, informed)
    if hit:  # o próprio nó já sabe a resposta: nenhuma mensagem
        res.found, (res.owner, res.via_cache) = True, hit
        res.answered_by = origin
        res.response_path = [origin]
        return res

    if algo.endswith("flooding"):
        _flooding(net, res, informed)
    else:
        _random_walk(net, res, informed, rng)
    return res


# --------------------------------------------------------------------------- #
def _flooding(net: Network, res: SearchResult, informed: bool) -> None:
    origin, resource = res.origin, res.resource
    parent: dict[str, str | None] = {origin: None}
    # mensagens em trânsito: (src, dst, kind, ttl, owner, path)
    inflight = []
    if res.ttl > 0:
        inflight = [(origin, nb, "query", res.ttl, None, None) for nb in net.adj[origin]]
    step = 0
    while inflight:
        step += 1
        nxt = []
        done = False
        for src, dst, kind, ttl, owner, path in inflight:
            res.involved.update((src, dst))
            if kind == "query":
                dup = dst in parent
                res.messages.append(Message(step, src, dst, "query", ttl, dup))
                res.query_messages += 1
                if dup:
                    res.duplicate_messages += 1
                    continue
                parent[dst] = src
                hit = _local_hit(net, dst, resource, informed)
                if hit:
                    own, via_cache = hit
                    nxt.append((dst, src, "response", 0, (own, via_cache, dst), [dst]))
                elif ttl - 1 > 0:
                    nxt.extend((dst, nb, "query", ttl - 1, None, None) for nb in net.adj[dst] if nb != src)
            else:  # response
                res.messages.append(Message(step, src, dst, "response"))
                res.response_messages += 1
                own, via_cache, answered_by = owner
                path = path + [dst]
                _learn(net, (src, dst), resource, own, informed)
                if dst == origin:
                    if not done:
                        done = True
                        res.found, res.owner, res.via_cache = True, own, via_cache
                        res.answered_by, res.response_path = answered_by, path
                else:
                    nxt.append((dst, parent[dst], "response", 0, owner, path))
        res.rounds = step
        if done:
            break
        inflight = nxt


def _random_walk(net: Network, res: SearchResult, informed: bool, rng: random.Random) -> None:
    origin, resource = res.origin, res.resource
    cur, prev, ttl, step = origin, None, res.ttl, 0
    walk = [origin]
    hit = None
    while ttl > 0:
        choices = [n for n in net.adj[cur] if n != prev] or net.adj[cur]
        nxt = rng.choice(choices)
        step += 1
        res.messages.append(Message(step, cur, nxt, "query", ttl, nxt in walk))
        res.query_messages += 1
        res.involved.update((cur, nxt))
        prev, cur, ttl = cur, nxt, ttl - 1
        walk.append(cur)
        hit = _local_hit(net, cur, resource, informed)
        if hit:
            break
    res.rounds = step
    if not hit:
        return

    # resposta volta pelo caminho reverso, sem os ciclos do passeio (loop-erased)
    back: list[str] = []
    for n in reversed(walk):
        if n in back:
            back = back[: back.index(n) + 1]
        else:
            back.append(n)
    own, via_cache = hit
    for a, b in zip(back, back[1:]):
        step += 1
        res.messages.append(Message(step, a, b, "response"))
        res.response_messages += 1
    _learn(net, back, resource, own, informed)
    res.rounds = step
    res.found, res.owner, res.via_cache = True, own, via_cache
    res.answered_by, res.response_path = back[0], back
