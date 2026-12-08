#!/usr/bin/env python3
"""Simulador de busca em redes P2P não estruturadas.

Exemplos:
  python p2p_search.py configs/exemplo.txt                      # modo interativo
  python p2p_search.py configs/exemplo.txt --search n1 r9 --ttl 4 --algo flooding
  python p2p_search.py configs/exemplo.txt --compare n1 r9 --ttl 4
  python p2p_search.py configs/exemplo.txt --gui                # visualização + animação
  python p2p_search.py --generate small_world 30 --out configs/sw30.txt
"""
from __future__ import annotations

import argparse
import copy
import random
import shlex
import sys

from p2psim.generators import TOPOLOGIES, generate
from p2psim.network import ConfigError, Network, write_text_config
from p2psim.search import ALGORITHMS, search

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HELP = """Comandos:
  search <nó> <recurso> <ttl> <algo>   executa uma busca (algo: flooding, informed_flooding,
                                       random_walk, informed_random_walk)
  compare <nó> <recurso> <ttl>         executa os 4 algoritmos (cada um sobre uma cópia da rede)
  trace                                mostra mensagem a mensagem a última busca
  info                                 resumo da rede
  nodes                                lista nós, vizinhos e recursos
  where <recurso>                      mostra quais nós possuem o recurso
  cache [nó]                           mostra o cache da busca informada
  clearcache                           limpa os caches de todos os nós
  seed <n>                             fixa a semente do passeio aleatório
  load <arquivo>                       carrega e valida outro arquivo de configuração
  gui                                  abre a interface gráfica com animação
  help | quit"""


def load(path: str) -> Network | None:
    try:
        net = Network.from_file(path)
    except FileNotFoundError:
        print(f"Erro: arquivo não encontrado: {path}")
        return None
    except ConfigError as exc:
        print(f"Configuração INVÁLIDA ({path}):")
        for e in exc.errors:
            print(f"  ✗ {e}")
        return None
    print(f"Configuração válida ({path}): {net.summary()}")
    for w in net.warnings:
        print(f"  ! aviso: {w}")
    print("  ✓ rede conectada  ✓ limites de vizinhos  ✓ todos os nós têm recursos  ✓ sem auto-laços")
    return net


def print_trace(res) -> None:
    if not res.messages:
        print("  (nenhuma mensagem trocada)")
    for step in res.steps():
        for m in step:
            tag = "BUSCA   " if m.kind == "query" else "RESPOSTA"
            extra = f" ttl={m.ttl}" if m.kind == "query" else ""
            dup = "  (duplicada, descartada)" if m.duplicate and m.kind == "query" and res.algo.endswith("flooding") else ""
            dup = dup or ("  (nó revisitado)" if m.duplicate and m.kind == "query" else "")
            print(f"  t={m.step:<3} {tag} {m.src:>5} -> {m.dst:<5}{extra}{dup}")


def run_compare(net: Network, node: str, resource: str, ttl: int, seed: int | None) -> None:
    print(f"{'algoritmo':<22}{'achou':>6}{'mensagens':>11}{'nós env.':>10}{'rodadas':>9}  dono")
    for algo in ALGORITHMS:
        net_copy = copy.deepcopy(net)
        r = search(net_copy, node, resource, ttl, algo, random.Random(seed))
        print(f"{algo:<22}{'sim' if r.found else 'não':>6}{r.total_messages:>11}"
              f"{r.nodes_involved:>10}{r.rounds:>9}  {r.owner or '-'}")


