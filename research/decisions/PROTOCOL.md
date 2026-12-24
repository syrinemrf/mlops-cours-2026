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
