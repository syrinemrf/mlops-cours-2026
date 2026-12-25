# Protocol: statistical reliability of automated MLOps decisions on small tabular data

Status: **frozen before any confirmatory run** (date and commit of this file in the repository history).
A pilot with seeds disjoint from the confirmatory seeds (replications 90000+) was used only to check run time and that each scenario produces the intended *true* difference (columns `true_*`); no gate, alarm or policy outcome of the pilot was examined.

## 1. Question

An automated MLOps pipeline takes three statistical decisions without a human: whether to **promote** a retrained model, whether a batch **drifts** (which triggers retraining), and whether an online **A/B test** concludes. On small tabular data, typical of HR analytics (1,470 employees, 294 test rows), how often are these decisions wrong, and do statistically calibrated rules do better, decision by decision and over the whole continuous-training loop?

The object of study is the pipeline of the companion repository (`src/promote.py`, `src/detect_drift.py`, `ab_test/`), reproduced exactly:
- promotion gate **G0**: challenger promoted if its test ROC AUC ≥ 0.70;
- drift rule **R0**: a column drifts if p < 0.05 (KS for numeric, chi-square for categorical) and PSI ≥ 0.25 (10 reference deciles, ε = 1e-4); the batch drifts if ≥ 10 % of columns drift; columns are the 27 predictors plus Age, Gender, MaritalStatus;
- model: standardized numeric + one-hot categorical, logistic regression C = 1, threshold 0.5 (1:1 costs);
- split 1,176 / 294.

## 2. Ground truth: semi-synthetic worlds

Covariates are rows of the real data set, resampled with weights; outcomes are drawn as y ~ Bernoulli(p*(x)) from a known probability, with the intercept set to the observed prevalence.
- **W-lr**: p* = the pipeline's logistic regression fitted on all rows (the pipeline model is well specified).
- **W-gbm**: p* = a gradient-boosting model fitted on all rows (HistGradientBoosting, 200 iterations, learning rate 0.05, 15 leaves, L2 = 1; p* clipped to [0.01, 0.99]); the pipeline model is misspecified.
- **Covariate shift** of strength s: row weights ∝ exp(s · score_cov(x)), p* unchanged.
- **Concept shift** of strength s: logit p* + s · score_concept(x), prevalence kept.
The two score directions are fixed in `core.SHIFT_DIR` (IBM: younger, lower-paid, more overtime workforce; overtime matters less, distance and years since promotion more).

True metrics of a model are computed on a fixed population of 60,000 resampled rows of the world, with expected labels (no label noise): true AUC (weighted by p* and 1 − p*) and true expected cost per profile at threshold 0.5.

Data sets: **IBM HR** (primary; SHA-256 checked) and **HR_comma_sep** (exact duplicates removed; 11,991 rows; exploratory replication).

## 3. Study A: promotion gates

Champion trained on 1,176 rows of W0. Challenger trained on 1,176 fresh rows under one of five scenarios:
- **S0** stationary;
- **S1** concept shift s = 0.8 (the challenger is truly better);
- **S2** covariate shift s = 1.0;
- **S3** faulty join: covariates of 30 % of training rows permuted among themselves;
- **S4** label loss: 50 % of departures recorded as stays.
Test set: n_test ∈ {150, 294, 600, 1200, 2400} fresh rows of the current world, shared by both models (paired).

Gates:
- **G0** (current): AUC_chal ≥ 0.70;
- **G1**: AUC_chal > AUC_champ;
- **G2**: AUC_chal ≥ AUC_champ + 0.01;
- **G3** (non-inferiority gate, in the spirit of the approval-error-control literature, Feng et al. 2021): G0 and the one-sided 95 % lower bound of AUC_chal − AUC_champ (paired DeLong) > −0.01 and the one-sided 95 % upper bound of the paired cost difference (per profile, z on paired differences) < 0.01;
- **G4** (proposed, superiority): G0 and the DeLong lower bound of AUC_chal − AUC_champ > 0.

Truth labels: a challenger is **harmful** if its true AUC is lower by more than 0.01 or its true cost is higher by more than 0.01 per profile; **beneficial** if not harmful and its true AUC is higher by more than 0.01 or its true cost lower by more than 0.01.

Replications: 1,000 per world on IBM, 500 on HR_comma_sep.

## 4. Study B: drift alarms

