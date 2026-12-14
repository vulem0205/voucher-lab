"""Fit the Gate 2 rules on retained train. Write models and V scores outside sync."""
import argparse
import io
import json
import os
import platform
import time
import warnings
from importlib.metadata import version
from pathlib import Path
from zipfile import ZipFile

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from audit.verify import ZIP_SHA256
from eda.prepare import HEADER, checksum, key_from_row, source
from eda.statistics import FEATURES, HASHES, load_verified, profiles

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ("primary", "logistic", "drop_pair", "restored")
PINS = {"docs/RESEARCH_DESIGN.md": "262e45bc0d2b82272929ca63798aa7aeb4dc172918283a8a0f4f483b4de2c7cf",
        "eda/requirements.txt": "f73e2bebfabd0a5669dd7c518fd5a25dbe3a3ae6acb94ed59959d5cf74120b2c"}


def environment():
    if any(checksum(ROOT / path) != digest for path, digest in PINS.items()):
        raise ValueError("Protocol or dependency file changed")
    libs = dict(line.split("==") for line in (ROOT/"eda/requirements.txt").read_text().splitlines())
    if platform.python_version() != "3.12.14" or any(version(k) != v for k, v in libs.items()):
        raise ValueError("Use the locked environment")
    if any(os.getenv(k + "_NUM_THREADS") != "2" for k in ("OPENBLAS", "OMP", "MKL")):
        raise ValueError("Set thread limits as in REPRODUCE.md")
    files = [*PINS, "specs/004-uplift/plan.md", "eda/statistics.py", "eda/prepare.py",
             "audit/verify.py", "uplift/fit.py"]
    return dict(python=platform.python_version(), platform=platform.platform(), packages=libs,
                threads=2, sha256={k: checksum(ROOT/k) for k in files})


def private_destination(folder):
    folder = folder.resolve()
    if folder.is_relative_to(ROOT) or any(p.lower().startswith("onedrive") for p in folder.parts):
        raise ValueError("Private unsynced folder required")
    return folder


def columns(name):
    if name not in VARIANTS:
        raise ValueError("Unexpected learner")
    return [c for c in FEATURES if name != "drop_pair" or c not in ("f43", "f44")]


def estimator(name):
    if name == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(
            penalty="l2", C=1., solver="newton-cholesky", max_iter=100, tol=1e-8))
    columns(name)
    return HistGradientBoostingClassifier(
        loss="log_loss", learning_rate=.05, max_iter=100, max_leaf_nodes=15,
        min_samples_leaf=100, l2_regularization=1., early_stopping=False, random_state=20261215)


def fit_pair(name, x, z, y):
    if set(np.unique(z)) != {0, 1} or not np.isfinite(x).all():
        raise ValueError("Invalid training inputs")
    models, info = [], []
    for arm in (0, 1):
        keep = z == arm
        if set(np.unique(y[keep])) != {0, 1}:
            raise ValueError("Missing outcome class in arm")
        obj = estimator(name)
        start = time.perf_counter()
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            obj.fit(x[keep], y[keep])
        elapsed = time.perf_counter() - start
        iterations = int(obj[-1].n_iter_[0] if name == "logistic" else obj.n_iter_)
        info.append(dict(n=int(keep.sum()), positives=int(y[keep].sum()),
                         seconds=elapsed, iterations=iterations))
        models.append(obj)
    return models, info


def predict_pair(pair, x):
    return np.stack([m.predict_proba(x)[:, 1] for m in pair])


def score_metrics(y, p):
    if not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Invalid predicted probabilities")
    return dict(n=len(y), positives=int(y.sum()), observed=y.mean(), predicted=p.mean(),
                bias=p.mean()-y.mean(), logloss=log_loss(y, p), brier=np.mean((p-y)**2),
                auc=roc_auc_score(y, p), ap=average_precision_score(y, p))


def matched_train(archive, keys):
    # Match on the raw bytes used for quarantine, never rounded float vectors.
    buf = io.BytesIO(HEADER + b"\n")
    buf.seek(0, 2)
    for _, line in source(archive, "train"):
        if key_from_row(line) in keys:
            buf.write(line)
    buf.seek(0)
    return pd.read_csv(buf, float_precision="round_trip")


def restore(train, archive, folder):
    if checksum(archive) != ZIP_SHA256 or checksum(folder/"V.csv") != HASHES["V"]:
        raise ValueError("Invalid source for sensitivity")
    with (folder/"V.csv").open("rb") as f:
        next(f)
        keys = {key_from_row(line) for line in f}
    with ZipFile(archive) as z:
        extra = matched_train(z, keys)
    combined = pd.concat([train, extra], ignore_index=True)
    if not combined.data_id.is_unique or len(extra) > 9807:
        raise ValueError("Restoration violates isolation")
    order = combined.data_id.str.slice(6).astype(int).argsort()
    return combined.iloc[order].reset_index(drop=True), dict(
        added=len(extra), profiles=len(extra[FEATURES].drop_duplicates()),
        positives=int(extra.label.sum()), treated=int(extra.is_treat.sum()))


