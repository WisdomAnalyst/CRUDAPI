import json
import os
import pathlib
import urllib.error
import urllib.request
from datetime import date
from dotenv import load_dotenv
load_dotenv(pathlib.Path(__file__).resolve().parent.parent / ".env")

URL = os.getenv("EVAL_URL", "http://localhost:8000/classify")
PROMPT_VERSION = os.getenv("EVAL_PROMPT_VERSION", "classify-v1")
HERE = pathlib.Path(__file__).parent
cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))


def call(text):
    req = urllib.request.Request(
        URL,
        data=json.dumps({"text": text}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, r.headers.get("X-LLM-Source"), json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("X-LLM-Source"), json.loads(e.read() or b"{}")


rows = []
for c in cases:
    status, source, body = call(c["text"])
    # Count only real model answers. A stub or fallback must not pass the eval.
    from_model = status == 200 and source == "model"
    cat_ok = from_model and body.get("category") == c["expect_category"]
    urg_ok = from_model and body.get("urgency") == c["expect_urgency"]
    rows.append({
        "id": c["id"],
        "status": status,
        "source": source,
        "got_category": body.get("category"),
        "expect_category": c["expect_category"],
        "got_urgency": body.get("urgency"),
        "expect_urgency": c["expect_urgency"],
        "got_confidence": body.get("confidence"),
        "category_ok": cat_ok,
        "urgency_ok": urg_ok,
    })
    print(f"{c['id']:<14} {status} {source or '-':<9} "
          f"cat {body.get('category')!s:<8} (want {c['expect_category']:<8}) "
          f"{'PASS' if cat_ok else 'FAIL'}")

n = len(rows)
cat_score = sum(r["category_ok"] for r in rows)
urg_score = sum(r["urgency_ok"] for r in rows)
failures = [r["id"] for r in rows if not r["category_ok"]]

summary = {
    "date": date.today().isoformat(),
    "prompt_version": PROMPT_VERSION,
    "model": os.getenv("LLM_MODEL"),
    "category_correct": f"{cat_score}/{n}",
    "urgency_correct": f"{urg_score}/{n}",
    "category_failures": failures,
    "rows": rows,
}

out_dir = HERE / "results"
out_dir.mkdir(exist_ok=True)
out_file = out_dir / f"{date.today().isoformat()}-{PROMPT_VERSION}.json"
out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")

print(f"\nCategory: {cat_score}/{n}   Urgency: {urg_score}/{n}")
print(f"Failures: {failures or 'none'}")
print(f"Saved to {out_file}")