Reference: 1,176 training rows of W0 (the champion's training set); out-of-sample reference test: 294 rows of W0. Batch: n_batch ∈ {100, 294, 1000} rows of W1, with W1 ∈ {none, covariate 0.5, covariate 1.0, concept 0.5, concept 1.0}.

Rules:
- **R0** (current, above);
- **R1** (unlabelled, sample-size-aware PSI in the spirit of Yurdakul & Naranjo 2020): a column drifts if its PSI exceeds the 1 − 0.05/C quantile of its null distribution, PSI · n_ref·n_cur/(n_ref + n_cur) ~ χ²(k − 1) (Bonferroni over C columns), and PSI ≥ 0.10; the batch drifts if ≥ 10 % of columns drift;
- **R2** (unlabelled, performance estimation): expected cost under the champion's own probabilities (CBPE) on the batch minus on the reference test ≥ 0.02;
- **R3** (labelled, delayed labels): observed cost on the batch minus observed cost on the reference test ≥ 0.02 and one-sided z-test significant at 5 %.

Truth: **degradation** = true cost of the champion in W1 minus in W0; **retrainable regret** = true cost of the champion in W1 minus that of a model retrained on 1,176 fresh rows of W1.

Replications: 500 per world on IBM, 300 on HR_comma_sep.

## 5. Study C: A/B tests (exploratory)

Per-profile costs ~ Bernoulli(c_A), Bernoulli(c_B), design of `ab_test/experiment.yaml` (α = 0.05, power 0.80, minimum detectable effect 0.03, ≥ 14 days). Analyses: fixed horizon; daily peeking with a fixed-horizon z-test; mixture SPRT (always valid). Outcomes: type-I error under c_A = c_B and power at the MDE, for daily traffic {10, 50, 200} profiles per arm. Known results are expected (peeking inflates type-I error); this study is descriptive and not part of the confirmatory family.

## 6. Study D: the continuous-training loop

24 monthly cycles. Start: 1,470 labelled rows of W0 (1,176 train, 294 test), champion trained on them. Each month a cohort of 100 labelled rows of the current world arrives (labels assumed available at the end of the month; a limitation). Trajectories:
- **D0** stationary;
- **D1** abrupt concept shift (s = 1.0 from month 12);
- **D2** gradual concept shift (s = t/24);
- **D3** gradual covariate shift (s = t/24).
Pipeline bugs: each retraining is, independently with probability π ∈ {0, 0.2}, a faulty join (30 %).
Retraining always uses the 1,470 most recent labelled rows, split 1,176 / 294 at random; the new training set becomes the drift reference.

Policies:
- **P0** never retrain;
- **P1** current: R0 on the month's cohort; if alarm, retrain and gate G0;
- **P2** retrain every 3 months, gate G1;
- **P3** proposed: R1 on the cohort or R3 (cohort cost versus the current test set); if alarm, retrain and gate G3;
- **P4** retrain every 3 months, gate G3 (isolates the gate).

Outcomes per run: **bio-creep** (exploratory, after Feng, Emerson & Simon 2021: true AUC and true cost of the deployed model at month 24 minus those of the initial champion, in D0), mean monthly **regret** (true cost of the deployed model minus the Bayes cost min(p*, 1 − p*) in the current world), number of retrainings, promotions and **harmful promotions** (promoted model harmful relative to the model it replaces, in the current world, definition of Study A).

Replications: 300 per (world, trajectory, π) on IBM.

## 7. Confirmatory hypotheses (IBM HR, each in W-lr and W-gbm: 12 tests)

- **H1** (the problem): with harmful challengers (S3 and S4 pooled) at n_test = 294, G0 promotes them with probability > 0.5. Exact one-sided binomial test.
- **H2** (the fix): under the same conditions, G3 promotes them with probability < 0.25. Exact one-sided binomial test.
- **H3** (the price): with S1 at n_test = 294, G3 promotes the challenger with probability > 0.75. Exact one-sided binomial test.
- **H4** (drift): at n_batch = 294, over the shifted scenarios, among batches with true degradation ≥ 0.02, R3 alarms more often than R0. One-sided exact McNemar test.
- **H5** (loop, regret): with π = 0.2, trajectories pooled, mean regret of P3 < P1. One-sided paired t-test over runs.
- **H6** (loop, safety): with π = 0.2, trajectories pooled, harmful promotions per run of P3 < P1. One-sided paired sign test (exact) over runs.

The 12 p-values are corrected with Holm's procedure at α = 0.05. All other results (other test sizes, HR_comma_sep, Studies B and D descriptive tables, Study C, G1, G2, G4, R1, R2, P0, P2, P4) are exploratory.

## 8. Case study on the real pipeline

The gates are applied to the real decision that promoted v9 over v7, using both models' predictions on the real test set (294 rows); this illustrates the rules, it is not a test.

## 9. Amendment before confirmatory runs

Amendment 1 (second commit of this file, before any confirmatory run): after the literature search, the bio-creep outcome was added to Study D and the attributions of R1 and G3 to prior work were made explicit; hypotheses, rules, scenarios and replications are unchanged.

## 10. Deviations

Any deviation from this protocol will be reported in the paper with its reason.

## 11. Stage 2 (added after Stage 1 was complete and analysed; frozen before any Stage 2 confirmatory run)

An independent audit of the code and outputs of Stage 1 found two defects in Study D and several limits of the evidence. Stage 2 corrects the defects and widens the evidence. Stage 1 results stay in the repository unchanged and are reported as such.

**Defects found in Study D of Stage 1.**
1. *Test rows seen by the champion.* At each retraining the 1,470-row window was split at random, so the 294 test rows of the gate contained rows on which the champion had been trained. The champion is favoured on such rows, which biases every paired gate against the challenger (in a stationary check, the mean observed AUC difference was about −0.03 instead of 0). The promotion counts, the regret of the gated policies and the bio-creep result of Stage 1 are affected.
2. *Bayes cost.* The Bayes cost used to define regret was not weighted by the population of the month. Under covariate drift (D3) the level of regret was overstated by a constant; differences between policies and their tests are unaffected.
Also: the retraining seed contained the policy name, so the split and the bug draw differed across policies (only the data stream was common).

**Study D2: corrected loop** (`loop2.py`). Same worlds, trajectories, cohorts, window, rules and gates as Study D, with these changes:
- the test set of a gate is the 294 most recent rows of the window that the champion has not been trained on; the challenger is trained on the remaining 1,176 rows of the window;
- the Bayes cost is weighted by the month's population;
- the bug draw (faulty join, probability π) is common to all policies for a given run and month;
- policies: P0, P1 (R0 + G0), P1ct (R0 + G5), P2 (every 3 months + G1), P3 (R1 or R3, then G3), P4 (every 3 months + G3), and **P5 (shadow gate)**: every 3 months, if no candidate is pending, a challenger is trained on the whole window (1,470 rows, no test split); each following month the new labelled cohort, unseen by both models, is added to the comparison rows; the challenger is promoted as soon as G3's conditions hold on the accumulated rows at level 0.05/6 (Bonferroni over at most 6 looks) and dropped after 6 looks;
- fresh seeds (prefix `D2`), 300 runs per (world, trajectory) with π = 0.2 and 100 runs with π = 0, on IBM HR.

**Stage 2 confirmatory hypotheses** (IBM HR, π = 0.2, trajectories pooled, each in W-lr and W-gbm: 8 tests, Holm at 0.05, a family separate from Stage 1):
- **H5′** mean regret of P3 < P1 (one-sided paired t-test over runs);
- **H6′** harmful promotions per run of P3 < P1 (one-sided exact sign test);
- **H7** mean regret of P4 < P0: with a clean test set, scheduled retraining behind the paired gate beats never retraining (one-sided paired t-test);
- **H8** harmful promotions per run of P4 < P2: same schedule, paired gate against naive gate (one-sided exact sign test).
Everything else in Stage 2 is exploratory, including P1ct, P5, per-trajectory results and all analyses below.

**Study R: gates on real data with real labels** (`simsR.py`, exploratory). Data: Bank Marketing (OpenML 1461; call duration dropped), Default of Credit Card Clients (OpenML 42477), Adult (OpenML 1590; fnlwgt and education dropped), exact duplicates removed, SHA-256 checked. No outcome is simulated. Per replication the rows are permuted: 1,176 train the champion, other rows the challenger, 2,400 are nested test sets (150 to 2,400) and all remaining rows (more than 20,000) give the true AUC and cost. Scenarios: R0 stationary; R3 faulty join (30 %); R4 loss of 50 % of positives; R5 challenger trained on four times more rows. Same gates and truth definitions as Study A; 500 replications per data set.

**Study D2 on other data** (exploratory): the corrected loop in the W-gbm world built on each of the three data sets above (100 runs per trajectory, π = 0.2). Shift directions are set by a fixed rule (`core.auto_dirs`): covariate shift towards higher risk along the three numeric columns with the largest coefficients of the pipeline model; concept shift removes the effect of the strongest column and gives one to the two weakest.

**Re-analyses of Stage 1 outputs** (exploratory): Study A is rerun with the same seeds to store the standard error of the paired cost difference (all Stage 1 columns must be reproduced exactly); from it, G3 is recomputed with margins 0.01, 0.02 and 0.03 and without its cost condition. H4 is re-examined with the retrainable regret, instead of the degradation, as the target. Intervals are added to all reported proportions. Study C is re-run with peeking starting at day 14.

**Pilot.** Seeds 90000+ (disjoint from all confirmatory seeds) were used to check run times, to verify the corrected loop and to fix the design of P5 (6 looks rather than 3); policy outcomes of this pilot were examined, on W-lr only, 30 to 40 runs per trajectory. For Study R the pilot checked only the true differences produced by each scenario.
