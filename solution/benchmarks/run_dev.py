"""Score the running bot with the organisers' harness and keep the files. Usage: python benchmarks/run_dev.py v3

What the bot learned in earlier runs (terms, preferences) is cleared first, otherwise the self-improvement score would be inflated.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
name = sys.argv[1]
subprocess.run(["docker", "compose", "exec", "-T", "db", "psql", "-U", "postgres", "-d", "mednumtrust", "-qc",
                "TRUNCATE app.learned_terms, app.preferences, app.feedback, app.interactions"], cwd=ROOT / "solution", check=True)
subprocess.run([sys.executable, "eval/evaluate.py", "--questions", "eval/questions_dev.jsonl", "--config", "eval/eval_config.json",
                "--db", "data/hris/mednumtrust_hr.db", "--endpoint", "http://127.0.0.1:8000", "--team", name, "--out", "results/"],
               cwd=ROOT, check=True)
target = ROOT / "solution/benchmarks" / f"dev_{name}"
target.mkdir(exist_ok=True)
for f in (ROOT / "results").glob(f"{name}_*"):
    shutil.copy(f, target)
print("saved in", target)
