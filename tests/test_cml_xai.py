"""Testes do projeto final (RQ8): CML, estabilidade e oráculo de Shapley."""
import itertools
import math

import numpy as np
import pytest

from cap422 import cml
from cap422.cml import (fixed_point, fixed_point_multiplier, growth_rate_numeric, growth_rate_theory,
                        kaneko_a, lyapunov_logistic, mu, rho_from_kaneko_a, simulate_cml)


# ----------------------------------------------------------------- matemática do CML
def test_lyapunov_rho4_is_ln2():
    assert lyapunov_logistic(4.0) == pytest.approx(math.log(2), abs=5e-3)


def test_lyapunov_sign_chaotic_and_stable():
    assert lyapunov_logistic(3.8) > 0.3
    assert lyapunov_logistic(2.8) < 0  # ponto fixo estável


def test_fixed_point_and_stability_window():
    for rho in (1.5, 2.0, 2.9):
        u = fixed_point(rho)
        assert cml.logistic(u, rho) == pytest.approx(u)
        assert abs(fixed_point_multiplier(rho)) < 1
    assert abs(fixed_point_multiplier(3.1)) > 1  # perde estabilidade em rho = 3


def test_kaneko_mapping():
    assert rho_from_kaneko_a(1.71) == pytest.approx(3.8)
    for rho in (3.6, 3.8, 3.9, 4.0):
        assert rho_from_kaneko_a(kaneko_a(rho)) == pytest.approx(rho)


def test_kaneko_conjugacy_to_quadratic_map():
    """u = 1/2 + (rho-2)/4 x leva logístico em x -> 1 - a x^2."""
    rho = 3.8
    a = kaneko_a(rho)
    for x in (-0.7, 0.0, 0.4, 0.9):
        u = 0.5 + (rho - 2) / 4 * x
        u_next = cml.logistic(u, rho)
        x_next = (u_next - 0.5) * 4 / (rho - 2)
        assert x_next == pytest.approx(1 - a * x * x)


def test_homogeneous_state_is_exact_solution():
    u = np.full((8, 8), 0.37)
    for eps in (0.05, 0.3, 0.9):
        out = cml.cml_step(u, 3.9, eps)
        assert np.allclose(out, cml.logistic(0.37, 3.9))


def test_invariant_interval():
    U = simulate_cml(4.0, 0.3, seed=0, L=16, n_trans=200, T=8)
    assert U.min() >= 0.0 and U.max() <= 1.0


def test_simulation_is_reproducible():
    a = simulate_cml(3.9, 0.3, seed=1, L=16, n_trans=50, T=4)
    b = simulate_cml(3.9, 0.3, seed=1, L=16, n_trans=50, T=4)
    assert np.array_equal(a, b)


def test_mu_special_values():
    eps = 0.4
    assert mu((0, 0), eps) == pytest.approx(1.0)
    assert mu((np.pi, np.pi), eps) == pytest.approx(1 - 2 * eps)


def test_fourier_growth_rate_matches_simulation():
    """Fórmula de estabilidade linear contra a simulação (tolerância 0,05)."""
    rho, eps = 3.8, 0.4
    lam = lyapunov_logistic(rho)
    for k in [(2 * np.pi * 8 / 64, 0.0), (np.pi, np.pi)]:
        teo = growth_rate_theory(lam, k, eps)
        num = growth_rate_numeric(rho, eps, k, n=800)
        assert abs(teo - num) < 0.05


# ----------------------------------------------------------------- dados e oráculo
xai = pytest.importorskip("cap422.xai_cml")


def test_dataset_layout_and_no_leakage():
    U = simulate_cml(3.9, 0.3, seed=0, L=8, n_trans=30, T=32)
    X, y, tt = xai.build_dataset(U)
    assert X.shape[1] == 18
    # coluna do centro em t é U[t]; centro em t-1 é U[t-1]; alvo é U[t+1]
    t0 = tt[0]
    assert np.allclose(X[tt == t0, xai.IDX_C], U[t0].ravel())
    assert np.allclose(X[tt == t0, 9 + xai.IDX_C], U[t0 - 1].ravel())
    assert np.allclose(y[tt == t0], U[t0 + 1].ravel())
    itr, ite = xai.split(tt)
    assert tt[itr].max() + 2 < tt[ite].min()  # intervalo de 2 passos


