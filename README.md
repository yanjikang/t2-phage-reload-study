# T2-Phage Local Model Reload Study

An early, single-host research prototype. We compare two policies for reloading a busy local language model: close the first confirmation and ask again once idle, or preserve one confirmation and wait for idle.

**English** | [简体中文](README.zh-CN.md)

## Reproduce

Use Python 3.9+, Ollama, and a locally installed `qwen2.5:3b`. Verified on Windows with Ollama 0.40.13; the packaged runner uses the local binary on PATH or from `T2_OLLAMA_BIN`. If you keep models outside the default store, set Ollama's normal `OLLAMA_MODELS` environment variable. The test starts a separate loopback-only Ollama service; its access to cloud services is disabled. Do not run any other clients against the experiment's service. You may select an unused port with `T2_EXPERIMENT_PORT`.

```sh
python -B experiment.py validation-run 5
```

The five variants are baseline normal, candidate normal, and candidate with its controller process exiting before unload, after unload, or after load. A long generation reaches its first real token before a synthetic confirmation. Reload only happens after the generation finishes. The checks use real Ollama model availability and independently count loads from the server log. Replayed controller commands cannot trigger a second load under the scoped test conditions. Runs write local JSONL, SQLite records and logs; only sanitized CSV and aggregate data are published here.

## Data and limits

- [Validation rounds](validation-rows.csv): primary run (80 tokens) and replication (48, 80 and 112).
- [Replication summary](replication-summary.csv): confirmation counts, observed interruptions, extra starts, and post-generation recovery time in seconds (including the short verification probe).
- [Protocol and boundaries](METHOD.md): exact scope, failure points and prior work.

The baseline is a standalone reproduction of the observed busy-close policy, not a Linux end-to-end benchmark of T2-Phage OS. Controller process exits do not simulate Ollama itself crashing or machine power loss. The experiment used one model, one controller at a time, and one machine. Confirmation clicks are scripted; this is not a user study. No world-first or production-security claim.

Companion prototypes: [task lifecycle](https://github.com/yanjikang/t2-phage-task-lifecycle), [desktop status](https://github.com/yanjikang/t2-phage-task-status-demo), [Linux permissions](https://github.com/yanjikang/t2-phage-uid-demo).

[Real GitHub stars](https://github.com/yanjikang/t2-phage-reload-study/stargazers) · [MIT license](LICENSE)
