# RQ8 · Roteiro slide a slide (14 slides, cerca de 14 min + 5 de perguntas)

Arquivo da apresentação: `docs/rq8/apresentacao.html` (duplo clique, **F** = tela cheia, **setas** = navegar, **N** = notas na tela).
Abra antes da aula e deixe no slide 1. Funciona sem internet.

Frases em itálico são para falar quase como estão. O resto é o que não pode faltar.

| # | Slide | Tempo | Acumulado |
|---|---|---|---|
| 1 | Abertura + simulador | 1:15 | 1:15 |
| 2 | O sistema | 1:00 | 2:15 |
| 3 | Mapa isolado | 1:00 | 3:15 |
| 4 | Oráculo | 1:30 | 4:45 |
| 5 | Experimento (18 variáveis) | 0:45 | 5:30 |
| 6 | Metodologia 1 de 2 | 1:15 | 6:45 |
| 7 | Metodologia 2 de 2 (métricas e controles) | 1:15 | 8:00 |
| 8 | Mapa de resultados | 1:15 | 9:15 |
| 9 | Parábola | 1:15 | 10:30 |
| 10 | Viés do acoplamento | 0:45 | 11:15 |
| 11 | Onde falha | 1:30 | 12:45 |
| 12 | Demonstrado / Sugerido / Limitações / Aberto | 1:00 | 13:45 |
| 13 | Resposta ao curso | 1:00 | 14:45 |
| 14 | Perguntas | 5:00 | |

Se estiver passando de 15 min, corte primeiro o slide 3 (para 40 s) e o 10 (para 30 s).

---

## 1 · Abertura com o simulador (1:15)

- Apresente-se: nome, disciplina, professores.
- *"Eu treinei um modelo para prever essa rede caótica. Ele acerta quase tudo, R² acima de 0,999. A pergunta do meu projeto é: a explicação SHAP desse modelo aponta para as variáveis que a equação realmente usa?"*
- Mexa nos sliders por uns 15 s. Clique em ρ 3,6 e depois em ρ 4,0 e mostre o λ mudando. *"Isso que está na tela é o sistema que vamos explicar."*
- Diga que é a RQ8 do curso: *"Can Explainable AI Recover Physically Meaningful Relationships from a Computational Model?"*
- Se usar o mouse nos sliders, as setas continuam funcionando.

## 2 · O sistema (1:00)

- *"É o CML de Kaneko, do Tópico 3. Uma grade 64 por 64. Cada sítio passa por um mapa logístico e mistura o resultado com o dos 4 vizinhos."*
- ρ é o caos de cada sítio; ε é o quanto os sítios conversam.
- Contorno periódico: a grade é um toro (responde ao pedido sobre condições de contorno).
- Tabela à direita: os 4 valores de ρ. Em ρ = 4, λ = ln 2 = 0,693.
- Detalhe técnico: 500 passos de transiente descartados, 32 instantâneos guardados.

## 3 · Mapa isolado (1:00)

- *"Com ε = 0, cada sítio é um sistema de um grau de liberdade."*
- Ponto fixo u* = 1 − 1/ρ, multiplicador 2 − ρ. Estável para 1 < ρ < 3.
- Em ρ = 3 nasce o período 2; as duplicações se acumulam em 3,5699 e vem o caos. Aponte o diagrama de bifurcação e as 4 linhas tracejadas.
- ρ = 3,6 ainda é caos de duas bandas (se fundem em 3,6786).
- *"É o análogo discreto do poço de potencial do Tópico 2. Lá a estabilidade vem de V″ > 0; aqui, de |f′| < 1."*

## 4 · Oráculo (1:30)

- *"A parte central do trabalho. Como a equação é uma soma de termos e cada termo depende de uma variável só, o valor de Shapley exato tem fórmula fechada: o termo da variável menos a média dele."*
- Passo 1: o modelo é aditivo.
- Passo 2: variáveis ausentes vêm de um fundo.
- Passo 3: incluir a variável k em qualquer coalizão soma sempre o mesmo valor, então a média de Shapley é esse valor. Nas iscas é zero.
- *"Esse é o meu gabarito. Em dado real ele não existe."*
- Validação: conferi por força bruta (todas as coalizões, caso pequeno) e o oráculo reproduz a dinâmica com erro de 2×10⁻¹⁶.

