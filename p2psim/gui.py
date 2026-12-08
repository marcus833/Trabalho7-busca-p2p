"""Interface gráfica (tkinter): desenho da rede P2P e animação das buscas."""
from __future__ import annotations

import math
import random
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .network import ConfigError, Network, natural_key
from .search import ALGORITHMS, search

COL = {
    "bg": "#f7f7f5", "edge": "#c9cdd3", "node": "#ffffff", "node_line": "#5b6470",
    "origin": "#f5b301", "visited": "#9cc9f5", "hit": "#2e9d57", "cache_hit": "#8e5cd9",
    "holder": "#2e9d57", "query": "#1f6fd1", "dup": "#e8743b", "response": "#2e9d57",
    "text": "#1d2228", "path": "#2e9d57",
}


def force_layout(net: Network, width: float, height: float, iters: int = 300, seed: int = 1):
    """Fruchterman–Reingold a partir de um layout circular."""
    nodes = net.nodes
    n = len(nodes)
    rng = random.Random(seed)
    pos = {v: [math.cos(2 * math.pi * i / n) + rng.uniform(-.01, .01),
               math.sin(2 * math.pi * i / n) + rng.uniform(-.01, .01)] for i, v in enumerate(nodes)}
    k = math.sqrt(4.0 / n)
    t = 0.2
    edges = net.edges
    for _ in range(iters):
        disp = {v: [0.0, 0.0] for v in nodes}
        for i, a in enumerate(nodes):
            pa = pos[a]
            for b in nodes[i + 1:]:
                pb = pos[b]
                dx, dy = pa[0] - pb[0], pa[1] - pb[1]
                d2 = dx * dx + dy * dy + 1e-9
                f = k * k / d2
                disp[a][0] += dx * f; disp[a][1] += dy * f
                disp[b][0] -= dx * f; disp[b][1] -= dy * f
        for a, b in edges:
            dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
            d = math.sqrt(dx * dx + dy * dy) + 1e-9
            f = d / k
            disp[a][0] -= dx * f; disp[a][1] -= dy * f
            disp[b][0] += dx * f; disp[b][1] += dy * f
        for v in nodes:
            dx, dy = disp[v]
            d = math.sqrt(dx * dx + dy * dy) + 1e-9
            step = min(d, t)
            pos[v][0] += dx / d * step
            pos[v][1] += dy / d * step
        t = max(0.005, t * 0.985)
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    mx, Mx, my, My = min(xs), max(xs), min(ys), max(ys)
    pad = 40
    sx = (width - 2 * pad) / ((Mx - mx) or 1)
    sy = (height - 2 * pad) / ((My - my) or 1)
    return {v: (pad + (p[0] - mx) * sx, pad + (p[1] - my) * sy) for v, p in pos.items()}


