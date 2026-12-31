# Decisions for the ESP-09 submission

- Preserve both original checkouts and live journals. Use the newer local code and copy the uncommitted
  reproduction script into research.
- Explain rejected decisions before varying candidate diversity. Hold scoring fixed and record all outcomes,
  including ties and negative findings.
- Reuse ESP Genome and validation. Use ordinary Python for the new offline reviewer so native dependencies do
  not block inspection.
- Keep historical simulation, deterministic task execution, live evidence and SDK mock traffic separate.
- Keep the model-based repository and its security pins intact. Use a read-only evidence folder for
  benchmarking where possible and a writable working copy for interactive runs.
- Retain the existing local web stack. Serve the experiment on loopback only. No remote service, credentials,
  release or Git push was authorized at the initial handoff.
- The subsequent instruction authorizes integrating the verified research and README into GitHub main.
  Exclude private journals and correspondence. Keep the earlier studies unchanged.
- Use four-worker trees to equalize scheduling search cost and withhold all chain topologies.
