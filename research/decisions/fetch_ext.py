"""Télécharge des jeux tabulaires réels depuis OpenML et les enregistre en CSV avec leur SHA-256."""

import hashlib
import os
import sys

from sklearn.datasets import fetch_openml

out = sys.argv[1]
SETS = {"german": 31, "bank": 1461, "taiwan": 42477, "adult": 1590}
for name, did in SETS.items():
    try:
        b = fetch_openml(
            data_id=did, as_frame=True, data_home=os.path.join(out, "cache"), parser="auto"
        )
        df = b.frame
        f = os.path.join(out, f"{name}.csv")
        df.to_csv(f, index=False, lineterminator="\n")
        with open(f, "rb") as fh:
            h = hashlib.sha256(fh.read()).hexdigest()
        print(
            name,
            did,
            df.shape,
            b.target_names,
            h,
            getattr(b, "details", {}).get("licence"),
            getattr(b, "details", {}).get("version"),
            flush=True,
        )
    except Exception as e:
        print(name, "ERR", repr(e)[:300], flush=True)
