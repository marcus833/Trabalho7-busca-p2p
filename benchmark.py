#!/usr/bin/env python3
"""Testes comparativos dos algoritmos de busca em diferentes topologias P2P.

Gera em results/:
  resultados_ttl.csv, resultados_tamanho.csv, resultados_cache.csv, resumo.md
  e gráficos PNG.

Uso: python benchmark.py [--nodes 100] [--queries 300] [--seed 42]
"""
from __future__ import annotations

import argparse
import csv
import os
import random
import statistics
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from p2psim.generators import generate  # noqa: E402
from p2psim.network import Network, write_text_config  # noqa: E402
from p2psim.search import ALGORITHMS, search  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

OUT = "results"
TOPOS = {"random": "Aleatória", "ring": "Anel", "small_world": "Mundo pequeno",
         "scale_free": "Livre de escala", "grid": "Grade 2D"}
TTLS = [1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 50]
COLORS = {"flooding": "#257de0", "informed_flooding": "#f47230",
          "random_walk": "#00b894", "informed_random_walk": "#f2a600"}
MARKERS = {"flooding": "o", "informed_flooding": "s", "random_walk": "^", "informed_random_walk": "D"}
STYLE = {"flooding": "-", "informed_flooding": "--", "random_walk": "-", "informed_random_walk": "--"}
INK, INK2, GRID = "#1d2228", "#5b6470", "#e6e8eb"


def query_workload(net: Network, q: int, rng: random.Random, zipf_s: float = 0.8):
    """Sequência de buscas (origem aleatória; popularidade dos recursos ~ Zipf)."""
    res = net.all_resources[:]
    rng.shuffle(res)
    weights = [1 / (i + 1) ** zipf_s for i in range(len(res))]
    origins = net.nodes
    return [(rng.choice(origins), rng.choices(res, weights)[0]) for _ in range(q)]


def run_sequence(net, workload, ttl, algo, seed):
    """Executa a sequência inteira; o cache começa vazio e vai sendo aquecido."""
    net.clear_cache()
    rng = random.Random(seed)
    out = [search(net, o, r, ttl, algo, rng) for o, r in workload]
    net.clear_cache()
    return out


def agg(results):
    ok = [r for r in results if r.found]
    return {
        "msgs": statistics.mean(r.total_messages for r in results),
        "nodes": statistics.mean(r.nodes_involved for r in results),
        "success": 100 * len(ok) / len(results),
        "msgs_per_hit": (sum(r.total_messages for r in results) / len(ok)) if ok else float("nan"),
        "cache_hits": 100 * sum(r.via_cache for r in ok) / len(results),
    }


