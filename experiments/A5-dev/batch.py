"""A5-dev batch driver: runs run_classes.py jobs, at most 3 at a time (each job single-threaded, own time limit).
usage: uv run python experiments/A5-dev/batch.py <batch-name>"""
import subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).parent
NB = ["plant_naibbe_latin", "plant_naibbe_italian", "plant_naibbe_latin_s409", "plant_naibbe_italian_s409"]
L3 = "latin,italian,german"
B = {
 "a": [["plants", n, "--seg", s, "--read-langs", L3] for n in NB for s in ("oracle", "split2")],
 "f1": [["plants", n, "--seg", "split2", "--fold", "1", "--read-langs", L3] for n in NB],
 "c": [["plants", n, "--seg", s, "--read-langs", "latin,italian,german,english"] for n in ("plant_naibbe_german", "plant_naibbe_english") for s in ("oracle", "split2")],
 "d": [["plants", "plant_naibbe_latin_2dialect", "--seg", s] + x for s in ("oracle", "split2") for x in ([], ["--dialects"])],
 "e": [["nulls", n, "--read-langs", "latin,italian"] for n in ("null_line_shuffle", "null_glyph_markov", "null_token_bag")]
      + [["plants", f"plant_{f}_{l}", "--read-langs", l] for f in ("verbose", "homophonic", "nomenclator", "slotted") for l in ("latin", "italian")]
      + [["plants", "plant_naibbe_latin", "--shuffle-units", "--read-langs", "latin"]],
}
if __name__ == "__main__":
    jobs = [j for b in sys.argv[1].split(",") for j in B[b]]
    running = []
    logd = HERE / "logs"; logd.mkdir(exist_ok=True)
    while jobs or running:
        running = [(p, f) for p, f in running if p.poll() is None]
        while jobs and len(running) < 3:
            j = jobs.pop(0)
            name = "_".join(x.strip("-") for x in j[1:])[:120]
            f = open(logd / f"{name}.log", "w", encoding="utf-8")
            p = subprocess.Popen(["uv", "run", "python", str(HERE / "run_classes.py")] + j, stdout=f, stderr=subprocess.STDOUT)
            print("start", p.pid, j, flush=True)
            running.append((p, f))
        time.sleep(2)
    print("batch done", flush=True)