class App:
    def __init__(self, root: tk.Tk, path: str | None, net: Network | None):
        self.root = root
        self.path = path
        self.net: Network | None = None
        self.pos = {}
        self.anim_job = None
        self.rng = random.Random()
        root.title("Busca em Redes P2P não estruturadas")
        root.geometry("1280x800")
        root.configure(bg=COL["bg"])
        self._build_ui()
        if net is not None:
            self.set_network(net, path)
        elif path:
            self.open_file(path)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        top = ttk.Frame(self.root, padding=6)
        top.pack(side=tk.TOP, fill=tk.X)
        ttk.Button(top, text="Abrir configuração…", command=self.open_file).pack(side=tk.LEFT)
        ttk.Separator(top, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=8)
        ttk.Label(top, text="node_id").pack(side=tk.LEFT)
        self.node_var = tk.StringVar()
        self.node_cb = ttk.Combobox(top, textvariable=self.node_var, width=7)
        self.node_cb.pack(side=tk.LEFT, padx=(2, 8))
        ttk.Label(top, text="resource_id").pack(side=tk.LEFT)
        self.res_var = tk.StringVar()
        self.res_cb = ttk.Combobox(top, textvariable=self.res_var, width=7)
        self.res_cb.pack(side=tk.LEFT, padx=(2, 8))
        ttk.Label(top, text="ttl").pack(side=tk.LEFT)
        self.ttl_var = tk.IntVar(value=4)
        ttk.Spinbox(top, from_=0, to=200, textvariable=self.ttl_var, width=5).pack(side=tk.LEFT, padx=(2, 8))
        ttk.Label(top, text="algo").pack(side=tk.LEFT)
        self.algo_var = tk.StringVar(value=ALGORITHMS[0])
        ttk.Combobox(top, textvariable=self.algo_var, values=ALGORITHMS, state="readonly",
                     width=20).pack(side=tk.LEFT, padx=(2, 8))
        ttk.Button(top, text="▶ Buscar", command=self.run_search).pack(side=tk.LEFT)
        ttk.Button(top, text="Comparar os 4", command=self.run_compare).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="Limpar cache", command=self.clear_cache).pack(side=tk.LEFT, padx=4)
        ttk.Button(top, text="Reorganizar", command=self.relayout).pack(side=tk.LEFT, padx=4)
        ttk.Label(top, text="velocidade").pack(side=tk.LEFT, padx=(8, 2))
        self.speed = tk.DoubleVar(value=1.0)
        ttk.Scale(top, from_=0.25, to=4.0, variable=self.speed, length=110).pack(side=tk.LEFT)

        body = ttk.Frame(self.root)
        body.pack(fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(body, bg=COL["bg"], highlightthickness=0)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        side = ttk.Frame(body, padding=6, width=360)
        side.pack(side=tk.RIGHT, fill=tk.Y)
        side.pack_propagate(False)
        self.stats = tk.StringVar(value="")
        ttk.Label(side, textvariable=self.stats, font=("Segoe UI", 11, "bold"),
                  wraplength=340, justify=tk.LEFT).pack(anchor="w", pady=(0, 6))
        self._legend(side)
        self.log = tk.Text(side, wrap="word", font=("Consolas", 9), height=30, relief="flat")
        self.log.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self.tip = None
        self.canvas.bind("<Configure>", lambda e: self.relayout(keep=True))
        self.canvas.bind("<Motion>", self._hover)
        self.canvas.bind("<Button-1>", self._click)

    def _legend(self, parent):
        lg = tk.Canvas(parent, height=150, bg="white", highlightthickness=0)
        lg.pack(fill=tk.X)
        items = [
            ("circle", COL["origin"], "nó de origem"),
            ("ring", COL["holder"], "nó que possui o recurso"),
            ("circle", COL["visited"], "nó que recebeu a busca"),
            ("circle", COL["hit"], "nó que respondeu (recurso)"),
            ("circle", COL["cache_hit"], "nó que respondeu (cache)"),
            ("dot", COL["query"], "mensagem de busca"),
            ("dot", COL["dup"], "mensagem duplicada (descartada)"),
            ("dot", COL["response"], "mensagem de resposta"),
        ]
        for i, (kind, c, label) in enumerate(items):
            y = 10 + i * 17
            if kind == "circle":
                lg.create_oval(8, y - 6, 20, y + 6, fill=c, outline=COL["node_line"])
            elif kind == "ring":
                lg.create_oval(8, y - 6, 20, y + 6, fill="white", outline=c, width=3)
            else:
                lg.create_oval(10, y - 4, 18, y + 4, fill=c, outline="")
            lg.create_text(28, y, text=label, anchor="w", font=("Segoe UI", 9))

    # ------------------------------------------------------------------ dados
    def open_file(self, path: str | None = None):
        path = path or filedialog.askopenfilename(
            title="Arquivo de configuração",
            filetypes=[("Configuração", "*.txt *.json *.yaml *.yml"), ("Todos", "*.*")])
        if not path:
            return
        try:
            net = Network.from_file(path)
        except (ConfigError, OSError) as exc:
            errs = exc.errors if isinstance(exc, ConfigError) else [str(exc)]
            messagebox.showerror("Configuração inválida", f"{path}\n\n" + "\n".join("✗ " + e for e in errs))
            self._write(f"Configuração INVÁLIDA: {path}\n" + "\n".join("  ✗ " + e for e in errs) + "\n\n")
            return
        self.set_network(net, path)

    def set_network(self, net: Network, path: str | None):
        self.net, self.path = net, path
        self.node_cb["values"] = net.nodes
        self.res_cb["values"] = net.all_resources
        self.node_var.set(net.nodes[0])
        self.res_var.set(net.all_resources[-1])
        self.root.title(f"Busca em Redes P2P — {path or ''}")
        self.stats.set(f"Rede válida: {net.summary()}")
        self.log.delete("1.0", tk.END)
        self._write(f"Configuração válida: {path}\n✓ rede conectada\n✓ limites de vizinhos "
                    f"[{net.min_neighbors}, {net.max_neighbors}]\n✓ todos os nós têm recursos\n"
                    f"✓ sem auto-laços\n" + "".join(f"! {w}\n" for w in net.warnings) + "\n")
        self.pos = {}
        self.relayout()

    def relayout(self, keep: bool = False):
        if not self.net:
            return
        w = max(self.canvas.winfo_width(), 400)
        h = max(self.canvas.winfo_height(), 300)
        if keep and self.pos:
            self._layout_size = getattr(self, "_layout_size", (w, h))
            ow, oh = self._layout_size
            self.pos = {v: (x * w / ow, y * h / oh) for v, (x, y) in self.pos.items()}
        else:
            self.pos = force_layout(self.net, w, h, seed=self.rng.randrange(1000) if self.pos else 1)
        self._layout_size = (w, h)
        self.draw()

    # ------------------------------------------------------------------ desenho
    def draw(self, state: dict | None = None):
        c = self.canvas
        c.delete("all")
        if not self.net:
            c.create_text(20, 20, anchor="nw", text="Abra um arquivo de configuração.", font=("Segoe UI", 12))
            return
        state = state or {}
        n = len(self.net.nodes)
        self.r = r = max(7, min(20, int(260 / math.sqrt(n))))
        path_edges = state.get("path_edges", set())
        for a, b in self.net.edges:
            (x1, y1), (x2, y2) = self.pos[a], self.pos[b]
            on_path = frozenset((a, b)) in path_edges
            used = frozenset((a, b)) in state.get("used_edges", set())
            c.create_line(x1, y1, x2, y2, fill=COL["path"] if on_path else ("#8fa3bd" if used else COL["edge"]),
                          width=4 if on_path else (2 if used else 1.2))
        res = self.res_var.get().strip()
        fills = state.get("fills", {})
        for v in self.net.nodes:
            x, y = self.pos[v]
            holder = res in self.net.resources[v]
            fill = fills.get(v, COL["node"])
            c.create_oval(x - r, y - r, x + r, y + r, fill=fill,
                          outline=COL["holder"] if holder else COL["node_line"], width=4 if holder else 1.3,
                          tags=("node", v))
            if self.net.cache[v]:
                c.create_oval(x + r * .45, y - r * 1.05, x + r * 1.05, y - r * .45, fill=COL["cache_hit"], outline="")
            c.create_text(x, y, text=v, font=("Segoe UI", max(7, r // 2 + 2), "bold"), fill=COL["text"])

    def _hover(self, ev):
        if not self.net:
            return
        v = self._node_at(ev.x, ev.y)
        if self.tip:
            self.canvas.delete(self.tip)
            self.tip = None
        if v:
            cache = self.net.cache[v]
            txt = (f"{v}\nvizinhos: {', '.join(self.net.adj[v])}\n"
                   f"recursos: {', '.join(sorted(self.net.resources[v], key=natural_key))}"
                   + (f"\ncache: {', '.join(f'{k}→{o}' for k, o in sorted(cache.items()))}" if cache else ""))
            x = min(ev.x + 14, self.canvas.winfo_width() - 260)
            t = self.canvas.create_text(x + 6, ev.y + 6, text=txt, anchor="nw", font=("Segoe UI", 9))
            bb = self.canvas.bbox(t)
            bg = self.canvas.create_rectangle(bb[0] - 5, bb[1] - 4, bb[2] + 5, bb[3] + 4, fill="#fffbe6", outline="#c9b458")
            self.canvas.tag_raise(t, bg)
            self.tip = "tip"
            self.canvas.addtag_withtag("tip", t)
            self.canvas.addtag_withtag("tip", bg)

    def _node_at(self, x, y):
        for v, (nx, ny) in self.pos.items():
            if (nx - x) ** 2 + (ny - y) ** 2 <= self.r ** 2:
                return v
        return None

    def _click(self, ev):
        v = self._node_at(ev.x, ev.y)
        if v:
            self.node_var.set(v)
            self.draw({"fills": {v: COL["origin"]}})

    def _write(self, text):
        self.log.insert(tk.END, text)
        self.log.see(tk.END)

    # ------------------------------------------------------------------ busca
    def _params(self):
        if not self.net:
            messagebox.showinfo("Rede", "Abra um arquivo de configuração primeiro.")
            return None
        node, res = self.node_var.get().strip(), self.res_var.get().strip()
        if node not in self.net.adj:
            messagebox.showerror("Erro", f"nó desconhecido: {node}")
            return None
        try:
            ttl = int(self.ttl_var.get())
        except (tk.TclError, ValueError):
            messagebox.showerror("Erro", "TTL inválido")
            return None
        return node, res, ttl

    def run_search(self):
        p = self._params()
        if not p:
            return
        if self.anim_job:
            self.root.after_cancel(self.anim_job)
        node, res, ttl = p
        algo = self.algo_var.get()
        result = search(self.net, node, res, ttl, algo, self.rng)
        self._write(result.report() + "\n\n")
        self.animate(result)

    def run_compare(self):
        import copy
        p = self._params()
        if not p:
            return
        node, res, ttl = p
        seed = self.rng.randrange(1 << 30)
        self._write(f"Comparação: origem={node} recurso={res} ttl={ttl}\n"
                    f"{'algoritmo':<21}{'ok':>4}{'msgs':>6}{'nós':>5}\n")
        for algo in ALGORITHMS:
            r = search(copy.deepcopy(self.net), node, res, ttl, algo, random.Random(seed))
            self._write(f"{algo:<21}{'sim' if r.found else 'não':>4}{r.total_messages:>6}{r.nodes_involved:>5}\n")
        self._write("(cada algoritmo roda sobre uma cópia da rede, com o cache atual)\n\n")

    def clear_cache(self):
        if self.net:
            self.net.clear_cache()
            self._write("Caches de todos os nós foram limpos.\n\n")
            self.draw()

    # ------------------------------------------------------------------ animação
    def animate(self, result):
        steps = result.steps()
        fills = {result.origin: COL["origin"]}
        state = {"fills": fills, "used_edges": set(), "path_edges": set()}
        counters = {"msgs": 0, "nodes": {result.origin}}
        frames_per_step = 18
        self.draw(state)

        def finish():
            if result.found:
                responder = result.answered_by
                if responder != result.origin:
                    fills[responder] = COL["cache_hit"] if result.via_cache else COL["hit"]
                pe = result.response_path
                state["path_edges"] = {frozenset((a, b)) for a, b in zip(pe, pe[1:])}
            self.draw(state)
            status = "ENCONTRADO em " + result.owner if result.found else "NÃO ENCONTRADO"
            self.stats.set(f"[{result.algo}] {status}\nmensagens: {result.total_messages}   "
                           f"nós envolvidos: {result.nodes_involved}   rodadas: {result.rounds}")
            self.anim_job = None

        def run_step(i, frame):
            if i >= len(steps):
                finish()
                return
            msgs = steps[i]
            t = frame / frames_per_step
            self.canvas.delete("msg")
            for m in msgs:
                (x1, y1), (x2, y2) = self.pos[m.src], self.pos[m.dst]
                x, y = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
                color = COL["response"] if m.kind == "response" else (
                    COL["dup"] if m.duplicate and t > .6 else COL["query"])
                rr = max(4, self.r // 3)
                self.canvas.create_oval(x - rr, y - rr, x + rr, y + rr, fill=color, outline="white", tags="msg")
            if frame < frames_per_step:
                delay = int(30 / max(self.speed.get(), .1))
                self.anim_job = self.root.after(delay, run_step, i, frame + 1)
                return
            # fim da rodada: atualiza estado
            for m in msgs:
                counters["msgs"] += 1
                counters["nodes"].update((m.src, m.dst))
                state["used_edges"].add(frozenset((m.src, m.dst)))
                if m.kind == "query" and m.dst not in fills:
                    fills[m.dst] = COL["visited"]
                if m.kind == "response":
                    state["path_edges"].add(frozenset((m.src, m.dst)))
                if (m.kind == "query" and not m.duplicate and result.found
                        and m.dst == result.answered_by):
                    fills[m.dst] = COL["cache_hit"] if result.via_cache else COL["hit"]
            self.draw(state)
            self.stats.set(f"[{result.algo}] rodada {i + 1}/{len(steps)}\n"
                           f"mensagens: {counters['msgs']}   nós envolvidos: {len(counters['nodes'])}")
            delay = int(120 / max(self.speed.get(), .1))
            self.anim_job = self.root.after(delay, run_step, i + 1, 0)

        if not steps:
            finish()
        else:
            run_step(0, 0)


def run_gui(path: str | None, net: Network | None):
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    App(root, path, net)
    root.mainloop()
