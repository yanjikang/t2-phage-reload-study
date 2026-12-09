# Experimental protocol

- Platform measured: Windows, Intel Core i7-13650HX, CPU-only configuration with 2 inference threads, Ollama 0.40.13, one local Qwen2.5 3B model and a single model slot. Ollama model manifest digest: `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`. Synthetic prompts only.
- Baseline policy: a request confirmed while the model slot is occupied returns busy. That confirmation is closed. After generation completes, a new confirmation is required. This models precisely the observed busy-close behavior, not every behavior of the original runtime.
- Candidate policy: the durable controller records one approval with a bounded wait, does not reload an active model, and observes actual unload/load state before continuing after a controller exit. No other controller or client uses the isolated model instance.
- First round: three replicates per condition at 80 tokens. Replication: five per condition, at 48, 80, 112, 80, and 48 tokens; variant ordering is reversed on alternate rounds. The settings-lock check excludes a CPU/GPU-mixed pilot.
- Fault points: process exit after recording intent but before unload, after confirmed unload but before marking load pending, and after confirmed load but before the completion record. A new controller process reopens the same durable state. The backend and machine are not crashed, and the failure-free baseline is not used for a claim of stronger crash recovery.
- Pass criteria per trial: the in-flight request emits its full token budget and a terminal completion event; at most one approval in the candidate, two in the baseline; exactly one unload command and one load command; one observed model runner startup in the backend log, and genuine generated output afterwards. A controller retry after completion must not issue a second unload or load. Replay and revocation across trust boundaries are out of scope.
- Timing: total elapsed time covers first inference and the reload/verification sequence. The replication reports generation time and then elapsed time from completion of the foreground generation through recovery and the verification request; these are descriptive measurements of automated runs, not claims about user experience or fleet-level performance. Details not collected in the first pass are blank in its CSV rows.

## Related work

- [Agent Passport System (IETF Internet-Draft)](https://datatracker.ietf.org/doc/html/draft-pidlisnyi-aps-05): approval consumption at admission, not merely on request.
- [Idempotency Is Not Recovery (preprint)](https://arxiv.org/abs/2611.23353): broader fault injection and reconciliation of external agent actions.
- [SwapServeLLM, SC Workshops](https://doi.org/10.1145/3731599.3767354): model hot swapping for inference serving.
