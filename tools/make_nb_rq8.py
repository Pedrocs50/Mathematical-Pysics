"""Gera projeto_final_rq8/rq8_cml_shap.ipynb (notebook fino que chama cap422/)."""
import nbformat as nbf
nb = nbf.v4.new_notebook(); C = nb.cells
md = lambda s: C.append(nbf.v4.new_markdown_cell(s)); code = lambda s: C.append(nbf.v4.new_code_cell(s))
md("# CAP-422 · Projeto final · RQ8\n## As explicações SHAP/LIME recuperam a física de uma rede de mapas acoplados?\n\nNotebook fino: a lógica está em `cap422/cml.py`, `cap422/xai_cml.py` e `cap422/plots_cml.py` (com testes em `tests/`). Para refazer tudo: `python projeto_final_rq8/run_experimento.py`.\n\n**Status:** piloto, resultados preliminares e reprodutíveis.")
code("# No Colab: !git clone https://github.com/Pedrocs50/mathematical-pysics && %cd mathematical-pysics && !pip install shap xgboost\nimport sys, os; sys.path.insert(0, os.path.abspath('..') if os.path.basename(os.getcwd())=='projeto_final_rq8' else '.')\nimport numpy as np, pandas as pd, matplotlib.pyplot as plt\nfrom cap422 import cml, xai_cml as X")
md("## 1. Sistema e matemática\n$u^{t+1}_{i,j}=(1-\\varepsilon)f(u^t_{i,j})+\\frac{\\varepsilon}{4}\\sum_{\\langle k,l\\rangle}f(u^t_{k,l}),\\quad f(u)=\\rho u(1-u)$. Estabilidade: ponto fixo $u^*=1-1/\\rho$, multiplicador $2-\\rho$; modos de Fourier $\\Lambda(\\mathbf k)=\\lambda+\\ln|\\mu(\\mathbf k)|$, $\\mu=1-\\varepsilon+\\frac{\\varepsilon}{2}(\\cos k_x+\\cos k_y)$.")
code("for r in (3.6, 3.8, 3.9, 4.0):\n    print(f'rho={r}: Lyapunov={cml.lyapunov_logistic(r):.4f}  a_Kaneko={cml.kaneko_a(r):.4f}')\nprint('ln 2 =', np.log(2).round(4), '| rho(a=1,71) =', cml.rho_from_kaneko_a(1.71))")
code("U = cml.simulate_cml(3.9, 0.3, seed=0)\nplt.imshow(U[-1], cmap='viridis', vmin=0, vmax=1); plt.title('CML 64x64, rho=3,9, eps=0,3'); plt.colorbar(); plt.show()")
md("## 2. Oráculo exato (lema de Shapley para modelos aditivos)\n$\\phi^*_k=g_k(x_k)-\\mathbb E[g_k]$. A soma dos $g_k$ reproduz a dinâmica com erro de máquina.")
code("X_, y, tt = X.build_dataset(U)\nprint('erro máx |sum g_k - u(t+1)| =', np.abs(X.oracle_g(X_, 3.9, 0.3).sum(1) - y).max())\nprint('conjunto causal:', [X.FEAT_NAMES[i] for i in X.CAUSAL], '| acaso =', round(X.CHANCE, 3))")
md("## 3. Um caso: XGBoost + TreeSHAP contra o oráculo")
code("r = X.run_case(3.9, 0.3, seed=0)\n{k: round(v, 4) for k, v in r.items() if isinstance(v, float)}")
md("## 4. Resultados completos (gerados por `run_experimento.py`)")
code("res = pd.read_csv('resultados/resultados_grade.csv')\nres.groupby(['rho','eps'])[['R2_teste','RMA','pointing','pearson_vs_oraculo','frac_t-1']].agg(['mean','std']).round(3)")
code("from IPython.display import Image, display\nfor f in ['fig3_concordancia_vs_eps','fig5_dependencia_parabola','fig4_razao_centro_vizinho']:\n    display(Image(f'figuras/{f}.png'))")
md("## 5. Demonstrado, sugerido, limitações, o que fica aberto\nVer `README.md` e `docs/rq8/index.html` (página interativa).")
nbf.write(nb, 'projeto_final_rq8/rq8_cml_shap.ipynb')