def test_causal_set_and_chance():
    assert len(xai.CAUSAL) == 5 and len(xai.NONCAUSAL) == 13
    assert xai.CHANCE == pytest.approx(5 / 18)


def test_oracle_reproduces_dynamics():
    """sum_k g_k(x_k) = u(t+1) com erro de máquina (o oráculo é a própria equação)."""
    rho, eps = 3.9, 0.3
    U = simulate_cml(rho, eps, seed=0, L=16, n_trans=100, T=8)
    X, y, _ = xai.build_dataset(U)
    assert np.abs(xai.oracle_g(X, rho, eps).sum(1) - y).max() < 1e-12


def test_oracle_equals_brute_force_shapley():
    """Lema do oráculo: para F aditiva, Shapley intervencional = g_k(x_k) - E[g_k]."""
    rng = np.random.default_rng(0)
    d = 5
    gs = [lambda x: 2.0 * x * (1 - x), lambda x: 0.5 * x, lambda x: np.sin(3 * x),
          lambda x: x ** 2, lambda x: 0.0 * x]
    F = lambda Z: sum(g(Z[:, k]) for k, g in enumerate(gs))
    bg = rng.random((30, d))
    x = rng.random(d)

    def v(S):  # função-valor intervencional
        Z = bg.copy()
        for k in S:
            Z[:, k] = x[k]
        return F(Z).mean()

    phi = np.zeros(d)
    for k in range(d):
        others = [j for j in range(d) if j != k]
        for r in range(d):
            for S in itertools.combinations(others, r):
                w = math.factorial(r) * math.factorial(d - r - 1) / math.factorial(d)
                phi[k] += w * (v(S + (k,)) - v(S))
    expected = np.array([g(x[k]) - g(bg[:, k]).mean() for k, g in enumerate(gs)])
    assert np.allclose(phi, expected, atol=1e-12)


def test_jacobian_structure():
    X = np.random.default_rng(0).random((10, 18))
    J = xai.jacobian(X, 3.8, 0.3)
    assert np.allclose(J[:, xai.IDX_C], 0.7 * 3.8 * (1 - 2 * X[:, xai.IDX_C]))
    assert np.allclose(J[:, xai.IDX_V], (0.3 / 4) * 3.8 * (1 - 2 * X[:, xai.IDX_V]))
    assert np.all(J[:, xai.IDX_CORNER] == 0) and np.all(J[:, xai.IDX_PREV] == 0)


def test_metrics_on_oracle_are_perfect():
    X = np.random.default_rng(0).random((200, 18))
    phis = xai.oracle_shap(X, X[:50], 3.9, 0.3)
    m = xai.attribution_metrics(phis, phis)
    assert m["RMA"] == pytest.approx(1.0)
    assert m["pointing"] == pytest.approx(1.0)
    assert m["pearson_vs_oraculo"] == pytest.approx(1.0)
    assert m["erro_rel_vs_oraculo"] == pytest.approx(0.0, abs=1e-12)
    # razão centro/vizinho do oráculo ~ 4(1-eps)/eps
    assert m["razao_c/v_fisica"] == pytest.approx(xai.expected_ratio_center_neighbor(0.3), rel=0.15)


def test_pipeline_smoke_small():
    pytest.importorskip("shap")
    pytest.importorskip("xgboost")
    xai.N_TRAIN, xai.N_EXPLAIN = 4000, 40
    r = xai.run_case(4.0, 0.3, seed=0)
    assert r["R2_teste"] > 0.9
    assert r["RMA"] > 0.7  # bem acima do acaso (0,28)
