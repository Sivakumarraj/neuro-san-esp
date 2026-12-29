# Neuro-SAN integration boundary

The original ESP package pins neuro-san 0.7.5. Genome.to_hocon puts the front agent first and represents delegation through nested tool references. The model-based ESP runner and its provider settings are unchanged.

The exported 01003 network passed the SDK HOCON validator. The existing evaluator and optimizer registries passed validation separately. An in-process DirectAgentSessionFactory streamed the bundled chat_mock_llm_echo.hocon through scripts/smoke_inprocess.py with a mock model. The returned text matched ESP09-probe. The session required an initial tokenizer download. It was tested with outbound SDK connections blocked and local asynchronous loopback permitted.

The deterministic allocation workers use rule-based order selection. An exported HOCON network expresses topology and instructions. It does not implement those Python rules under a language model. We did not compare evolved and hand networks using live inference. General HOCON import, semantic equivalence and interoperability with later SDK releases remain unverified.

See [reproduction](research/REPRODUCTION_GUIDE.md) and [upstream snapshot notes](audit/UPSTREAM.md).