## 5 · Experimento (0:45)

- *"O modelo vê 18 números: a janela 3 por 3 em t e em t−1. Prevê u no sítio central em t+1."*
- *"A equação só usa 5: o centro e a cruz de vizinhos em t. Os outros 13 são iscas."*
- *"Se a explicação olhasse ao acaso, poria 5/18, ou 28%, da relevância nas variáveis certas. Esse é o piso de comparação."*

## 6 · Metodologia 1 de 2 (1:15)

Percorra as 5 caixas da esquerda para a direita, uma frase cada:
1. Simular: CML 64×64, 500 passos de transiente.
2. Montar dados: 18 variáveis e o alvo; 122 880 linhas.
3. Dividir no tempo: *"treino no passado (t ≤ 20), teste no futuro (t ≥ 23), com folga de 2 passos para não vazar informação."* Aponte a barra azul e laranja.
4. Treinar: XGBoost, 200 árvores, profundidade 6. 40 000 linhas de treino.
5. Explicar e comparar: TreeSHAP intervencional contra o oráculo; fundo de 50 linhas, 300 pontos explicados.

Feche com a regra: *"Só interpreto um modelo com R² de teste ≥ 0,9. Na prática todos passaram de 0,999."*
Grade: ρ × ε com 4 × 4 células, 3 sementes no piloto e 5 na réplica.

## 7 · Metodologia 2 de 2 (1:15)

- *"Medi a concordância em dois níveis: QUAIS variáveis importam e COMO importam."*
- RMA, a principal: fração da relevância nas 5 causais. Ideal 1, acaso 0,28.
- Pointing game: a variável mais importante é causal? Mesma escala.
- Pearson e erro relativo: o SHAP segue o valor exato? Relevância em t−1: quanto vai para as iscas do passado.
- Viés do acoplamento: razão centro/vizinho do SHAP dividida pela da física. 1 é perfeito.
- Controles (caixa de baixo): *"Com ε = 0 os vizinhos deixam de ser causais e o SHAP deveria zerá-los. Com o alvo embaralhado a RMA deveria cair para o acaso. Os dois funcionaram: vizinhos com no máximo 0,2% em ε = 0, e RMA entre 0,27 e 0,29 no embaralhado."*
- Também comparei com MLP, com LIME feito à mão e com um classificador de eventos extremos.

## 8 · Mapa de resultados (1:15)

- *"Cada célula é um par (ρ, ε), média das sementes."*
- *"Para ρ ≥ 3,8, entre 89% e 98% da relevância cai nas 5 causais, contra 28% do acaso. O pointing game fica entre 95% e 100%."*
- Troque a métrica (pointing game, Pearson) e alterne 3 e 5 sementes para mostrar que a réplica confirma.
- Termine clicando em ρ = 3,6 / ε = 0,1: *"Olhem a RMA por semente: 0,44, 0,96 e 0,88. Já volto nisso."*

## 9 · Parábola (1:15)

- *"Cada ponto laranja é a contribuição SHAP do sítio central para um ponto de teste, contra o valor de u. A linha preta é a parábola do oráculo."*
- *"Os pontos desenham a parábola, com correlação 0,997. O modelo nunca viu a equação, só pares de entrada e saída."*
- Clique nos botões de ρ para mostrar que vale em todos (0,996 a 0,998).
- Troque para "vizinho": *"a curva existe, mas achatada. Isso é o próximo slide."*

## 10 · Viés do acoplamento (0:45)

- *"A física diz que o centro pesa cerca de 4(1−ε)/ε vezes mais que um vizinho. O SHAP dá um valor maior: subestima o acoplamento."*
- Caso de referência (ρ = 3,9, ε = 0,3): física 9,5, SHAP 20,4.
- Barras: para ρ ≥ 3,8 fica de 1,1 a 2,6 vezes acima; em ρ = 3,6, até 5,9.
- **Diga explicitamente:** *"Isto é sugerido, não demonstrado. A hipótese de que as árvores aproximam mal termos pequenos não foi testada."*

## 11 · Onde falha (1:30) — o slide mais importante

