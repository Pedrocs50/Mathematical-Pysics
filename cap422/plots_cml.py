"""Figuras 0 a 7 do projeto final (RQ8). Cada função recebe os dados e salva um PNG a 300 dpi."""
from __future__ import annotations

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import pearsonr

from . import xai_cml as X
from .cml import growth_rate_numeric, growth_rate_theory, mu, simulate_cml, regime_diag

RHO_COLORS = {3.6: "#257de0", 3.8: "#f47230", 3.9: "#00b894", 4.0: "#d28e05"}
RHO_MARKERS = {3.6: "o", 3.8: "s", 3.9: "^", 4.0: "D"}


def set_style():
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 300, "savefig.bbox": "tight",
        "font.size": 10, "axes.titlesize": 11, "axes.labelsize": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#666666", "axes.labelcolor": "#191919",
        "xtick.color": "#666666", "ytick.color": "#666666",
        "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6,
        "legend.frameon": False,
    })


def fig0_stability(path, lam_by_rho, rho_s=3.8, L=64):
    """Estabilidade linear: linhas = lambda + ln|mu(k)|, círculos = simulação. Devolve a tabela teoria x simulação."""
    import pandas as pd
    kk = np.linspace(0, np.pi, 200)
    k_num = [2 * np.pi * m / L for m in (1, 8, 16, 24, 32)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    rows = []
    for ax, name, curve, lab in [(axes[0], "(k,0)", lambda q: (q, 0.0), r"$\mathbf{k}=(k,0)$"),
                                 (axes[1], "(k,k)", lambda q: (q, q), r"$\mathbf{k}=(k,k)$ (diagonal; $k=\pi$ é o xadrez)")]:
        for eps, c in [(0.1, "#257de0"), (0.4, "#f47230")]:
            ax.plot(kk, [growth_rate_theory(lam_by_rho[rho_s], curve(q), eps) for q in kk], color=c, lw=1.6, label=f"teoria, ε={eps}")
            for q in k_num:
                num = growth_rate_numeric(rho_s, eps, curve(q), L=L)
                teo = growth_rate_theory(lam_by_rho[rho_s], curve(q), eps)
                rows.append({"caminho": name, "eps": eps, "k": round(q, 4), "teoria": teo, "simulacao": num})
                ax.plot(q, num, "o", color=c, ms=5, mfc="white")
        ax.axhline(0, color="#666666", lw=0.8)
        ax.set_xlabel(lab)
        ax.set_xticks([0, np.pi / 2, np.pi])
        ax.set_xticklabels(["0", "π/2", "π"])
    axes[0].set_ylabel("taxa de crescimento Λ(k)")
    axes[0].legend(loc="lower left")
    fig.suptitle(f"Figura 0 — Estabilidade linear do estado homogêneo do CML (ρ={rho_s}, λ={lam_by_rho[rho_s]:.3f}): "
                 "linhas = λ + ln|μ(k)|, círculos = simulação", fontsize=10)
    fig.savefig(path)
    plt.close(fig)
    df = pd.DataFrame(rows)
    df["erro_abs"] = (df["teoria"] - df["simulacao"]).abs()
    return df


def fig1_snapshots(path, rhos, epss):
    fig, axes = plt.subplots(len(rhos), len(epss), figsize=(9.2, 9.6))
    rows = []
    for i, rho in enumerate(rhos):
        for j, eps in enumerate(epss):
            U = simulate_cml(rho, eps, seed=0)
            d1, d2 = regime_diag(U)
            rows.append({"rho": rho, "eps": eps, "d1": d1, "d2": d2})
            ax = axes[i, j]
            im = ax.imshow(U[-1], cmap="viridis", vmin=0, vmax=1, interpolation="nearest")
            ax.set_xticks([]); ax.set_yticks([]); ax.grid(False)
            ax.set_title(f"ρ={rho}, ε={eps}\nd1={d1:.2f}  d2={d2:.2f}", fontsize=8.5)
            if j == 0:
                ax.set_ylabel(f"ρ = {rho}\n(a = {(rho * rho - 2 * rho) / 4:.2f})", fontsize=9)
    cb = fig.colorbar(im, ax=axes, shrink=0.6, pad=0.02)
    cb.set_label("u (adimensional)")
    fig.suptitle("Figura 1 — CML 2D (64×64, periódico): estado após 531 passos, semente 0\n"
                 "d1 = ⟨|u(t+1)−u(t)|⟩,  d2 = ⟨|u(t+1)−u(t−1)|⟩  (d2≈0 ⇒ padrão período-2)", fontsize=10)
    fig.savefig(path)
    plt.close(fig)
    return rows


def fig2_map3x3(path, ref, REF):
    mS = np.abs(ref["_phi"]).mean(0)
    mO = np.abs(ref["_phis"]).mean(0)
    vmax = max(mS.max(), mO.max())
    fig, axes = plt.subplots(2, 2, figsize=(7.4, 7.0))
    for r_, (vals, nome) in enumerate([(mS, "SHAP do XGBoost"), (mO, "Oráculo exato φ*")]):
        for c_, (sl, tlabel) in enumerate([(slice(0, 9), "tempo t"), (slice(9, 18), "tempo t−1")]):
            ax = axes[r_, c_]
            M = vals[sl].reshape(3, 3)
            im = ax.imshow(M, cmap="Blues", vmin=0, vmax=vmax)
            ax.grid(False)
            for (a_, b_), v in np.ndenumerate(M):
                ax.text(b_, a_, f"{v:.3f}", ha="center", va="center", fontsize=9, color="white" if v > 0.6 * vmax else "#191919")
            ax.set_xticks([0, 1, 2]); ax.set_xticklabels(["j−1", "j", "j+1"])
            ax.set_yticks([0, 1, 2]); ax.set_yticklabels(["i−1", "i", "i+1"])
            ax.set_title(f"{nome} — {tlabel}")
    cb = fig.colorbar(im, ax=axes, shrink=0.7)
    cb.set_label("média de |φ| (unidades de u)")
    fig.suptitle(f"Figura 2 — Relevância média |φ| na janela 3×3 (ρ={REF[0]}, ε={REF[1]}, R²={ref['R2_teste']:.4f})\n"
                 "Física: só o centro e a cruz de von Neumann em t são causais", fontsize=10)
    fig.savefig(path)
    plt.close(fig)


def fig3_fig4(path3, path4, agg, rhos, epss):
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.9))
    panels = [("RMA", "RMA (fração de |φ| no conjunto causal)"),
              ("pearson_vs_oraculo", "Pearson por amostra: SHAP × oráculo"),
              ("erro_rel_vs_oraculo", "erro relativo ‖φ−φ*‖/‖φ*‖")]
    for ax, (m, lab) in zip(axes, panels):
        for rho in rhos:
            g = agg.loc[rho]
            ax.errorbar(g.index, g[(m, "mean")], yerr=g[(m, "std")], marker=RHO_MARKERS[rho], ms=6,
                        lw=2, capsize=3, color=RHO_COLORS[rho], label=f"ρ={rho}")
        if m == "RMA":
            ax.axhline(X.CHANCE, ls="--", color="#666666", lw=1)
            ax.text(0.06, X.CHANCE + 0.02, "acaso 5/18", color="#666666", fontsize=8)
            ax.set_ylim(0, 1.05)
        ax.set_xlabel("acoplamento ε"); ax.set_ylabel(lab); ax.set_xticks(epss)
    axes[0].legend(title="parâmetro local", loc="lower right")
    fig.suptitle("Figura 3 — Concordância SHAP × física vs. ε (média ± desvio, 3 sementes; XGBoost + TreeSHAP intervencional)", fontsize=10)
    fig.tight_layout(); fig.savefig(path3); plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.4, 4.2))
    xx = np.linspace(0.04, 0.45, 100)
    ax.plot(xx, 4 * (1 - xx) / xx, color="#666666", lw=1.2, ls="--", label="4(1−ε)/ε (espalhamento igual)")
    for rho in rhos:
        g = agg.loc[rho]
        ax.errorbar(g.index, g[("razao_c/v_SHAP", "mean")], yerr=g[("razao_c/v_SHAP", "std")], marker=RHO_MARKERS[rho],
                    ms=6, lw=0, elinewidth=1.5, capsize=3, color=RHO_COLORS[rho], label=f"SHAP, ρ={rho}")
        ax.plot(g.index, g[("razao_c/v_fisica", "mean")], color=RHO_COLORS[rho], lw=1.5, alpha=0.8)
    ax.set_yscale("log"); ax.set_xlabel("acoplamento ε"); ax.set_ylabel("razão ⟨|φ_centro|⟩ / ⟨|φ_vizinho|⟩")
    ax.set_title("Figura 4 — Razão centro/vizinho: SHAP (pontos)\nvs. oráculo exato (linhas da mesma cor)", fontsize=10)
    ax.legend(fontsize=7.5, ncol=1); ax.set_xticks(epss)
    fig.savefig(path4); plt.close(fig)


