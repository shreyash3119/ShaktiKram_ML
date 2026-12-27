"""Candidate algorithm wrappers for Model 2 Phase E3 (Tier 1) and E4 (conditional Tier 2).

Approved hierarchy (D-E04, D-E10):
  - Tier 1 (E3): ridge, elastic_net, ordinal_prop_odds, hgbt
  - Tier 2 (E4, conditional only if hgbt beats ridge in inner validation by >= delta):
      random_forest, mixed_effects_ri
  - Excluded: deep sequence models (LSTM, Transformer, etc.) — blocked explicitly.

All models enforce fold-specific preprocessing via FoldPreprocessor and strict
training-fold EmpiricalOrdinalSupport without peeking at validation/test labels.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import ElasticNet, Ridge

from .preprocessing import (
    EmpiricalOrdinalSupport,
    FoldPreprocessor,
    derive_empirical_ordinal_support,
)

TIER1_CANDIDATES: tuple[str, ...] = ("ridge", "elastic_net", "ordinal_prop_odds", "hgbt")
TIER2_CANDIDATES: tuple[str, ...] = ("random_forest", "mixed_effects_ri")
ALL_CANDIDATES: tuple[str, ...] = TIER1_CANDIDATES + TIER2_CANDIDATES
EXCLUDED_DEEP_MODELS: tuple[str, ...] = ("lstm", "gru", "transformer", "rnn", "cnn", "deep_sequence")

# Proportional, resource-aware hyperparameter grids sized for 16 and 50 participants
DEFAULT_PARAM_GRIDS: dict[str, list[dict[str, Any]]] = {
    "ridge": [{"alpha": a} for a in (0.1, 1.0, 10.0, 100.0)],
    "elastic_net": [
        {"alpha": a, "l1_ratio": r}
        for a in (0.01, 0.1, 1.0)
        for r in (0.2, 0.5, 0.8)
    ],
    "ordinal_prop_odds": [{"l2_reg": c} for c in (0.1, 1.0, 10.0)],
    "hgbt": [
        {"max_iter": 150, "learning_rate": lr, "max_depth": md, "min_samples_leaf": msl, "l2_regularization": l2}
        for lr in (0.03, 0.08)
        for md in (2, 4)
        for msl in (20,)
        for l2 in (1.0, 10.0)
    ],
    "random_forest": [
        {"n_estimators": 200, "max_depth": md, "min_samples_leaf": msl}
        for md in (4, 8)
        for msl in (5, 15)
    ],
    "mixed_effects_ri": [{"alpha": a, "max_iter": 25} for a in (1.0, 10.0, 50.0)],
}


class ProportionalOddsModel:
    """L2-regularized cumulative-logit (proportional odds) ordinal regression.

    Respects training-fold observed ordinal categories (no extrapolation beyond
    observed categories) and emits calibrated category probabilities P(y = k | x).
    """

    def __init__(self, l2_reg: float = 1.0, max_iter: int = 200) -> None:
        self.l2_reg = float(l2_reg)
        self.max_iter = int(max_iter)
        self.categories_: np.ndarray | None = None
        self.beta_: np.ndarray | None = None
        self.cutpoints_: np.ndarray | None = None
        self.converged_: bool = False

    def _unpack_cutpoints(self, raw_alpha: np.ndarray) -> np.ndarray:
        if len(raw_alpha) == 1:
            return raw_alpha.copy()
        deltas = np.exp(np.clip(raw_alpha[1:], -15.0, 15.0))
        return np.concatenate(([raw_alpha[0]], raw_alpha[0] + np.cumsum(deltas)))

    def fit(self, X: np.ndarray, y: np.ndarray) -> "ProportionalOddsModel":
        X_arr = np.asarray(X, dtype=float)
        y_arr = np.asarray(y, dtype=float)
        cats = np.sort(np.unique(y_arr))
        if len(cats) < 2:
            self.categories_ = cats
            self.beta_ = np.zeros(X_arr.shape[1], dtype=float)
            self.cutpoints_ = np.array([], dtype=float)
            self.converged_ = True
            return self

        n, p = X_arr.shape
        k_minus_1 = len(cats) - 1
        y_idx = np.searchsorted(cats, y_arr)

        # Empirical cumulative logit initialization for monotone cutpoints
        cum_props = np.clip(
            np.array([(y_idx <= j).mean() for j in range(k_minus_1)]),
            1e-3,
            1.0 - 1e-3,
        )
        init_cuts = np.log(cum_props / (1.0 - cum_props))
        raw_init = np.zeros(k_minus_1, dtype=float)
        raw_init[0] = init_cuts[0]
        if k_minus_1 > 1:
            diffs = np.maximum(np.diff(init_cuts), 1e-2)
            raw_init[1:] = np.log(diffs)
        theta0 = np.concatenate((np.zeros(p, dtype=float), raw_init))

        def loss_and_grad(theta: np.ndarray) -> float:
            beta = theta[:p]
            cuts = self._unpack_cutpoints(theta[p:])
            eta = X_arr @ beta  # (n,)
            # P(Y <= j | x) = expit(cuts[j] - eta)
            cdf = expit(cuts[None, :] - eta[:, None])  # (n, K-1)
            cdf_pad = np.concatenate(
                (np.zeros((n, 1)), cdf, np.ones((n, 1))), axis=1
            )
            probs = np.clip(np.diff(cdf_pad, axis=1), 1e-12, 1.0)
            p_obs = probs[np.arange(n), y_idx]
            nll = -np.mean(np.log(p_obs))
            reg = 0.5 * self.l2_reg * float(np.dot(beta, beta)) / max(n, 1)
            return float(nll + reg)

        res = minimize(
            loss_and_grad,
            theta0,
            method="L-BFGS-B",
            options={"maxiter": self.max_iter},
        )
        self.categories_ = cats
        self.beta_ = res.x[:p].copy()
        self.cutpoints_ = self._unpack_cutpoints(res.x[p:])
        self.converged_ = bool(res.success)
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        assert self.categories_ is not None and self.beta_ is not None and self.cutpoints_ is not None
        X_arr = np.asarray(X, dtype=float)
        n = X_arr.shape[0]
        if len(self.categories_) == 1:
            return np.ones((n, 1), dtype=float)
        eta = X_arr @ self.beta_
        cdf = expit(self.cutpoints_[None, :] - eta[:, None])
        cdf_pad = np.concatenate((np.zeros((n, 1)), cdf, np.ones((n, 1))), axis=1)
        probs = np.clip(np.diff(cdf_pad, axis=1), 0.0, 1.0)
        probs /= np.maximum(probs.sum(axis=1, keepdims=True), 1e-12)
        return probs

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Return expected value over observed training-fold ordinal categories."""
        assert self.categories_ is not None
        probs = self.predict_proba(X)
        return probs @ self.categories_


