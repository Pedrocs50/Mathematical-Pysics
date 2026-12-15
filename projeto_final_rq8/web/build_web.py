"""Monta a página web do projeto (web/index.html) a partir dos resultados em CSV.

Uso: python projeto_final_rq8/web/build_web.py
Gera resultados/parabola_dados.json (se não existir) e injeta todos os números reais no template.html.
Nada na página é digitado à mão: as tabelas, os pontos SHAP e os desvios vêm dos arquivos de resultados.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
import numpy as np
import pandas as pd

RES = os.path.join(HERE, "..", "resultados")
RES5 = os.path.join(HERE, "..", "replicacao_5sementes", "resultados")
RHOS = [3.6, 3.8, 3.9, 4.0]
EPSS = [0.05, 0.1, 0.3, 0.4]
KEYS = ["R2_teste", "RMA", "pointing", "pearson_vs_oraculo", "erro_rel_vs_oraculo", "frac_t-1",
        "razao_c/v_SHAP", "razao_c/v_fisica"]


def parabola(path):
    if os.path.exists(path):
        return json.load(open(path))
    from cap422 import xai_cml as X
    out = {}
    for rho in RHOS:
        d = X.run_case(rho, 0.3, 0, keep=True)
        Xe, phi, bg = d["_X"], d["_phi"], d["_bg"]
        f = lambda u: rho * u * (1 - u)
        out[str(rho)] = {
            "centro": {"u": np.round(Xe[:, X.IDX_C], 4).tolist(), "phi": np.round(phi[:, X.IDX_C], 4).tolist(),
                       "coef": 0.7, "ef": float(f(bg[:, X.IDX_C]).mean())},
            "vizinho": {"u": np.round(Xe[:, X.IDX_V[0]], 4).tolist(), "phi": np.round(phi[:, X.IDX_V[0]], 4).tolist(),
                        "coef": 0.075, "ef": float(f(bg[:, X.IDX_V[0]]).mean())},
        }
    json.dump(out, open(path, "w"))
    return out


def grid(resdir):
    g = pd.read_csv(os.path.join(resdir, "resultados_grade.csv"))
    cells = {}
    for (rho, eps), d in g.groupby(["rho", "eps"]):
        cells[f"{rho}|{eps}"] = {k: {"m": float(d[k].mean()), "s": float(d[k].std()), "v": [float(x) for x in d[k]]} for k in KEYS}
    return {"n_seeds": int(g.seed.nunique()), "cells": cells}


def main():
    data = {"rhos": RHOS, "epss": EPSS}
    data["g3"] = grid(RES)
    if os.path.exists(os.path.join(RES5, "resultados_grade.csv")):
        data["g5"] = grid(RES5)
    data["parabola"] = parabola(os.path.join(RES, "parabola_dados.json"))
    lam = pd.read_csv(os.path.join(RES, "regimes_lyapunov.csv"))
    data["lyap"] = {str(r): float(v) for r, v in zip(lam.rho, lam.lambda_logistico)}
    st = pd.read_csv(os.path.join(RES, "estabilidade_linear.csv"))
    data["estab_max_dif"] = float(st.erro_abs.max())
    nul = pd.read_csv(os.path.join(RES, "resultados_controles.csv"))
    eps0 = nul[(nul.eps == 0) & (~nul.shuffled)].groupby("rho")["frac_vizinhos"].mean()
    comp = pd.read_csv(os.path.join(RES, "resultados_grade.csv"))
    comp = comp[comp.eps == 0.3].groupby("rho")["frac_vizinhos"].mean()
    shuf = nul[nul.shuffled]
    data["controles"] = {"eps0": {str(k): float(v) for k, v in eps0.items()},
                         "eps03": {str(k): float(v) for k, v in comp.items()},
                         "shuffle": {"R2": float(shuf.R2_teste.mean()), "RMA": float(shuf.RMA.mean()),
                                     "pointing": float(shuf.pointing.mean())}}
    mlp = pd.read_csv(os.path.join(RES, "resultados_mlp_lime.csv"))
    lx = pd.read_csv(os.path.join(RES, "resultados_lime_xgb.csv"))
    data["mlp"] = {k: float(mlp[k].mean()) for k in ["R2_teste", "RMA", "pointing", "pearson_vs_oraculo", "frac_t-1",
                                                      "LIME_RMA", "LIME_corr_coef_centro_vs_fprime", "LIME_sinal_centro_ok"]}
    data["limex"] = {k: float(lx[k].mean()) for k in ["LIME_RMA", "LIME_corr_coef_centro_vs_fprime", "LIME_sinal_centro_ok"]}
    ext = pd.read_csv(os.path.join(RES, "resultados_extremos.csv")).groupby("rho")[["AUC", "RMA", "pointing", "frac_t-1"]].mean()
    data["extremos"] = {str(k): {c: float(ext.loc[k, c]) for c in ext.columns} for k in ext.index}
    red = os.path.join(RES, "redundancia_iscas.csv")
    if os.path.exists(red):
        r = pd.read_csv(red)
        from scipy.stats import spearmanr
        data["redundancia"] = {"n": int(len(r)), "r2_iscas_min": float(r.R2_so_iscas.min()),
                               "spearman_razao_vs_frac_t1": float(spearmanr(r.razao_erro_iscas_causais, r["frac_t-1"])[0]),
                               "spearman_razao_vs_rma": float(spearmanr(r.razao_erro_iscas_causais, r.RMA)[0])}
    tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
    html = tpl.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
    open(os.path.join(HERE, "index.html"), "w", encoding="utf-8").write(html)
    print("index.html:", round(len(html) / 1024), "KB")


if __name__ == "__main__":
    main()