def fig5_parabola(path, dep, rhos, eps_dep=0.3):
    fig, axes = plt.subplots(2, 4, figsize=(14, 6.4), sharex=True)
    uu = np.linspace(0, 1, 200)
    corrs = {}
    for j, (rho, d) in enumerate(zip(rhos, dep)):
        Xe, phi, bg = d["_X"], d["_phi"], d["_bg"]
        for i, (idx, coef, nome) in enumerate([(X.IDX_C, 1 - eps_dep, "centro"), (X.IDX_V[0], eps_dep / 4, "vizinho (i−1, j)")]):
            ax = axes[i, j]
            theo = coef * (rho * uu * (1 - uu) - (rho * bg[:, idx] * (1 - bg[:, idx])).mean())
            ax.plot(uu, theo, color="#191919", lw=1.5, label="oráculo: coef·[f(u)−E f]")
            ax.scatter(Xe[:, idx], phi[:, idx], s=10, alpha=0.6, color=RHO_COLORS[rho], edgecolor="none", label="SHAP (XGBoost)")
            r = pearsonr(phi[:, idx], coef * rho * Xe[:, idx] * (1 - Xe[:, idx]))[0]
            corrs[(rho, nome)] = float(r)
            ax.set_title(f"ρ={rho}, {nome}\ncorr(SHAP, f(u)) = {r:.3f}", fontsize=9)
            if i == 1: ax.set_xlabel("u no sítio (tempo t)")
            if j == 0: ax.set_ylabel(f"φ do {nome}")
            if i == 0 and j == 0: ax.legend(fontsize=7.5, loc="lower center")
    fig.suptitle(f"Figura 5 — Dependência SHAP vs. parábola do mapa logístico (ε={eps_dep}, 300 pontos de teste, semente 0)", fontsize=10)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)
    return corrs


