# Resultados dos testes comparativos

Redes com 100 nós, 3 recursos por nó, cada recurso replicado em 2 nós; 600 buscas por configuração (origem aleatória, popularidade Zipf s=0,8). Buscas informadas: cache vazio no início da sequência e aquecido ao longo dela.

## Topologias

| Topologia | Resumo |
|---|---|
| Aleatória | 100 nós, 160 arestas, grau min/méd/máx = 2/3.20/5, 150 recursos distintos, diâmetro = 8 |
| Anel | 100 nós, 100 arestas, grau min/méd/máx = 2/2.00/2, 150 recursos distintos, diâmetro = 50 |
| Mundo pequeno | 100 nós, 200 arestas, grau min/méd/máx = 2/4.00/6, 150 recursos distintos, diâmetro = 8 |
| Livre de escala | 100 nós, 197 arestas, grau min/méd/máx = 2/3.94/22, 150 recursos distintos, diâmetro = 5 |
| Grade 2D | 100 nós, 180 arestas, grau min/méd/máx = 2/3.60/4, 150 recursos distintos, diâmetro = 18 |

## Mensagens médias por busca / taxa de sucesso — TTL = 4

| Topologia | flooding | informed_flooding | random_walk | informed_random_walk |
|---|---|---|---|---|
| Aleatória | 69.1 msgs / 77% | 43.8 msgs / 92% | 4.0 msgs / 10% | 3.9 msgs / 16% |
| Anel | 8.0 msgs / 20% | 7.6 msgs / 24% | 4.0 msgs / 10% | 4.0 msgs / 12% |
| Mundo pequeno | 81.9 msgs / 80% | 53.5 msgs / 92% | 4.0 msgs / 10% | 3.9 msgs / 15% |
| Livre de escala | 225.9 msgs / 100% | 99.3 msgs / 100% | 4.0 msgs / 12% | 3.8 msgs / 24% |
| Grade 2D | 50.5 msgs / 53% | 38.8 msgs / 72% | 4.0 msgs / 10% | 3.9 msgs / 13% |

## Mensagens médias por busca / taxa de sucesso — TTL = 10

| Topologia | flooding | informed_flooding | random_walk | informed_random_walk |
|---|---|---|---|---|
| Aleatória | 183.2 msgs / 100% | 84.0 msgs / 100% | 10.1 msgs / 19% | 8.6 msgs / 42% |
| Anel | 19.0 msgs / 40% | 16.0 msgs / 51% | 9.8 msgs / 20% | 9.1 msgs / 29% |
| Mundo pequeno | 227.3 msgs / 100% | 108.8 msgs / 100% | 9.8 msgs / 18% | 8.5 msgs / 37% |
| Livre de escala | 254.2 msgs / 100% | 109.0 msgs / 100% | 9.8 msgs / 22% | 7.5 msgs / 54% |
| Grade 2D | 151.7 msgs / 98% | 75.7 msgs / 99% | 9.8 msgs / 19% | 8.8 msgs / 34% |

## Nós envolvidos por busca (média) — TTL = 10

| Topologia | flooding | informed_flooding | random_walk | informed_random_walk |
|---|---|---|---|---|
| Aleatória | 86.9 | 44.8 | 9.9 | 8.0 |
| Anel | 18.0 | 15.3 | 9.9 | 9.1 |
| Mundo pequeno | 83.3 | 43.4 | 8.7 | 7.5 |
| Livre de escala | 92.0 | 46.4 | 9.4 | 6.9 |
| Grade 2D | 63.7 | 33.5 | 9.0 | 7.9 |

## Escalabilidade (rede aleatória; flooding TTL 6, random walk TTL 50)

| Nós | flooding | informed_flooding | random_walk | informed_random_walk |
|---|---|---|---|---|
| 25 | 35.4 / 100% | 8.3 / 100% | 14.7 / 100% | 2.9 / 100% |
| 50 | 80.9 / 100% | 26.5 / 100% | 28.8 / 85% | 8.0 / 98% |
| 100 | 165.4 / 100% | 78.1 / 100% | 39.2 / 62% | 18.6 / 88% |
| 200 | 275.6 / 99% | 168.7 / 100% | 47.1 / 38% | 29.0 / 71% |
| 400 | 384.8 / 88% | 301.3 / 93% | 47.2 / 24% | 41.6 / 41% |

## Efeito do cache (rede aleatória; 600 buscas)

| Algoritmo | msgs média (1ª metade) | msgs média (2ª metade) | respostas via cache |
|---|---|---|---|
| flooding | 160.2 | 162.3 | 0% |
| informed_flooding | 96.5 | 56.3 | 68% |
| random_walk | 39.4 | 39.0 | 0% |
| informed_random_walk | 23.9 | 13.1 | 61% |

## Busca por recurso inexistente (custo de uma busca sem sucesso)

| Topologia | TTL | flooding | random_walk |
|---|---|---|---|
| Aleatória | 2 | 11.3 | 2.0 |
| Aleatória | 4 | 72.4 | 4.0 |
| Aleatória | 6 | 192.2 | 6.0 |
| Aleatória | 10 | 221.0 | 10.0 |
| Anel | 2 | 4.0 | 2.0 |
| Anel | 4 | 8.0 | 4.0 |
| Anel | 6 | 12.0 | 6.0 |
| Anel | 10 | 20.0 | 10.0 |
| Mundo pequeno | 2 | 16.6 | 2.0 |
| Mundo pequeno | 4 | 86.4 | 4.0 |
| Mundo pequeno | 6 | 234.9 | 6.0 |
| Mundo pequeno | 10 | 301.0 | 10.0 |
| Livre de escala | 2 | 29.3 | 2.0 |
| Livre de escala | 4 | 251.2 | 4.0 |
| Livre de escala | 6 | 295.0 | 6.0 |
| Livre de escala | 10 | 295.0 | 10.0 |
| Grade 2D | 2 | 13.3 | 2.0 |
| Grade 2D | 4 | 54.2 | 4.0 |
| Grade 2D | 6 | 110.6 | 6.0 |
| Grade 2D | 10 | 214.8 | 10.0 |
