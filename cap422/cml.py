"""Rede de mapas acoplados (CML) 2D de Kaneko e a matemática do projeto final (RQ8).

Equação mestra, com vizinhança de 4 e contorno periódico:

    u[i,j](t+1) = (1-eps) f(u[i,j](t)) + eps/4 * [f(u[i+1,j]) + f(u[i-1,j]) + f(u[i,j+1]) + f(u[i,j-1])]
    f(u) = rho * u * (1-u)

Só depende de numpy, então roda sem shap/xgboost.
"""
from __future__ import annotations

import numpy as np

L_DEFAULT, N_TRANS_DEFAULT, T_REC_DEFAULT = 64, 500, 32


def logistic(u, rho):
    """Mapa local f(u) = rho u (1-u)."""
    return rho * u * (1.0 - u)


def logistic_prime(u, rho):
    """Derivada f'(u) = rho (1 - 2u)."""
    return rho * (1.0 - 2.0 * u)


def cml_step(u, rho, eps):
    """Um passo síncrono do CML. np.roll implementa o contorno periódico."""
    fu = logistic(u, rho)
    return (1 - eps) * fu + (eps / 4) * (
        np.roll(fu, 1, 0) + np.roll(fu, -1, 0) + np.roll(fu, 1, 1) + np.roll(fu, -1, 1)
    )


def simulate_cml(rho, eps, seed, L=L_DEFAULT, n_trans=N_TRANS_DEFAULT, T=T_REC_DEFAULT):
    """Simula o CML: condição inicial U(0,1) i.i.d., descarta n_trans passos e guarda T instantâneos."""
    rng = np.random.default_rng(seed)
    u = rng.random((L, L))
    out = np.empty((T, L, L))
    for t in range(n_trans + T):
        u = cml_step(u, rho, eps)
        if t >= n_trans:
            out[t - n_trans] = u
    return out


def regime_diag(U):
    """d1 = <|u(t+1)-u(t)|>, d2 = <|u(t+1)-u(t-1)|>. d2 ~ 0 indica padrão de período 2 congelado."""
    return float(np.mean(np.abs(U[2:] - U[1:-1]))), float(np.mean(np.abs(U[2:] - U[:-2])))


# ---------------------------------------------------------------- 1 grau de liberdade (eps = 0)

def lyapunov_logistic(rho, n=200_000, n_trans=1_000, u0=0.123456):
    """Expoente de Lyapunov do mapa logístico isolado, lambda = <ln |f'(u)|>. Para rho = 4 vale ln 2."""
    u = u0
    for _ in range(n_trans):
        u = rho * u * (1 - u)
    s = 0.0
    for _ in range(n):
        u = rho * u * (1 - u)
        s += np.log(abs(rho * (1 - 2 * u)) + 1e-300)
    return s / n


def fixed_point(rho):
    """Ponto fixo não trivial u* = 1 - 1/rho (rho > 1)."""
    return 1.0 - 1.0 / rho


def fixed_point_multiplier(rho):
    """f'(u*) = 2 - rho. Estável se |2 - rho| < 1, isto é, 1 < rho < 3."""
    return 2.0 - rho


def kaneko_a(rho):
    """Mudança afim u = 1/2 + (rho-2)/4 x leva o mapa logístico a x -> 1 - a x^2, com a = (rho^2 - 2 rho)/4."""
    return (rho * rho - 2 * rho) / 4.0


def rho_from_kaneko_a(a):
    """Inversa: rho = 1 + sqrt(1 + 4a). a = 1,71 dá rho = 3,8 exatamente."""
    return 1.0 + np.sqrt(1.0 + 4.0 * a)


# ---------------------------------------------------------------- rede inteira (modos de Fourier)

def mu(k, eps):
    """Autovalor do operador de acoplamento para o modo k = (kx, ky): 1 - eps + (eps/2)(cos kx + cos ky)."""
    return 1 - eps + (eps / 2) * (np.cos(k[0]) + np.cos(k[1]))


def growth_rate_theory(lam, k, eps):
    """Taxa de crescimento linear do modo k em torno do estado homogêneo: Lambda(k) = lambda + ln|mu(k)|."""
    return lam + np.log(np.abs(mu(k, eps)))


def growth_rate_numeric(rho, eps, k, L=64, n=1500, d=1e-9):
    """Mede a taxa de crescimento de um modo em torno do estado homogêneo.

    A cada passo projeta a perturbação no próprio modo e reinicia com amplitude d,
    para medir só a parte linear (sem que harmônicos gerados pela não linearidade dominem).
    """
    s = 0.3
    for _ in range(1000):
        s = rho * s * (1 - s)
    i, j = np.meshgrid(np.arange(L), np.arange(L), indexing="ij")
    mode = np.cos(k[0] * i + k[1] * j)
    norm = (mode * mode).sum()
    u = s + d * mode
    tot = 0.0
    for _ in range(n):
        u = cml_step(u, rho, eps)
        proj = ((u - u.mean()) * mode).sum() / norm
        tot += np.log(abs(proj) / d)
        u = u.mean() + d * np.sign(proj) * mode
    return tot / n
