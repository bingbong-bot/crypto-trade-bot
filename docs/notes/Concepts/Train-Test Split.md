---
tags: [crypto-trade-bot, concept]
---
# Train-Test Split
Tune settings on the oldest 75% of windows (TRAIN), judge only on the newest 25% (TEST), which were never used for tuning.
Prevents fooling ourselves: any rule can be fitted to look great on the past. A big TRAIN-vs-TEST gap = overfitting (see the [[Dashboard]] chart). Used by the [[Backtester]].
