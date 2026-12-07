"""Send bursts of chat requests and print the queue as it scales.

Run while port-forwarding the service and Prometheus:

    kubectl -n llm port-forward svc/qwen-small-predictor 8080:80
    kubectl -n monitoring port-forward svc/prometheus-operated 9090
    python scripts/burst.py --rps 6 --minutes 10
"""
import argparse
import json
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

LOCK = threading.Lock()
stats = {"sent": 0, "ok": 0, "err": 0}


def chat(base, model, max_tokens):
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": "Write a short paragraph about monsoon season in Bengaluru."}],
        "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(f"{base}/v1/chat/completions", data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            r.read()
        key = "ok"
    except Exception:
        key = "err"
    with LOCK:
        stats[key] += 1


def prom(base, q):
    url = f"{base}/api/v1/query?" + urllib.parse.urlencode({"query": q})
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            res = json.load(r)["data"]["result"]
        return float(res[0]["value"][1]) if res else 0.0
    except Exception:
        return float("nan")


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--endpoint", default="http://localhost:8080")
    cli.add_argument("--prom", default="http://localhost:9090")
    cli.add_argument("--model", default="Qwen/Qwen2.5-1.5B-Instruct")
    cli.add_argument("--rps", type=float, default=4)
    cli.add_argument("--minutes", type=float, default=5)
    cli.add_argument("--tokens", type=int, default=256)
    opt = cli.parse_args()

    end = time.time() + opt.minutes * 60
    next_report = time.time()
    with ThreadPoolExecutor(max_workers=256) as pool:
        while time.time() < end:
            pool.submit(chat, opt.endpoint, opt.model, opt.tokens)
            stats["sent"] += 1
            if time.time() >= next_report:
                waiting = prom(opt.prom, 'sum(vllm:num_requests_waiting{namespace="llm"})')
                replicas = prom(opt.prom, 'count(vllm:num_requests_running{namespace="llm"})')
                print(f"{time.strftime('%H:%M:%S')}  sent {stats['sent']:5}  ok {stats['ok']:5}  "
                      f"err {stats['err']:3}  waiting {waiting:5.0f}  replicas {replicas:.0f}", flush=True)
                next_report += 15
            time.sleep(1 / opt.rps)


if __name__ == "__main__":
    main()