def fig6_null(path, res, null, rhos):
    comp = res[res.eps == 0.3].groupby("rho")["frac_vizinhos"].agg(["mean", "std"])
    c0 = null[(null.eps == 0) & (~null.shuffled)].groupby("rho")["frac_vizinhos"].agg(["mean", "std"])
    fig, ax = plt.subplots(figsize=(6.2, 3.8))
    w = 0.38
    xpos = np.arange(len(rhos))
    ax.bar(xpos - w / 2, comp["mean"], w, yerr=comp["std"], capsize=3, color="#257de0", label="ε = 0.3 (vizinhos causais)")
    ax.bar(xpos + w / 2, c0["mean"], w, yerr=c0["std"], capsize=3, color="#f47230", label="ε = 0 (vizinhos NÃO causais)")
    ax.set_xticks(xpos); ax.set_xticklabels([f"ρ={r}" for r in rhos]); ax.set_ylabel("fração de Σ|φ| nos 4 vizinhos")
    ax.set_title("Figura 6 — Controle nulo: desligar o acoplamento\nzera a atribuição SHAP aos vizinhos?", fontsize=10)
    ax.legend(fontsize=8)
    fig.savefig(path); plt.close(fig)


def fig7_lime(path, Xl, C, J, REF):
    fig, ax = plt.subplots(figsize=(5.2, 4.2))
    ax.scatter(Xl[:, X.IDX_C], C[:, X.IDX_C], s=14, color="#257de0", label="LIME (XGBoost), coef. do centro")
    uu = np.linspace(0, 1, 100)
    ax.plot(uu, (1 - REF[1]) * REF[0] * (1 - 2 * uu), color="#191919", lw=1.5, label="Jacobiano (1−ε)ρ(1−2u)")
    ax.axhline(0, color="#666666", lw=0.8); ax.axvline(0.5, color="#666666", lw=0.8, ls=":")
    ax.set_xlabel("u do centro (tempo t)"); ax.set_ylabel("∂u(t+1)/∂u_c(t)  (adimensional)")
    ax.set_title(f"Figura 7 — LIME recupera a derivada local?\n(ρ={REF[0]}, ε={REF[1]}, 100 pontos, semente 0)", fontsize=10)
    ax.legend(fontsize=8)
    fig.savefig(path); plt.close(fig)
