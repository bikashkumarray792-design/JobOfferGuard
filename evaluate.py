"""Evaluate JobOfferGuard against an offer test dataset CSV."""

import argparse
from datetime import datetime
from pathlib import Path
import pandas as pd

from agent import verify_offer

LABEL_TO_VERDICT = {
    "legit": "Likely legit",
    "suspicious": "Likely scam",
    "legit_but_small": "Be careful",
}
VERDICTS = ["Likely legit", "Be careful", "Likely scam"]
REQUIRED_COLUMNS = {"id", "company_name", "website", "label", "offer_text"}


def validate_dataset(df: pd.DataFrame, csv_path: str) -> None:
    """Fail clearly on missing columns, empty data, unknown labels, or duplicate IDs."""
    missing = sorted(REQUIRED_COLUMNS - set(df.columns))
    if missing:
        raise ValueError(f"Dataset '{csv_path}' is missing required column(s): {', '.join(missing)}")

    if df.empty:
        raise ValueError(f"Dataset '{csv_path}' is empty.")

    if df["id"].duplicated().any():
        dups = df.loc[df["id"].duplicated(), "id"].tolist()
        raise ValueError(f"Dataset '{csv_path}' contains duplicate ID(s): {dups}")

    labels = df["label"].astype(str).str.strip()
    unknown = sorted(set(labels) - set(LABEL_TO_VERDICT.keys()))
    if unknown:
        raise ValueError(
            f"Dataset '{csv_path}' contains unknown label(s): {', '.join(unknown)}. "
            f"Allowed: {', '.join(LABEL_TO_VERDICT.keys())}"
        )


def compute_class_metrics(cm: pd.DataFrame) -> tuple[list[dict], float, float]:
    """Compute per-class Precision/Recall/F1, Macro F1, and Balanced Accuracy."""
    per_class = []
    recalls = []
    f1s = []

    for verdict in VERDICTS:
        tp = int(cm.loc[verdict, verdict])
        fp = int(cm[verdict].sum() - tp)
        fn = int(cm.loc[verdict].sum() - tp)

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

        support = int(cm.loc[verdict].sum())
        if support > 0:
            recalls.append(recall)
            f1s.append(f1)

        per_class.append(
            {
                "Verdict": verdict,
                "Support": support,
                "Precision": round(precision * 100, 1),
                "Recall": round(recall * 100, 1),
                "F1": round(f1 * 100, 1),
            }
        )

    macro_f1 = (sum(f1s) / len(f1s) * 100) if f1s else 0.0
    balanced_acc = (sum(recalls) / len(recalls) * 100) if recalls else 0.0
    return per_class, macro_f1, balanced_acc


def resolve_output_path(csv_path: str, out_path: str | None, overwrite: bool) -> Path:
    """Keep output separate from source dataset and avoid overwriting unless configured."""
    src = Path(csv_path).resolve()
    if out_path:
        target = Path(out_path)
    else:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = Path("evaluation_outputs") / f"results_{Path(csv_path).stem}_{ts}.csv"

    if target.resolve() == src:
        raise ValueError("Output path must be separate from the source dataset.")
    if target.exists() and not overwrite:
        raise FileExistsError(
            f"Output file '{target}' already exists. Pass --overwrite or a different --out path."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def main(csv_path: str = "offercheck_test_dataset.csv", out_path: str | None = None, overwrite: bool = False) -> None:
    df = pd.read_csv(csv_path).fillna("")
    validate_dataset(df, csv_path)
    target_out = resolve_output_path(csv_path, out_path, overwrite)

    rows = []
    for _, row in df.iterrows():
        label = str(row["label"]).strip()
        expected_verdict = LABEL_TO_VERDICT[label]
        res = verify_offer(
            company_name=str(row["company_name"]),
            website=str(row.get("website", "")),
            offer_text=str(row.get("offer_text", "")),
            recruiter_email=str(row.get("recruiter_email", "")),
        )
        predicted = res["verdict"]
        ev = res.get("evidence_sources", {})
        rows.append(
            {
                "id": row["id"],
                "company_name": row["company_name"],
                "label": label,
                "expected_verdict": expected_verdict,
                "predicted_verdict": predicted,
                "trust_score": res["trust_score"],
                "rule_score": res["score_breakdown"]["rule_score"],
                "llm_score": res["score_breakdown"]["llm_score"],
                "confidence": res["confidence"],
                "crustdata_status": ev.get("crustdata", {}).get("status", "unknown"),
                "olostep_status": ev.get("olostep", {}).get("status", "unknown"),
                "llm_status": ev.get("llm", {}).get("status", "unknown"),
                "domain_rep_status": res.get("domain_reputation", {}).get("status", "clean"),
                "salary_risk_level": res.get("salary_benchmark", {}).get("risk_level", "low"),
                "lang_professionalism": res.get("language_quality", {}).get("professionalism", 7.0),
                "lang_urgency_score": res.get("language_quality", {}).get("urgency_score", 0),
                "correct": predicted == expected_verdict,
                "red_flags": " | ".join(res["red_flags"]),
            }
        )

    out_df = pd.DataFrame(rows)
    out_df.to_csv(target_out, index=False)

    total = len(out_df)
    correct = int(out_df["correct"].sum())
    accuracy = (correct / total * 100) if total else 0.0
    dist = out_df["label"].value_counts().to_dict()

    print(f"\n=== JobOfferGuard Evaluation ({total} rows) ===")
    print(f"Dataset: {csv_path}")
    print(f"Class Distribution: {dist}")
    print(f"Accuracy: {correct}/{total} ({accuracy:.1f}%)\n")

    print("Confusion Matrix (rows=expected, cols=predicted):")
    cm = pd.crosstab(
        out_df["expected_verdict"],
        out_df["predicted_verdict"],
        rownames=["Expected"],
        colnames=["Predicted"],
    ).reindex(index=VERDICTS, columns=VERDICTS, fill_value=0)
    print(cm)

    per_class, macro_f1, balanced_acc = compute_class_metrics(cm)
    print("\nPer-Class Metrics (%):")
    print(pd.DataFrame(per_class).to_string(index=False))
    print(f"\nMacro F1: {macro_f1:.1f}% | Balanced Accuracy: {balanced_acc:.1f}%")

    false_positives = out_df[
        (out_df["label"] == "legit") & (out_df["predicted_verdict"] == "Likely scam")
    ]
    print(f"\nFalse Positives (legit flagged as Likely scam): {len(false_positives)}")
    if not false_positives.empty:
        print(false_positives[["id", "company_name", "trust_score", "red_flags"]].to_string(index=False))

    failures = out_df[~out_df["correct"]]
    print(f"\nAll Failures ({len(failures)}):")
    if not failures.empty:
        print(
            failures[["id", "company_name", "expected_verdict", "predicted_verdict", "trust_score"]].to_string(
                index=False
            )
        )
    print(f"\nSaved detailed results to {target_out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate JobOfferGuard on a labeled CSV dataset.")
    parser.add_argument("csv_path", nargs="?", default="offercheck_test_dataset.csv", help="Path to input CSV dataset")
    parser.add_argument("--out", default=None, help="Optional output CSV path (defaults to evaluation_outputs/...)")
    parser.add_argument("--overwrite", action="store_true", help="Allow overwriting an existing --out file")
    args = parser.parse_args()
    main(args.csv_path, out_path=args.out, overwrite=args.overwrite)
