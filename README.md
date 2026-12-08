# Trabalho 7 — Algoritmos de Busca em Sistemas P2P

Simulador de redes P2P não estruturadas com busca por **inundação**, **inundação informada**,
**passeio aleatório** e **passeio aleatório informado**.

Requer Python 3.10+. O núcleo e a interface gráfica (tkinter) não precisam de pacotes externos;
os gráficos do `benchmark.py` usam `matplotlib` (`pip install matplotlib`).

## Estrutura

| Arquivo | Conteúdo |
|---|---|
| `p2p_search.py` | Programa principal (CLI interativa, modo não interativo, GUI, gerador de topologias) |
| `p2psim/network.py` | Leitura do arquivo (.txt do enunciado, .json, .yaml) e as 4 validações |
| `p2psim/search.py` | Os 4 algoritmos e a contagem de mensagens |
| `p2psim/gui.py` | Desenho da rede e animação da busca |
| `p2psim/generators.py` | Topologias de teste: aleatória, anel, mundo pequeno, livre de escala, grade |
| `benchmark.py` | Testes comparativos → `results/` (CSV, PNG, `resumo.md`) |
| `configs/` | Exemplos válidos e inválidos |
| `slides/Trabalho7_Busca_P2P.pptx` | Apresentação |

## Uso

```bash
python p2p_search.py configs/exemplo.txt                    # modo interativo (digite help)
python p2p_search.py configs/exemplo.txt --search n1 r20 --ttl 4 --algo flooding --trace
python p2p_search.py configs/exemplo.txt --compare n1 r20 --ttl 6
python p2p_search.py configs/exemplo.txt --gui              # visualização + animação
python p2p_search.py configs/invalido_particionada.txt      # mostra os erros de validação
python p2p_search.py --generate scale_free 40 --seed 1 --out configs/sf40.txt
python benchmark.py                                         # ~15 s, regenera results/
```

Comandos do modo interativo: `search <nó> <recurso> <ttl> <algo>`, `compare <nó> <recurso> <ttl>`,
`trace`, `info`, `nodes`, `where <recurso>`, `cache [nó]`, `clearcache`, `seed <n>`, `load <arquivo>`, `gui`, `quit`.

## Formato do arquivo de configuração

```
num_nodes: 12
min_neighbors: 2
max_neighbors: 4
resources:
   n1: r1, r2, r3
   n2: r4, r5
edges:
   n1, n2
   n1, n3
```

Validações: rede não particionada, grau de cada nó dentro de `[min_neighbors, max_neighbors]`, nenhum
nó sem recursos e nenhum auto-laço. Também são verificados a coerência de `num_nodes` e as arestas
duplicadas (que geram um aviso). Todos os erros são listados de uma vez.

## Modelo de contagem

- A simulação é síncrona: cada mensagem atravessa uma aresta por rodada.
- TTL = número máximo de saltos. Com TTL 1, a busca alcança só os vizinhos da origem.
- **Total de mensagens** = mensagens de busca (incluindo as duplicadas, que são descartadas) +
  saltos da resposta, que volta pelo caminho reverso até a origem. No passeio aleatório, os ciclos
  do caminho são removidos antes da volta.
- A busca termina quando a resposta chega à origem, ou quando não há mais mensagens em trânsito.
- **Nós envolvidos** = nós que enviaram ou receberam ao menos uma mensagem, incluindo a origem.
- **Buscas informadas**: cada nó tem um cache `recurso → dono`. Todo nó por onde a resposta passa
  aprende a localização. Um nó com cache responde no lugar do dono. O cache persiste entre buscas
  (use `clearcache` para zerar).
