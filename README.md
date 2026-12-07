kserve-queue-autoscale
======================

Example of autoscaling a vLLM model on KServe by **queue depth** (`vllm:num_requests_waiting`) using KEDA, instead of CPU or GPU utilisation.

Why queue depth:
- a vLLM replica shows ~100% GPU whether it is lightly or badly overloaded, so utilisation can't tell you when to add a replica
- requests waiting in the scheduler are exactly the thing users feel as latency
- it reacts before TTFT goes bad, not after

What's here:
- `manifests/10-inferenceservice.yaml` - KServe InferenceService in RawDeployment mode running the vLLM OpenAI server, with a hostPath HF cache so warm nodes don't re-download weights
- `manifests/20-podmonitor.yaml` - Prometheus Operator scrape of vLLM's `/metrics`
- `manifests/30-scaledobject.yaml` - KEDA ScaledObject: add a replica when more than 8 requests are waiting per replica; scale up fast, scale down slowly
- `scripts/burst.py` - stdlib-only load generator that also prints queue depth and replica count from Prometheus every 15 s

Needs: a cluster with GPU nodes and the NVIDIA device plugin, KServe (raw deployment mode enabled), KEDA, and kube-prometheus-stack.

    make apply
    make watch                      # in another terminal
    python scripts/burst.py --rps 6 --minutes 10

Notes:
- I worked on queue-based autoscaling for model serving in my previous job. This is a from-scratch public example of the idea, written while studying, with none of that company's code.
- Scale-up is limited to one pod a minute because a new replica takes a while to load weights; adding three at once just gives you three cold pods.
- `threshold` is per replica (KEDA divides the query result by the current replica count). 8 suits a 1.5B model with `--max-num-seqs=32`; bigger models want a lower number.
- Deployment name `qwen-small-predictor` is what KServe generates in raw mode for this service; check yours with `kubectl -n llm get deploy`.
