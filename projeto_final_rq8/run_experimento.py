"""Reproduz o experimento completo do projeto final (RQ8) e salva tabelas e figuras.

Uso (a partir da raiz do repositório):
    python projeto_final_rq8/run_experimento.py            # 3 sementes, como no piloto (~3 min em 2 núcleos)
    python projeto_final_rq8/run_experimento.py --seeds 5  # 5 sementes

Saídas em projeto_final_rq8/resultados/ (CSV, JSON) e projeto_final_rq8/figuras/ (PNG a 300 dpi).
"""
import argparse
import json
import os
import sys
import time
import warnings

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from cap422 import plots_cml as P
from cap422 import xai_cml as X
from cap422.cml import lyapunov_logistic, kaneko_a, rho_from_kaneko_a

warnings.filterwarnings("ignore")

RHOS = [3.6, 3.8, 3.9, 4.0]
EPSS = [0.05, 0.1, 0.3, 0.4]
REF = (3.9, 0.3)
HERE = os.path.dirname(os.path.abspath(__file__))
METRICS = ["R2_teste", "RMSE_teste", "RMA", "pointing", "pearson_vs_oraculo", "spearman_vs_oraculo",
           "erro_rel_vs_oraculo", "razao_c/v_SHAP", "razao_c/v_fisica", "frac_cantos", "frac_t-1", "d2"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--jobs", type=int, default=-1)
    ap.add_argument("--out", default=HERE)
    a = ap.parse_args()
    SEEDS = list(range(a.seeds))
    figdir, resdir = os.path.join(a.out, "figuras"), os.path.join(a.out, "resultados")
    os.makedirs(figdir, exist_ok=True); os.makedirs(resdir, exist_ok=True)
    P.set_style()
    T0 = time.time()
    par = lambda f, jobs: Parallel(n_jobs=a.jobs)(delayed(f)(*j) for j in jobs)

    # regimes e Lyapunov
    lam = {r: lyapunov_logistic(r) for r in RHOS}
    pd.DataFrame({"rho": RHOS, "a_Kaneko=(rho^2-2rho)/4": [kaneko_a(r) for r in RHOS],
                  "lambda_logistico": [lam[r] for r in RHOS],
                  "rho_de_a=1.71": rho_from_kaneko_a(1.71)}).to_csv(f"{resdir}/regimes_lyapunov.csv", index=False)

    # figuras 0 e 1
    stab = P.fig0_stability(f"{figdir}/fig0_estabilidade_linear.png", lam)
    stab.to_csv(f"{resdir}/estabilidade_linear.csv", index=False)
    print("estabilidade linear: maior diferença teoria x simulação =", round(stab.erro_abs.max(), 3))
    P.fig1_snapshots(f"{figdir}/fig1_cml_snapshots.png", RHOS, EPSS)

    # grade principal
    jobs = [(rho, eps, s) for rho in RHOS for eps in EPSS for s in SEEDS]
    res = pd.DataFrame(par(X.run_case, jobs))
    res.to_csv(f"{resdir}/resultados_grade.csv", index=False)
    agg = res.groupby(["rho", "eps"])[METRICS].agg(["mean", "std"])
    summary = pd.DataFrame(index=agg.index)
    for m in METRICS:
        summary[m] = [f"{x:.3f} ± {y:.3f}" for x, y in zip(agg[(m, "mean")], agg[(m, "std")])]
    summary["interpretável (R2>=0.9)"] = (agg[("R2_teste", "mean")] >= X.R2_MIN).map({True: "sim", False: "NÃO"})
    summary.to_csv(f"{resdir}/tabela_principal.csv")
    agg.columns = [f"{m}__{s}" for m, s in agg.columns]
    pd.DataFrame(agg).reset_index().to_csv(f"{resdir}/tabela_principal_numerica.csv", index=False)
    agg = res.groupby(["rho", "eps"])[METRICS].agg(["mean", "std"])

    # figuras 2 a 5
    ref = X.run_case(*REF, seed=0, keep=True)
    P.fig2_map3x3(f"{figdir}/fig2_mapa3x3_shap_vs_oraculo.png", ref, REF)
    P.fig3_fig4(f"{figdir}/fig3_concordancia_vs_eps.png", f"{figdir}/fig4_razao_centro_vizinho.png", agg, RHOS, EPSS)
    dep = Parallel(n_jobs=a.jobs)(delayed(X.run_case)(rho, REF[1], 0, keep=True) for rho in RHOS)
    corrs = P.fig5_parabola(f"{figdir}/fig5_dependencia_parabola.png", dep, RHOS, REF[1])

    # controles nulos
    null_jobs = [(rho, 0.0, s, False) for rho in RHOS for s in SEEDS] + [(REF[0], REF[1], s, True) for s in SEEDS]
    null = pd.DataFrame(par(X.run_case, null_jobs))
    null.to_csv(f"{resdir}/resultados_controles.csv", index=False)
    P.fig6_null(f"{figdir}/fig6_controle_nulo_eps0.png", res, null, RHOS)

    # MLP + LIME
    mlp_df = pd.DataFrame(par(X.run_mlp_case, [(*REF, s) for s in SEEDS]))
    lime_out = par(X.run_lime_xgb, [(*REF, s) for s in SEEDS])
    lime_df = pd.DataFrame([o[0] for o in lime_out])
    mlp_df.to_csv(f"{resdir}/resultados_mlp_lime.csv", index=False)
    lime_df.to_csv(f"{resdir}/resultados_lime_xgb.csv", index=False)
    Xl, C, J = lime_out[0][1]
    P.fig7_lime(f"{figdir}/fig7_lime_vs_jacobiano.png", Xl, C, J, REF)

    # eventos extremos
    ext = pd.DataFrame(par(X.run_extreme, [(rho, REF[1], s) for rho in RHOS for s in SEEDS]))
    ext.to_csv(f"{resdir}/resultados_extremos.csv", index=False)

    T = time.time() - T0
    json.dump({"tempo_total_s": T, "n_casos_grade": len(res), "seeds": SEEDS,
               "corr_parabola": {f"{k[0]}|{k[1]}": v for k, v in corrs.items()}},
              open(f"{resdir}/execucao.json", "w"), indent=1)
    print(f"pronto em {T:.1f} s; {len(res)} casos na grade")


if __name__ == "__main__":
    main()