- *"Cada ponto é um modelo com uma semente. Para ρ ≥ 3,8 eles ficam colados no alto."*
- *"Em ρ = 3,6, caos de duas bandas, a RMA vai de 0,44 a 0,96, com R² acima de 0,9998. Dois modelos igualmente bons dão duas explicações diferentes."*
- *"Não sei a causa. Testei se era redundância das iscas e deu inconclusivo: o modelo só com as iscas já prediz com R² ≥ 0,995, então a medida satura."*
- Uma frase sobre os outros modelos: *"O MLP e o classificador de extremos também põem de 20% a 38% da relevância nas iscas do passado, mesmo com AUC perto de 1. O LIME, por sua vez, recupera a derivada local, com correlação em torno de 0,99."*

## 12 · Demonstrado / Sugerido / Limitações / Aberto (1:00)

- *"O curso pede para separar quatro coisas."*
- **Demonstrado** (só esta coluna usa essa palavra): RMA alta para ρ ≥ 3,8, parábola recuperada, LIME recupera a derivada, controles nulos.
- **Sugerido**: viés do acoplamento; instabilidade em ρ = 3,6; MLP e extremos.
- **Limitações**: poucas sementes (3 e 5), hiperparâmetros fixos, LIME feito à mão, regimes classificados por inspeção, oráculo só para modelos aditivos.
- **Aberto**: Lyapunov da rede inteira contra a RMA, SHAP condicional, onde exatamente começa a falha, dados reais.

## 13 · Resposta ao curso (1:00)

- *"A pergunta que o curso faz é: o que aprendemos do problema físico pela sua estrutura matemática, e o que a computação acrescenta?"*
- Matemática: uma soma de termos separáveis (o oráculo exato) e a estabilidade do mapa, que diz o que esperar em cada regime.
- Computação: o SHAP recupera o conjunto causal e a parábola, mas subestima o acoplamento e falha em silêncio em ρ = 3,6 e no MLP.
- Frase final, devagar: **"Um R² alto não garante uma explicação física."**
- Ressalva: vale para este sistema aditivo e estas condições.

## 14 · Perguntas (5 min)

Fique neste slide. Ele resume 4 números e mostra como reproduzir (`run_experimento.py` e `pytest`).

### Perguntas prováveis

| Pergunta | Resposta curta |
|---|---|
| Por que ρ = 3,6 falha? | Não sei. Testei redundância das iscas e deu inconclusivo. Fica como questão aberta. |
| Só 3 sementes? | Foi o piloto. Por isso fiz a réplica com 5, e os resultados se mantêm. |
| Como validou o código? | Oráculo conferido por força bruta, λ = ln 2 testado, divisão temporal sem vazamento, testes automáticos. |
| Funciona em dado real? | Não sei. Sem oráculo não há como medir. É o próximo passo (Dst, equação de Burton). |
| Por que o SHAP subestima o acoplamento? | Hipótese: termos pequenos (ε/4) são difíceis para árvores. Não testei. |
| E a estabilidade da rede inteira? | Os modos de Fourier dão Λ(k) = λ + ln\|μ(k)\|, com μ(k) = 1 − ε + (ε/2)(cos kx + cos ky). Conferi numericamente em 20 modos (diferença máxima de 0,019). Não relacionei isso à RMA: é uma questão aberta. |
| Usou IA? | Sim, para código e texto; conferi o oráculo por força bruta e os números vêm dos CSV. |

## Números para ter na ponta da língua

- Acaso: 5/18 = 28%.
- ρ ≥ 3,8: RMA 0,89 a 0,98; pointing game 0,95 a 1,0; Pearson 0,94 a 1,0; R² acima de 0,999.
- Parábola: correlação 0,996 a 0,998.
- Viés: 1,1 a 2,6 vezes (ρ ≥ 3,8), até 5,9 em ρ = 3,6. Referência: 9,5 (física) contra 20,4 (SHAP).
- ρ = 3,6, réplica de 5 sementes, ε ≥ 0,1: RMA por semente de 0,44 a 0,96.
- MLP e extremos: 20% a 38% da relevância em t−1. XGBoost: cerca de 7%.
- Lyapunov: 0,184 · 0,431 · 0,495 · 0,693 (= ln 2).
