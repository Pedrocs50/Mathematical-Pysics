"""RQ8 (CAP-422): o SHAP/LIME recuperam a física de uma rede de mapas acoplados?

Problema físico-matemático: prever u[i,j](t+1) a partir de 18 variáveis, a janela 3x3 em t e em t-1.
Só 5 são causais (centro e cruz de von Neumann em t); as outras 13 são iscas.
A equação é aditiva e separável, então o valor de Shapley intervencional exato é

    phi*_k(x) = g_k(x_k) - E_D[g_k(X_k)]        (o "oráculo")

e podemos comparar o SHAP de um modelo treinado com a verdade física.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from scipy.stats import pearsonr
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_squared_error, r2_score, roc_auc_score
from sklearn.neural_network import MLPRegressor

from .cml import regime_diag, simulate_cml

# ------------------------------------------------------------------ layout das 18 variáveis
OFFS = [(di, dj) for di in (-1, 0, 1) for dj in (-1, 0, 1)]  # ordem linha a linha da janela 3x3
FEAT_NAMES = [f"t:{d}" for d in OFFS] + [f"t-1:{d}" for d in OFFS]
IDX_C = OFFS.index((0, 0))
IDX_V = [OFFS.index(d) for d in [(-1, 0), (1, 0), (0, -1), (0, 1)]]
IDX_CORNER = [OFFS.index(d) for d in [(-1, -1), (-1, 1), (1, -1), (1, 1)]]
IDX_PREV = list(range(9, 18))
CAUSAL = [IDX_C] + IDX_V
NONCAUSAL = [k for k in range(18) if k not in CAUSAL]
CHANCE = len(CAUSAL) / 18

XGB_PARAMS = dict(n_estimators=200, max_depth=6, learning_rate=0.15, subsample=0.8,
                  tree_method="hist", n_jobs=1)
N_TRAIN, N_BG, N_EXPLAIN = 40_000, 50, 300
R2_MIN = 0.9


# ------------------------------------------------------------------ dados
def build_dataset(U):
    """Janelas 3x3 em t e t-1 (18 colunas) e alvo u(t+1). Devolve X, y e o instante t de cada linha."""
    X, y, tt = [], [], []
    for t in range(1, U.shape[0] - 1):
        a = [np.roll(U[t], (-di, -dj), (0, 1)).ravel() for di, dj in OFFS]
        b = [np.roll(U[t - 1], (-di, -dj), (0, 1)).ravel() for di, dj in OFFS]
        X.append(np.column_stack(a + b))
        y.append(U[t + 1].ravel())
        tt.append(np.full(U[t].size, t))
    return np.vstack(X), np.concatenate(y), np.concatenate(tt)


def split(tt):
    """Treino com t <= 20 e teste com t >= 23 (2 passos de intervalo, sem vazamento)."""
    return np.where(tt <= 20)[0], np.where(tt >= 23)[0]


# ------------------------------------------------------------------ oráculo e Jacobiano
def oracle_g(X, rho, eps):
    """Termos separáveis g_k(x_k) da equação mestra nas 18 variáveis (zero nas iscas)."""
    f = rho * X * (1 - X)
    G = np.zeros_like(X)
    G[:, IDX_C] = (1 - eps) * f[:, IDX_C]
    G[:, IDX_V] = (eps / 4) * f[:, IDX_V]
    return G


def oracle_shap(X, bg, rho, eps):
    """SHAP intervencional exato do modelo verdadeiro: g_k(x_k) - E_bg[g_k]."""
    return oracle_g(X, rho, eps) - oracle_g(bg, rho, eps).mean(0)


def jacobian(X, rho, eps):
    """Derivada verdadeira du(t+1)/dx_k: (1-eps) f'(u_c) no centro, (eps/4) f'(u_v) nos vizinhos, 0 no resto."""
    J = np.zeros_like(X)
    fp = rho * (1 - 2 * X)
    J[:, IDX_C] = (1 - eps) * fp[:, IDX_C]
    J[:, IDX_V] = (eps / 4) * fp[:, IDX_V]
    return J


def expected_ratio_center_neighbor(eps):
    """Razão centro/vizinho esperada pela física, ~ 4(1-eps)/eps (espalhamento igual)."""
    return 4 * (1 - eps) / eps


# ------------------------------------------------------------------ métricas
def rowwise_corr(A, B):
    A = A - A.mean(1, keepdims=True)
    B = B - B.mean(1, keepdims=True)
    num = (A * B).sum(1)
    den = np.sqrt((A * A).sum(1) * (B * B).sum(1))
    ok = den > 1e-12
    return float(np.mean(num[ok] / den[ok]))


def attribution_metrics(phi, phis=None):
    """RMA, pointing game, frações por grupo, razão centro/vizinho e (se há oráculo) concordância com ele."""
    a = np.abs(phi)
    tot = a.sum(1) + 1e-15
    m = {
        "RMA": float(np.mean(a[:, CAUSAL].sum(1) / tot)),
        "pointing": float(np.mean(np.isin(a.argmax(1), CAUSAL))),
        "frac_vizinhos": float(np.mean(a[:, IDX_V].sum(1) / tot)),
        "frac_cantos": float(np.mean(a[:, IDX_CORNER].sum(1) / tot)),
        "frac_t-1": float(np.mean(a[:, IDX_PREV].sum(1) / tot)),
        "razao_c/v_SHAP": float(a[:, IDX_C].mean() / a[:, IDX_V].mean()),
    }
    if phis is not None:
        m["pearson_vs_oraculo"] = rowwise_corr(phi, phis)
        ra = pd.DataFrame(phi).rank(axis=1).values
        rb = pd.DataFrame(phis).rank(axis=1).values
        m["spearman_vs_oraculo"] = rowwise_corr(ra, rb)
        m["erro_rel_vs_oraculo"] = float(np.sqrt(((phi - phis) ** 2).sum() / (phis ** 2).sum()))
        b = np.abs(phis)
        with np.errstate(divide="ignore"):  # eps = 0: vizinhos sem efeito, razão infinita
            m["razao_c/v_fisica"] = float(b[:, IDX_C].mean() / b[:, IDX_V].mean())
    return m


# ------------------------------------------------------------------ experimentos
def run_case(rho, eps, seed, shuffle_target=False, keep=False):
    """XGBoost + TreeSHAP intervencional contra o oráculo, para um (rho, eps, semente)."""
    import shap
    import xgboost as xgb

    t0 = time.time()
    U = simulate_cml(rho, eps, seed)
    d1, d2 = regime_diag(U)
    X, y, tt = build_dataset(U)
    itr, ite = split(tt)
    rng = np.random.default_rng(1000 + seed)
    itr = rng.choice(itr, min(N_TRAIN, len(itr)), replace=False)
    ytr = y[itr].copy()
    if shuffle_target:
        ytr = rng.permutation(ytr)
    model = xgb.XGBRegressor(random_state=seed, **XGB_PARAMS).fit(X[itr], ytr)
    pred = model.predict(X[ite])
    r2 = r2_score(y[ite], pred)
    rmse = float(np.sqrt(mean_squared_error(y[ite], pred)))
    bg = X[rng.choice(itr, N_BG, replace=False)]
    iex = rng.choice(ite, N_EXPLAIN, replace=False)
    expl = shap.TreeExplainer(model, data=bg, feature_perturbation="interventional")
    phi = expl.shap_values(X[iex], check_additivity=False)
    phis = oracle_shap(X[iex], bg, rho, eps)
    row = {"rho": rho, "eps": eps, "seed": seed, "shuffled": shuffle_target,
           "d1": d1, "d2": d2, "R2_teste": r2, "RMSE_teste": rmse,
           "std_alvo": float(y[ite].std()), **attribution_metrics(phi, phis),
           "tempo_s": time.time() - t0}
    if keep:
        row.update({"_X": X[iex], "_phi": phi, "_phis": phis, "_model": model, "_bg": bg,
                    "_Xte": X[ite], "_yte": y[ite], "_Xtr": X[itr], "_ytr": y[itr]})
    return row


def lime_coefs(predict, X0, sigma=0.05, n=400, seed=0):
    """LIME tabular feito à mão: perturbação gaussiana, kernel exponencial e Ridge ponderado.
    Os coeficientes aproximam o gradiente local do modelo."""
    rng = np.random.default_rng(seed)
    out = np.zeros_like(X0)
    width = 0.75 * np.sqrt(X0.shape[1]) * sigma
    for i, x in enumerate(X0):
        Z = x + sigma * rng.standard_normal((n, X0.shape[1]))
        w = np.exp(-((Z - x) ** 2).sum(1) / width ** 2)
        out[i] = Ridge(alpha=1e-3).fit(Z - x, predict(Z), sample_weight=w).coef_
    return out


def lime_metrics(C, J):
    a = np.abs(C)
    tot = a.sum(1) + 1e-15
    sgn = np.mean(np.sign(C[:, IDX_C]) == np.sign(J[:, IDX_C]))
    return {"RMA": float(np.mean(a[:, CAUSAL].sum(1) / tot)),
            "pointing": float(np.mean(np.isin(a.argmax(1), CAUSAL))),
            "pearson_vs_jacobiano": rowwise_corr(C, J),
            "sinal_centro_ok": float(sgn),
            "corr_coef_centro_vs_fprime": float(pearsonr(C[:, IDX_C], J[:, IDX_C])[0])}


def run_mlp_case(rho, eps, seed, n_explain=150):
    """MLP 64-64 + PermutationSHAP e LIME contra o Jacobiano."""
    import shap

    t0 = time.time()
    U = simulate_cml(rho, eps, seed)
    X, y, tt = build_dataset(U)
    itr, ite = split(tt)
    rng = np.random.default_rng(2000 + seed)
    itr = rng.choice(itr, 20_000, replace=False)
    mlp = MLPRegressor(hidden_layer_sizes=(64, 64), max_iter=150, early_stopping=True,
                       learning_rate_init=2e-3, random_state=seed).fit(X[itr], y[itr])
    r2 = r2_score(y[ite], mlp.predict(X[ite]))
    bg = X[rng.choice(itr, N_BG, replace=False)]
    iex = rng.choice(ite, n_explain, replace=False)
    ex = shap.PermutationExplainer(mlp.predict, shap.maskers.Independent(bg, max_samples=N_BG), seed=seed)
    phi = ex(X[iex], max_evals=2 * 18 + 1, silent=True).values
    m = attribution_metrics(phi, oracle_shap(X[iex], bg, rho, eps))
    Xl = X[iex[:100]]
    J = jacobian(Xl, rho, eps)
    lm = lime_metrics(lime_coefs(mlp.predict, Xl, seed=seed), J)
    return {"rho": rho, "eps": eps, "seed": seed, "modelo": "MLP", "R2_teste": r2, **m,
            **{f"LIME_{k}": v for k, v in lm.items()}, "tempo_s": time.time() - t0}


def run_lime_xgb(rho, eps, seed):
    d = run_case(rho, eps, seed, keep=True)
    Xl = d["_X"][:100]
    J = jacobian(Xl, rho, eps)
    C = lime_coefs(d["_model"].predict, Xl, seed=seed)
    return {"rho": rho, "eps": eps, "seed": seed, "modelo": "XGBoost",
            **{f"LIME_{k}": v for k, v in lime_metrics(C, J).items()}}, (Xl, C, J)


def run_extreme(rho, eps, seed):
    """Classificação de eventos extremos (u(t+1) > p95 do treino), TreeSHAP em log-odds."""
    import shap
    import xgboost as xgb

    U = simulate_cml(rho, eps, seed)
    X, y, tt = build_dataset(U)
    itr, ite = split(tt)
    rng = np.random.default_rng(3000 + seed)
    itr = rng.choice(itr, N_TRAIN, replace=False)
    thr = np.quantile(y[itr], 0.95)
    ytr = (y[itr] > thr).astype(int)
    yte = (y[ite] > thr).astype(int)
    clf = xgb.XGBClassifier(random_state=seed, **XGB_PARAMS).fit(X[itr], ytr)
    auc = roc_auc_score(yte, clf.predict_proba(X[ite])[:, 1])
    pos, neg = ite[yte == 1], ite[yte == 0]
    npos = min(150, len(pos))
    iex = np.concatenate([rng.choice(pos, npos, replace=False), rng.choice(neg, 300 - npos, replace=False)])
    bg = X[rng.choice(itr, N_BG, replace=False)]
    phi = shap.TreeExplainer(clf, data=bg, feature_perturbation="interventional",
                             model_output="raw").shap_values(X[iex], check_additivity=False)
    m = attribution_metrics(phi)
    return {"rho": rho, "eps": eps, "seed": seed, "limiar_p95": thr, "frac_pos_teste": yte.mean(), "AUC": auc,
            **{k: m[k] for k in ["RMA", "pointing", "frac_cantos", "frac_t-1"]}}
