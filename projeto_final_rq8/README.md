# Projeto final CAP-422 · RQ8: as explicações SHAP/LIME recuperam a física de uma rede de mapas acoplados?

Pedro de Moraes Machado · CAP-422 Física Matemática (INPE) · prof. Reinaldo Rosa · **piloto, resultados preliminares e reprodutíveis**.

Página interativa: [`docs/rq8/index.html`](../docs/rq8/index.html) (simulador ao vivo, mapa de resultados, parábola do SHAP).

## A pergunta

RQ8 do Rationale: *Do the explanations produced by XAI agree with the underlying physics?* Para ter gabarito, usamos um sistema cuja equação é conhecida: o CML 2D de Kaneko (Tópico 3),

u[i,j](t+1) = (1−ε) f(u[i,j](t)) + ε/4 · Σ f(u[vizinhos](t)),  f(u) = ρ u (1−u),  contorno periódico, 64×64.

O modelo prevê u(t+1) no sítio central a partir de 18 variáveis (janela 3×3 em t e em t−1). Só 5 são causais (centro e cruz em t). Como a equação é aditiva e separável, o SHAP intervencional exato é φ*ₖ = gₖ(xₖ) − E[gₖ] (o **oráculo**), e dá para comparar o SHAP do modelo treinado com a verdade física.

## Resultados (3 sementes no piloto, 5 na réplica)

- **Demonstrado.** Com R² > 0,999 e ρ ≥ 3,8, 89–98% da relevância SHAP cai no conjunto causal (acaso: 28%). A atribuição ao sítio central segue a parábola do mapa logístico (correlação 0,996–0,998). Os controles nulos (ε = 0 e alvo embaralhado) se comportam como esperado.
- **Sugerido.** O SHAP subestima o acoplamento (razão centro/vizinho 1,1–2,6× acima da física para ρ ≥ 3,8; até 5,9× em ρ = 3,6). Em ρ = 3,6 (caos de duas bandas) a explicação muda de semente para semente, embora o R² continue ≈ 1. MLP e classificação de extremos põem 20–38% da relevância nas iscas de t−1.
- **Réplica com 5 sementes** (`replicacao_5sementes/`): mesma conclusão. Para ρ ≥ 3,8 as médias por célula ficam em 0,885–0,982; em ρ = 3,6 com ε ≥ 0,1 a RMA vai de 0,44 a 0,96 conforme a semente.
- **Redundância das iscas (exploratório, `analise_redundancia.py`).** Inconclusivo: só com as iscas o XGBoost prevê o alvo com R² ≥ 0,995 em todos os casos, então essa medida satura. A razão de erro iscas/causais tem Spearman −0,45 com a relevância em t−1 (n = 80), o que é fraco para afirmar causa.
- **Limitações.** Poucas sementes, hiperparâmetros fixos, LIME implementado à mão (o pacote `lime` não instalou), regimes identificados por inspeção visual, oráculo exato só para modelos aditivos.
- **Fica aberto.** Lyapunov da rede inteira × RMA, SHAP condicional, varredura de ρ na janela de duas bandas, atraso τ e Ginzburg–Landau, dados reais (Dst, equação de Burton).

## Estrutura

| Caminho | O que é |
|---|---|
| `../cap422/cml.py` | CML, Lyapunov, ponto fixo, mapeamento de Kaneko, modos de Fourier |
| `../cap422/xai_cml.py` | dados 18 variáveis, oráculo, Jacobiano, métricas, XGBoost/MLP/LIME/extremos |
| `../cap422/plots_cml.py` | Figuras 0 a 7 |
| `../tests/test_cml_xai.py` | testes: Lyapunov = ln 2, estabilidade, lema do oráculo por força bruta, vazamento temporal |
| `run_experimento.py` | reproduz tudo (`--seeds 5` para a réplica) |
| `analise_redundancia.py` | extensão exploratória |
| `rq8_cml_shap.ipynb` | notebook fino já executado |
| `resultados/`, `figuras/` | CSV e PNG (300 dpi) do piloto; `replicacao_5sementes/resultados/` a réplica |
| `web/` | `template.html` + `build_web.py` geram a página (todos os números vêm dos CSV) |

## Como rodar

```bash
pip install -r requirements.txt
pytest                                                     # 35 testes
python projeto_final_rq8/run_experimento.py                # ~2 min em 2 núcleos
python projeto_final_rq8/web/build_web.py                  # regenera a página
```

As tabelas do piloto saíram **idênticas bit a bit** às geradas antes do refatoramento (grade, controles, MLP, LIME e extremos).
