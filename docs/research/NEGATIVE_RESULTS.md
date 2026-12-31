# Findings that did not support the hypotheses

- In the historical simulation, none of the 12 guided pools contained a proposal with higher search fitness than the eventual winner at six-decimal resolution. Judging every rejected candidate after the fact did not show a winning search trajectory. See [comparisons](../../research/esp09/comparison.json).
- In allocation, guided choice failed to beat uniform panel expectation on average. The training-mean baseline had lower prediction error. The abstention rule rejected no decisions. The hand design had the highest observed accuracy.
- A more diverse panel increased rejections of better options. More candidate variation alone did not improve end performance.
- In the controlled recovery example, bad probability inputs caused a previously correct decision to fail. Repair costs and harmful interventions must both be counted.
