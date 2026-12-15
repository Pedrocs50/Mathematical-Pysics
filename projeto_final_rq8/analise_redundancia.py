"""Análise exploratória (extensão do piloto): a falha do SHAP em rho = 3,6 está ligada à redundância das iscas?

Medida de redundância: R² de teste de um XGBoost treinado SÓ com as 13 iscas (cantos em t + 9 variáveis em t-1),
sem nenhuma variável causal. Se as iscas já prevêem u(t+1) quase perfeitamente, o modelo tem um atalho
e o SHAP pode usá-lo. Compara com a RMA da grade principal (mesmas sementes e mesma divisão temporal).

Uso: python projeto_final_rq8/analise_redundancia.py [--seeds 3]
"""
import argparse
import os
import sys
import warnings

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
import pandas as pd
import xgboost as xgb
from joblib import Parallel, delayed
from scipy.stats import spearmanr, pearsonr
from sklearn.metrics import r2_score

from cap422 import xai_cml as X
from cap422.cml import simulate_cml

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
RHOS = [3.6, 3.8, 3.9, 4.0]
EPSS = [0.05, 0.1, 0.3, 0.4]


def r2_only_decoys(rho, eps, seed):
    U = simulate_cml(rho, eps, seed)
    Xd, y, tt = X.build_dataset(U)
    itr, ite = X.split(tt)
    rng = np.random.default_rng(1000 + seed)           # mesma subamostragem do run_case
    itr = rng.choice(itr, min(X.N_TRAIN, len(itr)), replace=False)
    out = {"rho": rho, "eps": eps, "seed": seed}
    for nome, cols in [("R2_so_iscas", X.NONCAUSAL), ("R2_so_t-1", X.IDX_PREV), ("R2_so_causais", X.CAUSAL)]:
        m = xgb.XGBRegressor(random_state=seed, **X.XGB_PARAMS).fit(Xd[itr][:, cols], y[itr])
        out[nome] = r2_score(y[ite], m.predict(Xd[ite][:, cols]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--grade", default=os.path.join(HERE, "resultados", "resultados_grade.csv"))
    a = ap.parse_args()
    jobs = [(r, e, s) for r in RHOS for e in EPSS for s in range(a.seeds)]
    red = pd.DataFrame(Parallel(n_jobs=-1)(delayed(r2_only_decoys)(*j) for j in jobs))
    grade = pd.read_csv(a.grade)
    df = red.merge(grade[["rho", "eps", "seed", "RMA", "frac_t-1", "pearson_vs_oraculo"]], on=["rho", "eps", "seed"])
    os.makedirs(os.path.join(HERE, "resultados"), exist_ok=True)
    # razão de erro: quanto pior o modelo só com iscas é, em relação ao modelo só com as causais (1 = atalho tão bom quanto)
    df["razao_erro_iscas_causais"] = (1 - df["R2_so_iscas"]) / (1 - df["R2_so_causais"])
    df.to_csv(os.path.join(HERE, "resultados", "redundancia_iscas.csv"), index=False)
    print(df.groupby(["rho", "eps"])[["R2_so_causais", "R2_so_iscas", "razao_erro_iscas_causais", "RMA", "frac_t-1"]].mean().round(4).to_string())
    for c in ["R2_so_iscas", "razao_erro_iscas_causais"]:
        print(f"\n{c} x RMA: Spearman {spearmanr(df[c], df.RMA)[0]:.2f}, Pearson {pearsonr(df[c], df.RMA)[0]:.2f}"
              f"  | x frac_t-1: Spearman {spearmanr(df[c], df['frac_t-1'])[0]:.2f}")


if __name__ == "__main__":
    main()