def arrays(frame, name):
    return (np.ascontiguousarray(frame[columns(name)].values, dtype=float),
            frame.is_treat.values, frame.label.values)


def historical_check(train, folder):
    _, fold = profiles(folder/"train.csv")
    x, z, y = arrays(train, "primary")
    keep = fold != 0
    report = {}
    for name in ("primary", "logistic"):
        print("Historical holdout", name, flush=True)
        models, info = fit_pair(name, x[keep], z[keep], y[keep])
        for a, model in enumerate(models):
            test = (~keep) & (z == a)
            tx, ty = x[test], y[test]
            info[a]["holdout"] = score_metrics(ty, model.predict_proba(tx)[:, 1])
            prior = y[keep & (z == a)].mean()
            info[a]["constant"] = score_metrics(ty, np.full(len(ty), prior))
            if name == "primary":
                info[a]["stage_logloss"] = {
                    str(i): log_loss(ty, p[:, 1])
                    for i, p in enumerate(model.staged_predict_proba(tx), 1) if i % 25 == 0}
        report[name] = info
    return report


def save_npy(out, name, values):
    path = out / (name + ".npy")
    with path.open("xb") as f:
        np.save(f, values, allow_pickle=False)
    return checksum(path)


def run_fit(name, train, v, out):
    print("Full fit", name, len(train), flush=True)
    x, z, y = arrays(train, name)
    pair, info = fit_pair(name, x, z, y)
    vx, vz, vy = arrays(v, name)
    start = time.perf_counter()
    scores = predict_pair(pair, vx)
    seconds = time.perf_counter()-start
    path = out / (name + ".joblib")
    bundle = dict(models=pair, features=columns(name), variant=name)
    with path.open("xb") as f:
        joblib.dump(bundle, f, compress=3, protocol=5)
    # Reload only the artifact just produced by this process.
    saved = joblib.load(path)
    if saved["features"] != columns(name) or not np.array_equal(
            predict_pair(saved["models"], vx), scores):
        raise ValueError("Reload mismatch")
    for a in (0, 1):
        keep = vz == a
        p, actual = scores[a, keep], vy[keep]
        info[a]["validation"] = score_metrics(actual, p)
        info[a]["constant"] = score_metrics(actual, np.full(len(actual), y[z == a].mean()))
        bins = np.searchsorted(np.quantile(p, np.arange(1, 10)/10), p)
        info[a]["reliability"] = [dict(n=int(sum_mask.sum()), p=p[sum_mask].mean(),
                                      y=actual[sum_mask].mean())
                                  for j in np.unique(bins) if (sum_mask := bins == j).any()]
    return dict(arms=info, features=columns(name), score_seconds=seconds,
                bytes=path.stat().st_size, model_sha256=checksum(path),
                score_sha256=save_npy(out, name, scores), reload_equal=True)


def main():
    parser = argparse.ArgumentParser()
    for key in ("folder", "archive", "out"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    out = private_destination(args.out)
    summary = dict(environment=environment(), inputs=HASHES, archive=ZIP_SHA256,
                   hgb=estimator("primary").get_params(),
                   logistic=estimator("logistic")[-1].get_params(),
                   scaler=estimator("logistic")[0].get_params())
    if checksum(args.archive) != ZIP_SHA256:
        raise ValueError("Unexpected archive")
    out.mkdir(parents=True, exist_ok=False)
    print("Verifying development inputs", flush=True)
    train, v = (load_verified(args.folder, name) for name in ("train", "V"))
    summary["internal"] = historical_check(train, args.folder)
    summary["fits"] = {}
    for name in VARIANTS:
        if name == "restored":
            train, summary["restore"] = restore(train, args.archive, args.folder)
        summary["fits"][name] = run_fit(name, train, v, out)
        if name == "primary":
            start = time.perf_counter()
            x, z, _ = arrays(train, name)
            with warnings.catch_warnings():
                warnings.simplefilter("error", ConvergenceWarning)
                history = estimator("logistic").fit(x, z)
            pred = history.predict_proba(arrays(v, name)[0])[:, 1]
            summary["history"] = dict(seconds=time.perf_counter()-start,
                                      score_sha256=save_npy(out, "history", pred))
            del x, history
    with (out/"fit.json").open("x", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, allow_nan=False)
    print("All fits and reloads complete", checksum(out/"fit.json"), flush=True)


if __name__ == "__main__":
    main()