def repl(net: Network, path: str) -> None:
    print("\nDigite 'help' para ver os comandos.")
    last = None
    rng = random.Random()
    while True:
        try:
            line = input("p2p> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not line:
            continue
        args = shlex.split(line)
        cmd, args = args[0].lower(), args[1:]
        try:
            if cmd in ("quit", "exit", "q"):
                return
            elif cmd in ("help", "?"):
                print(HELP)
            elif cmd in ("search", "s"):
                if len(args) != 4:
                    print("uso: search <nó> <recurso> <ttl> <algo>")
                    continue
                last = search(net, args[0], args[1], int(args[2]), args[3], rng)
                print(last.report())
            elif cmd == "compare":
                if len(args) != 3:
                    print("uso: compare <nó> <recurso> <ttl>")
                    continue
                run_compare(net, args[0], args[1], int(args[2]), rng.randrange(1 << 30))
            elif cmd == "trace":
                print_trace(last) if last else print("nenhuma busca realizada ainda")
            elif cmd == "info":
                print(net.summary())
            elif cmd == "nodes":
                for n in net.nodes:
                    print(f"  {n:<5} vizinhos={', '.join(net.adj[n]):<30} recursos={', '.join(sorted(net.resources[n]))}")
            elif cmd == "where":
                print(f"  {args[0]}: {', '.join(net.holders(args[0])) or '(nenhum nó)'}")
            elif cmd == "cache":
                targets = args or net.nodes
                for n in targets:
                    c = net.cache.get(n)
                    if c is None:
                        print(f"  nó desconhecido: {n}")
                    elif c or args:
                        print(f"  {n}: " + (", ".join(f"{r}->{o}" for r, o in sorted(c.items())) or "(vazio)"))
                if not args and not any(net.cache.values()):
                    print("  todos os caches estão vazios")
            elif cmd == "clearcache":
                net.clear_cache()
                print("caches limpos")
            elif cmd == "seed":
                rng = random.Random(int(args[0]))
                print(f"semente = {args[0]}")
            elif cmd == "load":
                new = load(args[0])
                if new:
                    net, path, last = new, args[0], None
            elif cmd == "gui":
                from p2psim.gui import run_gui
                run_gui(path, net)
            else:
                print(f"comando desconhecido: {cmd} (digite 'help')")
        except (ValueError, IndexError) as exc:
            print(f"Erro: {exc}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Busca em redes P2P não estruturadas",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("config", nargs="?", help="arquivo de configuração (.txt, .json, .yaml)")
    ap.add_argument("--search", nargs=2, metavar=("NODE_ID", "RESOURCE_ID"), help="executa uma busca e sai")
    ap.add_argument("--compare", nargs=2, metavar=("NODE_ID", "RESOURCE_ID"), help="compara os 4 algoritmos e sai")
    ap.add_argument("--ttl", type=int, default=5)
    ap.add_argument("--algo", choices=ALGORITHMS, default="flooding")
    ap.add_argument("--seed", type=int, default=None, help="semente para o passeio aleatório")
    ap.add_argument("--trace", action="store_true", help="exibe todas as mensagens trocadas")
    ap.add_argument("--gui", action="store_true", help="abre a interface gráfica")
    ap.add_argument("--generate", nargs=2, metavar=("TOPOLOGIA", "N"),
                    help=f"gera uma configuração válida ({', '.join(TOPOLOGIES)})")
    ap.add_argument("--out", help="arquivo de saída para --generate")
    a = ap.parse_args()

    if a.generate:
        cfg = generate(a.generate[0], int(a.generate[1]), seed=a.seed or 0)
        out = a.out or f"configs/{a.generate[0]}_{a.generate[1]}.txt"
        write_text_config(cfg, out)
        print(f"configuração gerada em {out}")
        return 0
    if a.gui and not a.config:
        from p2psim.gui import run_gui
        run_gui(None, None)
        return 0
    if not a.config:
        ap.print_help()
        return 1

    net = load(a.config)
    if net is None:
        if a.gui:
            from p2psim.gui import run_gui
            run_gui(a.config, None)
        return 2
    if a.gui:
        from p2psim.gui import run_gui
        run_gui(a.config, net)
        return 0
    if a.search:
        res = search(net, a.search[0], a.search[1], a.ttl, a.algo, random.Random(a.seed))
        print(res.report())
        if a.trace:
            print_trace(res)
        return 0
    if a.compare:
        run_compare(net, a.compare[0], a.compare[1], a.ttl, a.seed)
        return 0
    repl(net, a.config)
    return 0


if __name__ == "__main__":
    sys.exit(main())
