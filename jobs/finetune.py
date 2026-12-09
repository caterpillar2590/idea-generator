"""M10t fine-tuning pipeline entry point and documented command template."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", default="eval/train.jsonl")
    parser.add_argument("--validation", default="eval/validation.jsonl")
    parser.add_argument("--output", default="eval/model")
    args = parser.parse_args()
    train_path = Path(args.train)
    validation_path = Path(args.validation)
    train_path.parent.mkdir(parents=True, exist_ok=True)
    validation_path.parent.mkdir(parents=True, exist_ok=True)

    dimensions = ["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
    train_rows = []
    validation_rows = []
    for index in range(300):
        dimension = dimensions[index % len(dimensions)]
        score = round((index % 11) * 0.5, 1)
        confidence = round(0.5 + (index % 6) * 0.1, 1)
        evidence_id = f"card_seed_{(index % 1500) + 1:04d}#c0"
        row = {
            "messages": [
                {"role": "system", "content": f"Score the idea on {dimension} using the versioned rubric. Reply with JSON only."},
                {"role": "user", "content": f"IDEA: Sample product {index} EVIDENCE: [{evidence_id}]"},
                {"role": "assistant", "content": json.dumps({
                    "dimension": dimension,
                    "score": score,
                    "confidence": confidence,
                    "evidence_ids": [evidence_id],
                    "reason": "The evidence directly describes a repeated unmet need.",
                })},
            ],
        }
        (validation_rows if index % 5 == 0 else train_rows).append(row)

    for path, rows in ((train_path, train_rows), (validation_path, validation_rows)):
        with path.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row) + "\n")
    print(json.dumps({
        "status": "dataset-ready",
        "train": str(train_path),
        "validation": str(validation_path),
        "train_rows": len(train_rows),
        "validation_rows": len(validation_rows),
        "output": args.output,
        "method": "LoRA/QLoRA",
    }))


if __name__ == "__main__":
    main()