def style_ax(ax, title, xlabel, ylabel):
    ax.set_title(title, fontsize=11, color=INK, loc="left", fontweight="bold")
    ax.set_xlabel(xlabel, color=INK2, fontsize=9)
    ax.set_ylabel(ylabel, color=INK2, fontsize=9)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#b8bec6")
    ax.tick_params(colors=INK2, labelsize=8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nodes", type=int, default=100)
    ap.add_argument("--queries", type=int, default=600)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(OUT, "topologias"), exist_ok=True)

    # ------------------------------------------------------------ Exp. 1: TTL x topologia
    nets, rows = {}, []
    for topo in TOPOS:
        cfg = generate(topo, a.nodes, seed=a.seed)
        write_text_config(cfg, os.path.join(OUT, "topologias", f"{topo}_{a.nodes}.txt"))
        net = Network.from_config(cfg)
        nets[topo] = net
        wl = query_workload(net, a.queries, random.Random(a.seed))
        print(f"{TOPOS[topo]:<16} {net.summary()}")
        for ttl in TTLS:
            for algo in ALGORITHMS:
                m = agg(run_sequence(net, wl, ttl, algo, a.seed))
                rows.append({"topologia": topo, "ttl": ttl, "algoritmo": algo, **m})
    with open(os.path.join(OUT, "resultados_ttl.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    def get(topo, ttl, algo, key):
        return next(r[key] for r in rows if r["topologia"] == topo and r["ttl"] == ttl and r["algoritmo"] == algo)

    for key, ylabel, fname, logy in [
        ("msgs", "mensagens por busca (média, escala log)", "msgs_vs_ttl.png", True),
        ("success", "taxa de sucesso (%)", "sucesso_vs_ttl.png", False),
    ]:
        fig, axes = plt.subplots(2, 3, figsize=(13, 7.4))
        for ax, topo in zip(axes.flat, TOPOS):
            for algo in ALGORITHMS:
                ax.plot(TTLS, [get(topo, t, algo, key) for t in TTLS], STYLE[algo], color=COLORS[algo],
                        marker=MARKERS[algo], markersize=5, linewidth=2, label=algo)
            ax.set_xscale("log")
            ax.set_xticks(TTLS)
            ax.set_xticklabels([str(t) for t in TTLS])
            if logy:
                ax.set_yscale("log")
            else:
                ax.set_ylim(-3, 103)
            style_ax(ax, f"{TOPOS[topo]}  (diâm. {nets[topo].diameter()})", "TTL", ylabel)
        axes.flat[-1].axis("off")
        h, l = axes.flat[0].get_legend_handles_labels()
        axes.flat[-1].legend(h, l, loc="center", frameon=False, fontsize=11, title="algoritmo")
        fig.suptitle(f"{'Mensagens trocadas' if key == 'msgs' else 'Taxa de sucesso'} × TTL "
                     f"— {a.nodes} nós, {a.queries} buscas por ponto", x=0.01, ha="left",
                     fontsize=13, color=INK, fontweight="bold")
        fig.tight_layout()
        fig.savefig(os.path.join(OUT, fname), dpi=150)
        plt.close(fig)

    # custo x sucesso (curva de eficiência)
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.4))
    for ax, topo in zip(axes.flat, TOPOS):
        for algo in ALGORITHMS:
            ax.plot([get(topo, t, algo, "msgs") for t in TTLS], [get(topo, t, algo, "success") for t in TTLS],
                    STYLE[algo], color=COLORS[algo], marker=MARKERS[algo], markersize=5, linewidth=2, label=algo)
        ax.set_xscale("log")
        ax.set_ylim(-3, 103)
        style_ax(ax, TOPOS[topo], "mensagens por busca (log)", "taxa de sucesso (%)")
    axes.flat[-1].axis("off")
    h, l = axes.flat[0].get_legend_handles_labels()
    axes.flat[-1].legend(h, l, loc="center", frameon=False, fontsize=11, title="algoritmo\n(cada ponto = um TTL)")
    fig.suptitle("Eficiência: sucesso obtido × mensagens gastas (mais para cima e para a esquerda = melhor)",
                 x=0.01, ha="left", fontsize=13, color=INK, fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "eficiencia.png"), dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------ Exp. 2: aquecimento do cache
    topo, ttl = "random", 6
    net = nets[topo]
    wl = query_workload(net, a.queries, random.Random(a.seed + 1))
    curves, cache_rows = {}, []
    for algo in ALGORITHMS:
        ttl_a = ttl if algo.endswith("flooding") else 50
        res = run_sequence(net, wl, ttl_a, algo, a.seed)
        curves[algo] = [r.total_messages for r in res]
        for i, r in enumerate(res):
            cache_rows.append({"algoritmo": algo, "ttl": ttl_a, "busca": i + 1, "mensagens": r.total_messages,
                               "achou": int(r.found), "via_cache": int(r.via_cache)})
    with open(os.path.join(OUT, "resultados_cache.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cache_rows[0].keys())
        w.writeheader()
        w.writerows(cache_rows)
    fig, ax = plt.subplots(figsize=(11, 4.8))
    block = 50
    for algo, ys in curves.items():
        xs = list(range(block, len(ys) + 1, block))
        bm = [statistics.mean(ys[x - block:x]) for x in xs]
        ax.plot(xs, bm, STYLE[algo], color=COLORS[algo], marker=MARKERS[algo], markersize=7, linewidth=2,
                label=f"{algo} (TTL {ttl if algo.endswith('flooding') else 50})")
        ax.annotate(f"{bm[-1]:.0f}", (xs[-1], bm[-1]), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9, color=INK)
    ax.set_xticks(list(range(block, a.queries + 1, block)))
    ax.set_xticklabels([f"{x - block + 1}–{x}" for x in range(block, a.queries + 1, block)])
    ax.set_xlim(block - 15, a.queries + 25)
    ax.set_ylim(0, None)
    style_ax(ax, f"Efeito do cache — rede {TOPOS[topo].lower()}, {a.nodes} nós, {a.queries} buscas consecutivas",
             f"buscas (blocos de {block}, na ordem em que foram feitas)", "mensagens por busca (média do bloco)")
    ax.legend(frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=4)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "cache_aquecimento.png"), dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------ Exp. 3: tamanho da rede
    sizes = [25, 50, 100, 200, 400]
    size_rows = []
    for n in sizes:
        net = Network.from_config(generate("random", n, seed=a.seed))
        wl = query_workload(net, a.queries, random.Random(a.seed))
        for algo in ALGORITHMS:
            ttl_a = 6 if algo.endswith("flooding") else 50
            m = agg(run_sequence(net, wl, ttl_a, algo, a.seed))
            size_rows.append({"nos": n, "algoritmo": algo, "ttl": ttl_a, **m})
    with open(os.path.join(OUT, "resultados_tamanho.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=size_rows[0].keys())
        w.writeheader()
        w.writerows(size_rows)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
    for algo in ALGORITHMS:
        sr = [r for r in size_rows if r["algoritmo"] == algo]
        lbl = f"{algo} (TTL {sr[0]['ttl']})"
        axes[0].plot(sizes, [r["msgs"] for r in sr], STYLE[algo], color=COLORS[algo], marker=MARKERS[algo],
                     linewidth=2, label=lbl)
        axes[1].plot(sizes, [r["success"] for r in sr], STYLE[algo], color=COLORS[algo], marker=MARKERS[algo],
                     linewidth=2, label=lbl)
    for ax in axes:
        ax.set_xscale("log")
        ax.set_xticks(sizes)
        ax.set_xticklabels([str(s) for s in sizes])
    style_ax(axes[0], "Mensagens por busca × tamanho da rede", "nº de nós (rede aleatória)", "mensagens (média)")
    style_ax(axes[1], "Taxa de sucesso × tamanho da rede", "nº de nós (rede aleatória)", "sucesso (%)")
    axes[1].set_ylim(-3, 103)
    axes[0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "escalabilidade.png"), dpi=150)
    plt.close(fig)

    # ------------------------------------------------------------ Exp. 4: recurso inexistente
    miss_rows = []
    for topo, net in nets.items():
        for ttl in (2, 4, 6, 10):
            rng = random.Random(a.seed)
            fl = statistics.mean(search(net, o, "r_inexistente", ttl, "flooding").total_messages
                                 for o in net.nodes)
            rw = statistics.mean(search(net, o, "r_inexistente", ttl, "random_walk", rng).total_messages
                                 for o in net.nodes)
            miss_rows.append((topo, ttl, fl, rw))

    # ------------------------------------------------------------ resumo em Markdown
    lines = [f"# Resultados dos testes comparativos\n",
             f"Redes com {a.nodes} nós, 3 recursos por nó, cada recurso replicado em 2 nós; "
             f"{a.queries} buscas por configuração (origem aleatória, popularidade Zipf s=0,8). "
             "Buscas informadas: cache vazio no início da sequência e aquecido ao longo dela.\n"]
    lines.append("## Topologias\n\n| Topologia | Resumo |\n|---|---|")
    lines += [f"| {TOPOS[t]} | {n.summary()} |" for t, n in nets.items()]
    for ttl in (4, 10):
        lines.append(f"\n## Mensagens médias por busca / taxa de sucesso — TTL = {ttl}\n")
        lines.append("| Topologia | " + " | ".join(ALGORITHMS) + " |")
        lines.append("|---|" + "---|" * len(ALGORITHMS))
        for topo in TOPOS:
            cells = [f"{get(topo, ttl, al, 'msgs'):.1f} msgs / {get(topo, ttl, al, 'success'):.0f}%"
                     for al in ALGORITHMS]
            lines.append(f"| {TOPOS[topo]} | " + " | ".join(cells) + " |")
    lines.append("\n## Nós envolvidos por busca (média) — TTL = 10\n")
    lines.append("| Topologia | " + " | ".join(ALGORITHMS) + " |")
    lines.append("|---|" + "---|" * len(ALGORITHMS))
    for topo in TOPOS:
        lines.append(f"| {TOPOS[topo]} | " + " | ".join(f"{get(topo, 10, al, 'nodes'):.1f}" for al in ALGORITHMS) + " |")
    lines.append("\n## Escalabilidade (rede aleatória; flooding TTL 6, random walk TTL 50)\n")
    lines.append("| Nós | " + " | ".join(ALGORITHMS) + " |")
    lines.append("|---|" + "---|" * len(ALGORITHMS))
    for n in sizes:
        cells = [f"{r['msgs']:.1f} / {r['success']:.0f}%" for r in size_rows if r["nos"] == n]
        lines.append(f"| {n} | " + " | ".join(cells) + " |")
    lines.append(f"\n## Efeito do cache (rede aleatória; {a.queries} buscas)\n")
    lines.append("| Algoritmo | msgs média (1ª metade) | msgs média (2ª metade) | respostas via cache |")
    lines.append("|---|---|---|---|")
    half = a.queries // 2
    for algo, ys in curves.items():
        vc = sum(r["via_cache"] for r in cache_rows if r["algoritmo"] == algo)
        lines.append(f"| {algo} | {statistics.mean(ys[:half]):.1f} | {statistics.mean(ys[half:]):.1f} | "
                     f"{100 * vc / a.queries:.0f}% |")
    lines.append("\n## Busca por recurso inexistente (custo de uma busca sem sucesso)\n")
    lines.append("| Topologia | TTL | flooding | random_walk |\n|---|---|---|---|")
    lines += [f"| {TOPOS[t]} | {ttl} | {fl:.1f} | {rw:.1f} |" for t, ttl, fl, rw in miss_rows]
    with open(os.path.join(OUT, "resumo.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
