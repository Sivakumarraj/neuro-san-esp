# Equal evaluations, different worker counts

All search arms see the same eight initial networks, then score eight additional networks on 24 cases per seed. Random samples unseen trees without replacement. Greedy tries a mutation of the best available parent. Evolution shuffles the best three parents, then takes the first feasible proposal. Guided ranks six proposals. Diverse changes the selection of those six. The earliest leader wins a score tie. The two fixed references have no search cost.

|Method|Solved / 576|Initial winners / 12|Search calls|Audit calls|Final calls|
|---|---:|---:|---:|---:|---:|
|Random|526|12|23064|0|3120|
|Greedy|526|11|23880|0|3120|
|Evolution|526|11|23520|0|3120|
|Guided|526|12|23472|112288|3120|
|Diverse|525|10|23568|118368|3120|
|Single worker|342|n/a|0|0|576|
|Hand design|529|n/a|0|0|3456|

Worker calls are deterministic function invocations. They are neither tokens nor billed requests. Each search has 384 case executions per seed. Each guided audit adds 1,792. The complete series took 3.57 s in the recorded environment excluding summary calculation and file writes. That wall time includes proposal generation, ranking, grading and diagnostics inside each seed. It is not a timing estimate for a deployed provider. [Raw results](../../experiments/allocation/summary.json).