class RandomInterceptMixedModel:
    """Empirical-Bayes / EM random-participant-intercept ridge linear mixed model.

    Model: y_ij = b0 + x_ij^T beta + u_i + eps_ij, u_i ~ N(0, sigma_u^2), eps ~ N(0, sigma_e^2).
    For unseen V1 participants, u_i = 0 (fixed-effect population prediction only).
    Causal participant random intercepts for known participants are NEVER fitted
    from test outcomes; use `predict_fixed(...)` for population predictions.
    """

    def __init__(self, alpha: float = 10.0, max_iter: int = 25, tol: float = 1e-4) -> None:
        self.alpha = float(alpha)
        self.max_iter = int(max_iter)
        self.tol = float(tol)
        self.intercept_: float = 0.0
        self.coef_: np.ndarray | None = None
        self.sigma_u2_: float = 0.0
        self.sigma_e2_: float = 1.0
        self.converged_: bool = False

    def fit(self, X: np.ndarray, y: np.ndarray, groups: np.ndarray) -> "RandomInterceptMixedModel":
        X_arr = np.asarray(X, dtype=float)
        y_arr = np.asarray(y, dtype=float)
        g_arr = np.asarray(groups, dtype=object)
        uniq = np.unique(g_arr)
        g_idx = [np.flatnonzero(g_arr == g) for g in uniq]
        n = len(y_arr)
        reg = Ridge(alpha=self.alpha)

        u_map = np.zeros(len(uniq), dtype=float)
        sigma_u2 = max(float(np.var(y_arr)) * 0.25, 1e-4)
        sigma_e2 = max(float(np.var(y_arr)) * 0.75, 1e-4)
        prev_loss = np.inf
        converged = False

        for _ in range(self.max_iter):
            # Subtract current BLUP random intercepts for fixed-effect update
            u_vec = np.zeros(n, dtype=float)
            for k, idx in enumerate(g_idx):
                u_vec[idx] = u_map[k]
            reg.fit(X_arr, y_arr - u_vec)
            resid_fixed = y_arr - reg.predict(X_arr)

            # E-step / posterior variance & BLUP mean per participant
            new_u = np.zeros(len(uniq), dtype=float)
            var_sum = 0.0
            rss = 0.0
            for k, idx in enumerate(g_idx):
                ni = len(idx)
                denom = ni * sigma_u2 + sigma_e2
                shrink = sigma_u2 / max(denom, 1e-12)
                new_u[k] = shrink * float(np.sum(resid_fixed[idx]))
                post_var = sigma_u2 * sigma_e2 / max(denom, 1e-12)
                var_sum += new_u[k] ** 2 + post_var
                r_i = resid_fixed[idx] - new_u[k]
                rss += float(np.dot(r_i, r_i)) + ni * post_var

            sigma_u2 = max(var_sum / max(len(uniq), 1), 1e-6)
            sigma_e2 = max(rss / max(n, 1), 1e-6)
            u_map = new_u
            if abs(prev_loss - rss) < self.tol:
                converged = True
                break
            prev_loss = rss

        self.intercept_ = float(reg.intercept_)
        self.coef_ = reg.coef_.copy()
        self.sigma_u2_ = float(sigma_u2)
        self.sigma_e2_ = float(sigma_e2)
        self.converged_ = converged
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Population fixed-effect prediction (zero random intercept for unseen participants)."""
        assert self.coef_ is not None
        return np.asarray(X, dtype=float) @ self.coef_ + self.intercept_


@dataclass
class FittedCandidate:
    """Fold-isolated fitted candidate bundle supporting serialization and reload checks."""

    candidate_name: str
    params: dict[str, Any]
    preprocessor: FoldPreprocessor
    estimator: Any
    ordinal_support: EmpiricalOrdinalSupport
    track: str
    target_id: str
    fold_id: str

    def predict(self, X: pd.DataFrame, *, clip_to_empirical_support: bool = False) -> np.ndarray:
        Xt = self.preprocessor.transform(X)
        if self.candidate_name in ("ordinal_prop_odds", "mixed_effects_ri"):
            preds = self.estimator.predict(Xt.to_numpy(dtype=float))
        else:
            preds = self.estimator.predict(Xt)
        preds = np.asarray(preds, dtype=float)
        if clip_to_empirical_support:
            preds = self.ordinal_support.clip_prediction_provisional(preds)
        return preds

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray | None:
        if self.candidate_name != "ordinal_prop_odds":
            return None
        Xt = self.preprocessor.transform(X)
        return self.estimator.predict_proba(Xt.to_numpy(dtype=float))


def assert_candidate_allowed(candidate_name: str) -> None:
    lower = candidate_name.lower()
    for bad in EXCLUDED_DEEP_MODELS:
        if bad in lower:
            raise ValueError(
                f"Candidate '{candidate_name}' is excluded by D-E10 (deep sequence models not justified)."
            )
    if candidate_name not in ALL_CANDIDATES:
        raise ValueError(f"Unknown candidate '{candidate_name}'. Allowed: {ALL_CANDIDATES}")


def fit_candidate_on_fold(
    candidate_name: str,
    params: dict[str, Any],
    X_train: pd.DataFrame,
    y_train: pd.Series | np.ndarray,
    *,
    predictor_cols: tuple[str, ...],
    track: str,
    target_id: str,
    fold_id: str,
    native_scale: tuple[float, float],
    zero_semantics_established: bool,
    groups_train: np.ndarray | None = None,
    seed: int = 20261219,
) -> FittedCandidate:
    """Fit preprocessing + empirical ordinal support + candidate strictly on training fold."""
    assert_candidate_allowed(candidate_name)
    if candidate_name == "hgbt":
        prep = FoldPreprocessor("native_nan", predictor_cols, add_missing_indicators=False)
    elif candidate_name == "random_forest":
        prep = FoldPreprocessor("linear_unscaled", predictor_cols, add_missing_indicators=True)
    else:
        prep = FoldPreprocessor("linear_scaled", predictor_cols, add_missing_indicators=True)

    Xt = prep.fit_transform(X_train, fold_id=fold_id, partition="train")
    y_arr = np.asarray(y_train, dtype=float)
    ord_sup = derive_empirical_ordinal_support(
        y_arr,
        fold_id=fold_id,
        track=track,
        target_id=target_id,
        native_scale=native_scale,
        zero_semantics_established=zero_semantics_established,
    )

    if candidate_name == "ridge":
        est = Ridge(alpha=float(params["alpha"]))
        est.fit(Xt, y_arr)
    elif candidate_name == "elastic_net":
        est = ElasticNet(
            alpha=float(params["alpha"]),
            l1_ratio=float(params["l1_ratio"]),
            max_iter=5000,
            random_state=seed,
        )
        est.fit(Xt, y_arr)
    elif candidate_name == "ordinal_prop_odds":
        est = ProportionalOddsModel(l2_reg=float(params["l2_reg"]))
        est.fit(Xt.to_numpy(dtype=float), y_arr)
    elif candidate_name == "hgbt":
        est = HistGradientBoostingRegressor(
            max_iter=int(params.get("max_iter", 150)),
            learning_rate=float(params.get("learning_rate", 0.05)),
            max_depth=params.get("max_depth", 3),
            min_samples_leaf=int(params.get("min_samples_leaf", 20)),
            l2_regularization=float(params.get("l2_regularization", 1.0)),
            random_state=seed,
        )
        est.fit(Xt, y_arr)
    elif candidate_name == "random_forest":
        est = RandomForestRegressor(
            n_estimators=int(params.get("n_estimators", 200)),
            max_depth=params.get("max_depth", 6),
            min_samples_leaf=int(params.get("min_samples_leaf", 10)),
            random_state=seed,
            n_jobs=1,
        )
        est.fit(Xt, y_arr)
    elif candidate_name == "mixed_effects_ri":
        if groups_train is None:
            raise ValueError("mixed_effects_ri requires groups_train participant identifiers.")
        est = RandomInterceptMixedModel(
            alpha=float(params.get("alpha", 10.0)),
            max_iter=int(params.get("max_iter", 25)),
        )
        est.fit(Xt.to_numpy(dtype=float), y_arr, np.asarray(groups_train))
    else:
        raise AssertionError(f"Unhandled candidate: {candidate_name}")

    return FittedCandidate(
        candidate_name=candidate_name,
        params=dict(params),
        preprocessor=prep,
        estimator=est,
        ordinal_support=ord_sup,
        track=track,
        target_id=target_id,
        fold_id=fold_id,
    )


def save_and_verify_roundtrip(
    fitted: FittedCandidate,
    X_sample: pd.DataFrame,
    output_path: Path,
) -> dict[str, Any]:
    """Persist fitted candidate via joblib and verify reload prediction parity (E7)."""
    resolved = output_path.resolve()
    norm = str(resolved).replace("\\", "/")
    if "/datasets/recovery_performance/" in norm:
        raise PermissionError(f"Refusing to save model artifact inside datasets directory: {resolved}")
    resolved.parent.mkdir(parents=True, exist_ok=True)
    expected = fitted.predict(X_sample)
    joblib.dump(fitted, resolved)
    reloaded: FittedCandidate = joblib.load(resolved)
    actual = reloaded.predict(X_sample)
    max_abs_diff = float(np.max(np.abs(expected - actual))) if len(expected) else 0.0
    if max_abs_diff > 1e-10:
        raise AssertionError(
            f"Serialization round-trip mismatch for {fitted.candidate_name}: max_abs_diff={max_abs_diff}"
        )
    sha256 = hashlib.sha256(resolved.read_bytes()).hexdigest()
    return {
        "path": str(resolved),
        "sha256": sha256,
        "format": "joblib",
        "roundtrip_max_abs_diff": max_abs_diff,
        "roundtrip_status": "PASS",
    }
