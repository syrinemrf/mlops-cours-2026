# Literature search: statistical reliability of automated MLOps decisions on small tabular data

Search date: 2026-12-24. Verification legend:
- **[V-pub]**: checked on the publisher page, Crossref or DBLP (DOI shown).
- **[V-arXiv]**: checked on arXiv (id, authors, abstract). Venue comes from the arXiv comment or the conference's own site, as noted.
- **[U]**: could not be fully verified. Do not cite without checking.

Notes come from abstracts, publisher pages and arXiv listings. Full texts were mostly not read, so check precise claims (formulas, numbers) in the papers before quoting them.

---

## Q1. Error rates of promotion gates, model selection on small test sets, champion/challenger comparisons

**Directly relevant and the strongest prior work: regulatory "automatic algorithmic change protocols" (Jean Feng and co-authors).**
- Feng, Emerson & Simon (2021), *Biometrics* 77(1):31-44, doi:10.1111/biom.13379, arXiv:1912.12413 [V-pub]. This is the closest prior work to the promotion-gate part of the plan. The paper treats repeated approval of model modifications as an **online hypothesis testing** problem, with an analogy to drug non-inferiority trials. It shows by simulation that naive policies, which approve whenever the new model is non-inferior on the data at hand, lead to **"bio-creep"**: gradual degradation through a chain of individually acceptable approvals. It proposes policies (aACP-BAC, aACP-BABR) built from alpha-investing, group-sequential and gate-keeping methods that control a "bad approval count". The setting is medical-device regulation, not MLOps pipelines. It has no drift trigger, no PSI/KS alarms and no A/B stage.
- Feng (2020), "Learning how to approve updates to machine learning algorithms in non-stationary settings", arXiv:2012.07278 [V-arXiv; no venue listed]. This extends the above to non-stationary data. It learns how "optimistic" the approval policy should be.
- Feng, Pennello, Petrick, Sahiner, Pirracchio & Gossmann (2022), "Sequential algorithmic modification with test data reuse", arXiv:2203.11377 [V-arXiv; a UCSF listing places it at UAI 2022 (PMLR 180), but this was not confirmed on the PMLR page, so U for venue]. It controls the error rate of **approving unacceptable modifications** when the **same test set is reused** across successive modifications. Methods: Bonferroni, alpha-recycling, sequentially rejective graphical procedures.
- Feng, Gossmann, Sahiner & Pirracchio (2022), JAMIA 29(5):841-852, doi:10.1093/jamia/ocab280 [V-pub]. Bayesian online recalibration and revision of clinical risk models. This is a related "safe update" line of work.

**Test-set reuse and adaptive overfitting**
- Dwork et al. (2015), "The reusable holdout", *Science* 349:636-638, doi:10.1126/science.aaa9375 [V-pub].
- Blum & Hardt (2015), "The Ladder: a reliable leaderboard for ML competitions", ICML 2015 [U, not checked].
- Recht, Roelofs, Schmidt & Shankar (2019), "Do ImageNet classifiers generalize to ImageNet?", arXiv:1902.10811 [V-arXiv; published at ICML 2019, PMLR 97, venue not separately checked].
- Roelofs, Shankar, Recht, Fridovich-Keil, Hardt, Miller & Schmidt (2019), "A meta-analysis of overfitting in machine learning", NeurIPS 32 [V on the NeurIPS proceedings page; author order differs between sources]. The authors find **little** adaptive overfitting across about 112 Kaggle competitions. This matters for positioning: those test sets are large. Our point is about **variance** on small test sets, not adaptivity.

**Variance of comparisons and statistical tests for classifiers**
- Dietterich (1998), *Neural Computation* 10(7):1895-1923, doi:10.1162/089976698300017197 [V-pub]. Type I error of tests that compare learners, such as McNemar and 5x2cv.
- Nadeau & Bengio (2003), *Machine Learning* 52:239-281, doi:10.1023/A:1024068626366 [V-pub]. Corrected resampled t-test.
- Bengio & Grandvalet (2004), *JMLR* 5:1089-1105, "No unbiased estimator of the variance of K-fold cross-validation" [U for the JMLR record, which was not checked; Crossref only found the 2005 book chapter "Bias in estimating the variance of K-fold CV", doi:10.1007/0-387-24555-3_5].
- Demšar (2006), *JMLR* 7:1-30 [V on the JMLR page].
- Bates, Hastie & Tibshirani (2024), "Cross-validation: what does it estimate and how well does it do it?", *JASA* 119(546):1434-1445, doi:10.1080/01621459.2023.2197686 [V-pub; published online 2023]. Naive CV confidence intervals undercover. They propose nested CV.
- Bouthillier et al. (2021), "Accounting for variance in machine learning benchmarks", arXiv:2103.03098 [V-arXiv; published in Proc. MLSys 2021, venue not separately checked]. Data sampling (the test split) is a dominant source of variance. They recommend randomising sources of variation and using a probability-of-improvement criterion. This directly supports the claim that "a single small test split makes 'A beats B' unreliable".
- Benavoli, Corani, Demšar & Zaffalon (2017), *JMLR* 18(77):1-36 [U, not checked]. Bayesian comparison with a region of practical equivalence (ROPE), which is relevant to the non-inferiority framing.

**AUC inference**
- DeLong, DeLong & Clarke-Pearson (1988), *Biometrics* 44(3):837-845, doi:10.2307/2531595 [V-pub].
- Hanley & McNeil (1982), *Radiology* 143(1):29-36, doi:10.1148/radiology.143.1.7063747 [V-pub]. Standard error of the AUC. With n of about 300 and around 50 positives (an attrition-like class balance), the SE of the AUC is roughly 0.04, so an absolute gate at 0.70 is decided largely by noise near the boundary. This is our own back-of-envelope arithmetic, to be confirmed in the simulation.
- Sun & Xu (2014), "Fast implementation of DeLong's algorithm", *IEEE Signal Processing Letters* 21(11):1389-1393 [U, Crossref query failed].

**ML production readiness and MLOps (context, not error rates)**
- Breck, Cai, Nielsen, Salib & Sculley (2017), "The ML test score", IEEE BigData 2017, pp. 1123-1132, doi:10.1109/BigData.2017.8258038 [V-pub]. A checklist that includes validating a model before serving. It gives no error-rate analysis.
- Sculley et al. (2015), "Hidden technical debt in ML systems", NeurIPS 28 [U, not checked].
- Kreuzberger, Kühl & Hirschl (2023), *IEEE Access* 11:31866-31879, doi:10.1109/ACCESS.2023.3262138 [V-pub]. Defines continuous training and automated triggers. It gives no statistics.
- Shankar, Garcia, Hellerstein & Parameswaran (2022), "Operationalizing machine learning: an interview study", arXiv:2209.09125 [V-arXiv]. Published as "'We have no idea how models will behave in production until production': How engineers operationalize ML", *Proc. ACM HCI* 8(CSCW1), 2024, doi:10.1145/3653697 [V-pub]. Practitioners describe alert fatigue from data-drift monitoring and ad hoc validation gates. This is qualitative motivation for our study.
- Paleyes, Urma & Lawrence (2022), *ACM Computing Surveys* 55(6), doi:10.1145/3533378 [V-pub].

**Conclusion for Q1.** The statistics of comparing two classifiers are well studied (Dietterich, Nadeau-Bengio, Bouthillier, Bates). So is the statistics of AUC (DeLong, Hanley-McNeil). Feng et al. already study the **error rate of automated approval of model updates**, including bio-creep and test reuse, in the medical-device setting. I found **no peer-reviewed paper that measures the error rate of the gates actually used in MLOps pipelines** (absolute threshold, or "beats the champion by a margin" on one small split). Practitioner GitHub repos and blogs discuss this, but they are not citable evidence.

---

## Q2. PSI: statistical properties and small-sample bias

- **Yurdakul & Naranjo (2020)**, "Statistical properties of the population stability index", *Journal of Risk Model Validation* 14(4):89-100, doi:10.21314/JRMV.2020.227 [V-pub, abstract only]. This is the key reference. According to the abstract, rule-of-thumb thresholds (0.10 and 0.25) are used "without reference to type I or type II error rates". The paper gives PSI's asymptotic distribution, whose mean and variance depend on the **number of bins and both sample sizes**, and it gives recommendations. A secondary source (the R package `scorecraft`) implements a "sample-size-adjusted critical value of Yurdakul and Naranjo" of the form (1/n + 1/m)·chi-square quantile. This was not confirmed in the full text.
- Mathematical fact, which we can state with our own derivation: PSI = Σ(p_i − q_i)·ln(p_i/q_i) = KL(p‖q) + KL(q‖p), i.e. the **Jeffreys (symmetrised KL) divergence** between binned distributions. Under H0 with B fixed bins and the standard delta-method argument, PSI ≈ (1/n + 1/m)·χ²_{B−1}. So E[PSI] ≈ (B−1)(1/n + 1/m), which means **PSI is biased upward in small samples** and its null quantiles shrink as n grows. Example: B = 10 and n = m = 300 give E ≈ 0.06 and a 95th percentile ≈ 0.11. With n = m = 100 the values are E ≈ 0.18 and a 95th percentile ≈ 0.34, which is already above 0.25 under no drift. Verify this numerically in the paper's simulation and cite Yurdakul & Naranjo for the asymptotics.
- **Potgieter, van Zyl, Schutte & Lombard**, "The Population Resemblance Statistic: a chi-square measure of fit for banking", arXiv:2307.11878 (v4, Dec 2025) [V-arXiv]. According to the arXiv comment it was accepted in *Annals of Operations Research* in December 2025. Volume and pages were not found [U]. They state explicitly that fixed PSI cut-offs **flag instability too often in small samples and too rarely in large ones**. They propose a Pearson chi-square-based statistic with sample-size- and bin-dependent critical values from the non-central chi-square. This is the closest prior work to our "sample-size-aware PSI threshold", so we must cite it and differentiate.
- **du Pisanie, Allison, Budde & Visagie (2023)**, "A critical review of existing and new population stability testing procedures in credit risk scoring", arXiv:2303.01227 [V-arXiv; a later journal version may exist, not checked]. Reviews PSI and goodness-of-fit tests (with their large-sample over-rejection) and proposes effect-size and overlap measures.
- **Taplin & Hunt (2019)**, "The population accuracy index: a new measure of population stability for model monitoring", *Risks* 7(2):53, doi:10.3390/risks7020053 [V-pub]. A stability measure that is tied to model output and accuracy rather than input distributions. This is relevant to Q3 as well.
- Singh (2026), "When drift detectors cry wolf: false alarm rates in continuous ML monitoring", arXiv:2607.17336, ICLR 2026 CAO workshop according to the arXiv comment [V-arXiv]. An empirical false-positive study of PSI, KS, MMD, LSDD and adversarial validation on Adult. It reports that PSI false alarms depend strongly on batch size and stabilise beyond about 200 samples, and that Bonferroni reduces false positives at the cost of sensitivity. It is a workshop paper, it does not link alarms to performance and it does not study retraining.
- Siddiqi, *Credit Risk Scorecards*, Wiley. Crossref lists doi:10.1002/9781119201731 (2012 reprint of the 2006 book). The author field was empty in Crossref, so the edition is [U]. It is the usual practitioner source for the 0.10/0.25 rule of thumb. I did not check which page.
- Wu & Olson (2010), "Enterprise risk management: coping with model risk in a large bank", *J. Operational Research Society* 61(2):179-190, doi:10.1057/jors.2008.144 [V-pub]. That it discusses PSI is [U]: I could not confirm it from the abstract, so do not cite it for PSI without checking.

**Conclusion for Q2.** The small-sample dependence of PSI is **known** (Yurdakul & Naranjo 2020; Potgieter et al. 2023/2025; du Pisanie et al. 2023). It is known in the credit-risk literature, but this literature is almost never cited in MLOps or drift-monitoring work, and none of it studies the **"PSI AND p-value AND ≥ 10 % of features"** composite rule or its effect on retraining. A sample-size-aware PSI threshold is therefore **not novel on its own**. Present it as importing a known correction into MLOps, and evaluate it inside the loop.

---

## Q3. Data drift versus performance degradation

- Rabanser, Günnemann & Lipton (2019), "Failing loudly: an empirical study of methods for detecting dataset shift", NeurIPS 2019, arXiv:1810.11953 [V-arXiv]. Univariate KS with Bonferroni on a reduced representation works well. They also note that detected shifts are **not always harmful**.
- Podkopaev & Ramdas (2022), "Tracking the risk of a deployed model and detecting harmful distribution shifts", ICLR 2022, arXiv:2110.06177 [V-arXiv]. Very relevant. They argue that one should alarm on **harmful** shifts (a rise in risk), not on any shift. They build sequential tests with time-uniform false alarm control using confidence sequences. This is the principled version of our "performance-relevant drift check", so we must cite it and position our work against it.
- Ginsberg, Liang & Krishnan (2023), "A learning based hypothesis test for harmful covariate shift" (Detectron), ICLR 2023, arXiv:2212.02742 [V-arXiv plus the ICLR virtual page]. Targets shifts that harm generalisation and works with very few test samples.
- Garg, Balakrishnan, Lipton, Neyshabur & Sedghi (2022), "Leveraging unlabeled data to predict out-of-distribution performance" (ATC), ICLR 2022, arXiv:2201.04234 [V-arXiv].
- Bayram, Ahmed & Kassler (2022), "From concept drift to model degradation: an overview on performance-aware drift detectors", *Knowledge-Based Systems* 245:108632, doi:10.1016/j.knosys.2022.108632, arXiv:2203.11070 [V-arXiv; DOI from a secondary listing, and the volume number is from memory, so check it on Crossref].
- Lu, Liu, Dong, Gu, Gama & Zhang (2019), "Learning under concept drift: a review", *IEEE TKDE* 31(12):2346-2363, doi:10.1109/TKDE.2018.2876857 [V-pub for the DOI; volume and pages from memory, since Crossref shows the 2018 early-access record].
- Gama, Žliobaitė, Bifet, Pechenizkiy & Bouchachia (2014), "A survey on concept drift adaptation", *ACM Computing Surveys* 46(4):44, doi:10.1145/2523813 [V-pub]. Distinguishes real from virtual drift: virtual (covariate-only) drift need not change the decision boundary.
- CBPE (NannyML): no peer-reviewed theory paper was found. Kivimäki, Białek, Kuberski & Nurminen, "Performance estimation in binary classification using calibrated confidence", arXiv:2505.05295 [V-arXiv preprint]. Use it only as a tool reference.
- Vaquet & Hinder (2026), "Does better drift detection always yield better models? An empirical study on stream learning", arXiv:2611.37631 [V-arXiv preprint, no venue]. Under mild drift, **false alarms and excessive updates degrade performance**, and passive adaptation does as well. This is close in spirit to our loop analysis, but it uses synthetic streams and online learners, with no promotion gate and no small-sample tabular batches.

**Conclusion for Q3.** The claim that "data drift ≠ performance degradation" is well supported (Gama 2014 on virtual drift; Rabanser 2019; Podkopaev & Ramdas 2022; Ginsberg 2023; Bayram 2022). Our contribution here should not be the observation itself. It should be the **quantification, on a common simulated world, of how often the standard composite PSI/KS rule triggers retrains when the champion's true risk has not changed**, and how this interacts with the gate.

---

## Q4. A/B testing: peeking, sequential and always-valid inference

- Johari, Koomen, Pekelis & Walsh (2017), "Peeking at A/B tests: why it matters, and what to do about it", KDD 2017, pp. 1517-1525, doi:10.1145/3097983.3097992 [V-pub]. Introduces the mSPRT.
- Johari, Koomen, Pekelis & Walsh (2022), "Always valid inference: continuous monitoring of A/B tests", *Operations Research* 70(3):1806-1821, doi:10.1287/opre.2021.2135 [V-pub].
- Howard, Ramdas, McAuliffe & Sekhon (2021), "Time-uniform, nonparametric, nonasymptotic confidence sequences", *Annals of Statistics* 49(2):1055-1080, doi:10.1214/20-AOS1991 [V-pub].
- Kohavi, Tang & Xu (2020), *Trustworthy Online Controlled Experiments*, Cambridge University Press, doi:10.1017/9781108653985 [V-pub].
- Deng, Xu, Kohavi & Walker (2013), "Improving the sensitivity of online controlled experiments by utilizing pre-experiment data" (CUPED), WSDM 2013, pp. 123-132, doi:10.1145/2433396.2433413 [V-pub].

**Conclusion for Q4.** Peeking inflation and its fixes (mSPRT, confidence sequences, group-sequential designs) are **fully established**. Our contribution is only to apply them to champion/challenger traffic with small daily volumes and to measure their effect inside the loop. This part is not novel as a method.

---

## Q5. Continuous training and retraining policies

- Žliobaitė, Budka & Stahl (2015), "Towards cost-sensitive adaptation: when is it worth updating your predictive model?", *Neurocomputing* 150:240-249, doi:10.1016/j.neucom.2014.05.084 [V-pub]. Return on investment of model updates.
- Mallick, Hsieh, Arzani & Joshi (2022), "Matchmaker: data drift mitigation in machine learning for large-scale systems", Proc. MLSys 4 (2022) [V on the MLSys proceedings page]. Even frequent retraining left accuracy drops of up to 40 % in production. They propose choosing a model per test point.
- Mahadevan & Mathioudakis (2023), "Cost-effective retraining of machine learning models" (CARA), arXiv:2310.04216 [V-arXiv; journal version not found, U].
- Regol, Schwinn, Sprague, Coates & Markovich (2025), "When to retrain a machine learning model", ICML 2025, arXiv:2505.14903 [V-arXiv plus the ICML 2025 virtual poster page]. They note explicitly that deploying a new model carries risk. They forecast performance with uncertainty to schedule retraining.
- Vovk, Petej, Nouretdinov, Ahlberg, Carlsson & Gammerman (2021), "Retrain or not retrain: conformal test martingales for change-point detection", arXiv:2102.10439 [V-arXiv; published at COPA 2021, PMLR 152, venue not checked]. Valid retrain triggers.
- Dasari (2026), "When to retrain: an empirical study of retraining policies for streaming ML under concept drift, budget, and latency constraints", arXiv:2608.19488 [V-arXiv preprint]. Compares periodic, error-threshold and ADWIN-triggered retraining. It has no promotion gate and no error-rate control.
- Sadeghian, Shafaei, Hadibeik & Khalaj (2026), "Retrain, alert, or rollback? A three-response decision framework for production ML under concept drift", arXiv:2611.02251 [V-arXiv preprint, submitted to DMKD]. Closest to an end-to-end loop: it has a drift trigger, label availability, measured degradation, a two-stage canary before promotion, and 13 streams including semi-synthetic ones with known drift onsets. It reports retrains before the true onset, but as counts and utility, **not as error rates of the individual statistical decisions**. It has no small-sample analysis and does not evaluate PSI.
- Chakraborty, Das, Shah, Gupta & Gary (2026), "TIMEGATE: sustainable time-boxed promotion gates for continual ML adaptation under resource constraints", arXiv:2605.29183 [V-arXiv preprint]. Promotion gates under compute budgets on Adult. It reports "no silent mis-promotions" in a 100-cycle simulation. It lists sequential testing for gates as future work.
- Katalay, Dimandja & Masakuna (2025), arXiv:2512.11541 [V-arXiv preprint, "preliminary results"]. A multi-criteria statistical drift trigger in an automated MLOps retraining pipeline. It reports no error rates.
- Harmful updates and "negative flips": Bansal et al. (2019), AAAI 33:2429-2437, doi:10.1609/aaai.v33i01.33012429 [V-pub]; Yan et al. (2021), "Positive-congruent training: towards regression-free model updates", CVPR 2021, pp. 14294-14303, doi:10.1109/CVPR46437.2021.01407 [V-pub]. Both show that a model update can hurt even when aggregate accuracy improves. This is useful context for the definition of a "harmful promotion".

---

## Q6. Has the end-to-end study already been done?

Targeted searches covered: end-to-end error rates of a drift → retrain → gate → promote loop with ground truth; "harmful promotion" or "false retrain" rates; champion/challenger false promotion on small test sets; MLOps gate simulation. I found **no paper** that:
1. instantiates the **actual default rules** used in MLOps tooling (an absolute AUC threshold or a margin gate on a single split; per-feature KS/χ² p < 0.05 AND PSI ≥ 0.25 with a 10 % share rule; fixed-horizon A/B with peeking);
2. in **semi-synthetic worlds with known true risk** of champion and challenger;
3. on **small tabular data** (hundreds of test rows);
4. reports **per-decision error rates** (false/missed promotion, false/missed drift alarm, A/B type I under peeking) **and loop-level outcomes** (harmful promotions, useless retrains);
5. and compares them with corrected rules.

What exists nearby:
- **Feng, Emerson & Simon 2021 (Biometrics)** and **Feng et al. 2022 (test data reuse)** study error control of repeated automated update approvals, including bio-creep and online hypothesis testing. They give the theory and simulation for the **gate** part, but in a regulatory setting with no drift trigger, no PSI and no A/B stage. Our gate correction (paired bootstrap or DeLong non-inferiority) is a simpler, fixed-test instance of what they formalise. The bio-creep concept from that work **should be measured in our loop** (cumulative degradation through repeated non-inferior promotions).
- **Podkopaev & Ramdas 2022** give the principled **harmful-shift** alarm. Our "performance-relevant drift check" must be compared against it, or explicitly built as a simplified version of it.
- **Potgieter et al. (2023/2025)** and **Yurdakul & Naranjo 2020** give the **sample-size-aware PSI** threshold.
- **Sadeghian et al. 2026, Vaquet & Hinder 2026, Dasari 2026** (all preprints) evaluate retraining loops or trigger quality versus model quality, on streams. They do not compute decision-level error rates under small-n test sets, and they do not include a statistical promotion gate or A/B stage.
- **Singh 2026** (workshop) gives detector false-alarm rates versus batch size, without the loop.

---

## Verified BibTeX

```bibtex
@article{feng2021biocreep,
  author  = {Feng, Jean and Emerson, Scott and Simon, Noah},
  title   = {Approval policies for modifications to machine learning-based software as a medical device: A study of bio-creep},
  journal = {Biometrics}, year = {2021}, volume = {77}, number = {1}, pages = {31--44},
  doi     = {10.1111/biom.13379}
}
@misc{feng2022testreuse,
  author = {Feng, Jean and Pennello, Gene and Petrick, Nicholas and Sahiner, Berkman and Pirracchio, Romain and Gossmann, Alexej},
  title  = {Sequential algorithmic modification with test data reuse},
  year   = {2022}, eprint = {2203.11377}, archivePrefix = {arXiv},
  note   = {UAI 2022 venue not verified}
}
@misc{feng2020l2a,
  author = {Feng, Jean},
  title  = {Learning how to approve updates to machine learning algorithms in non-stationary settings},
  year   = {2020}, eprint = {2012.07278}, archivePrefix = {arXiv}
}
@article{feng2022jamia,
  author  = {Feng, Jean and Gossmann, Alexej and Sahiner, Berkman and Pirracchio, Romain},
  title   = {Bayesian logistic regression for online recalibration and revision of risk prediction models with performance guarantees},
  journal = {Journal of the American Medical Informatics Association}, year = {2022}, volume = {29}, number = {5}, pages = {841--852},
  doi     = {10.1093/jamia/ocab280}
}
@article{dwork2015reusable,
  author  = {Dwork, Cynthia and Feldman, Vitaly and Hardt, Moritz and Pitassi, Toniann and Reingold, Omer and Roth, Aaron},
  title   = {The reusable holdout: Preserving validity in adaptive data analysis},
  journal = {Science}, year = {2015}, volume = {349}, number = {6248}, pages = {636--638},
  doi     = {10.1126/science.aaa9375}
}
@misc{recht2019imagenet,
  author = {Recht, Benjamin and Roelofs, Rebecca and Schmidt, Ludwig and Shankar, Vaishaal},
  title  = {Do {ImageNet} Classifiers Generalize to {ImageNet}?},
  year   = {2019}, eprint = {1902.10811}, archivePrefix = {arXiv},
  note   = {ICML 2019}
}
@inproceedings{roelofs2019meta,
  author    = {Roelofs, Rebecca and Shankar, Vaishaal and Recht, Benjamin and Fridovich-Keil, Sara and Hardt, Moritz and Miller, John and Schmidt, Ludwig},
  title     = {A Meta-Analysis of Overfitting in Machine Learning},
  booktitle = {Advances in Neural Information Processing Systems 32 (NeurIPS 2019)}, year = {2019}
}
@article{dietterich1998,
  author  = {Dietterich, Thomas G.},
  title   = {Approximate Statistical Tests for Comparing Supervised Classification Learning Algorithms},
  journal = {Neural Computation}, year = {1998}, volume = {10}, number = {7}, pages = {1895--1923},
  doi     = {10.1162/089976698300017197}
}
@article{nadeau2003,
  author  = {Nadeau, Claude and Bengio, Yoshua},
  title   = {Inference for the Generalization Error},
  journal = {Machine Learning}, year = {2003}, volume = {52}, pages = {239--281},
  doi     = {10.1023/A:1024068626366}
}
@article{demsar2006,
  author  = {Dem{\v{s}}ar, Janez},
  title   = {Statistical Comparisons of Classifiers over Multiple Data Sets},
  journal = {Journal of Machine Learning Research}, year = {2006}, volume = {7}, pages = {1--30}
}
@article{bates2024cv,
  author  = {Bates, Stephen and Hastie, Trevor and Tibshirani, Robert},
  title   = {Cross-Validation: What Does It Estimate and How Well Does It Do It?},
  journal = {Journal of the American Statistical Association}, year = {2024}, volume = {119}, number = {546}, pages = {1434--1445},
  doi     = {10.1080/01621459.2023.2197686}
}
@misc{bouthillier2021variance,
  author = {Bouthillier, Xavier and Delaunay, Pierre and Bronzi, Mirko and Trofimov, Assya and Nichyporuk, Brennan and Szeto, Justin and Sepah, Naz and Raff, Edward and Madan, Kanika and Voleti, Vikram and Kahou, Samira Ebrahimi and Michalski, Vincent and Serdyuk, Dmitriy and Arbel, Tal and Pal, Chris and Varoquaux, Ga{\"e}l and Vincent, Pascal},
  title  = {Accounting for Variance in Machine Learning Benchmarks},
  year   = {2021}, eprint = {2103.03098}, archivePrefix = {arXiv},
  note   = {Proc. MLSys 2021; author list beyond the first seven taken from memory, check}
}
@article{delong1988,
  author  = {DeLong, Elizabeth R. and DeLong, David M. and Clarke-Pearson, Daniel L.},
  title   = {Comparing the Areas under Two or More Correlated Receiver Operating Characteristic Curves: A Nonparametric Approach},
  journal = {Biometrics}, year = {1988}, volume = {44}, number = {3}, pages = {837--845},
  doi     = {10.2307/2531595}
}
@article{hanley1982,
  author  = {Hanley, James A. and McNeil, Barbara J.},
  title   = {The meaning and use of the area under a receiver operating characteristic ({ROC}) curve},
  journal = {Radiology}, year = {1982}, volume = {143}, number = {1}, pages = {29--36},
  doi     = {10.1148/radiology.143.1.7063747}
}
@inproceedings{breck2017mltestscore,
  author    = {Breck, Eric and Cai, Shanqing and Nielsen, Eric and Salib, Michael and Sculley, D.},
  title     = {The {ML} test score: A rubric for {ML} production readiness and technical debt reduction},
  booktitle = {2017 IEEE International Conference on Big Data}, year = {2017}, pages = {1123--1132},
  doi       = {10.1109/BigData.2017.8258038}
}
@article{kreuzberger2023mlops,
  author  = {Kreuzberger, Dominik and K{\"u}hl, Niklas and Hirschl, Sebastian},
  title   = {Machine Learning Operations ({MLOps}): Overview, Definition, and Architecture},
  journal = {IEEE Access}, year = {2023}, volume = {11}, pages = {31866--31879},
  doi     = {10.1109/ACCESS.2023.3262138}
}
@article{shankar2024operationalizing,
  author  = {Shankar, Shreya and Garcia, Rolando and Hellerstein, Joseph M. and Parameswaran, Aditya G.},
  title   = {``We Have No Idea How Models will Behave in Production until Production'': How Engineers Operationalize Machine Learning},
  journal = {Proceedings of the ACM on Human-Computer Interaction}, year = {2024}, volume = {8}, number = {CSCW1}, pages = {1--34},
  doi     = {10.1145/3653697}, note = {Preprint: arXiv:2209.09125}
}
@article{paleyes2022challenges,
  author  = {Paleyes, Andrei and Urma, Raoul-Gabriel and Lawrence, Neil D.},
  title   = {Challenges in Deploying Machine Learning: A Survey of Case Studies},
  journal = {ACM Computing Surveys}, year = {2022}, volume = {55}, number = {6}, pages = {1--29},
  doi     = {10.1145/3533378}
}
@article{yurdakul2020psi,
  author  = {Yurdakul, Bilal and Naranjo, Joshua},
  title   = {Statistical properties of the population stability index},
  journal = {Journal of Risk Model Validation}, year = {2020}, volume = {14}, number = {4}, pages = {89--100},
  doi     = {10.21314/JRMV.2020.227}
}
@misc{potgieter2023prs,
  author = {Potgieter, Nelis and van Zyl, Corli and Schutte, W. D. and Lombard, Fred},
  title  = {The Population Resemblance Statistic: A Chi-Square Measure of Fit for Banking},
  year   = {2023}, eprint = {2307.11878}, archivePrefix = {arXiv},
  note   = {Accepted in Annals of Operations Research (Dec 2025) per arXiv comment}
}
@misc{dupisanie2023psi,
  author = {du Pisanie, Johan and Allison, James and Budde, Christian and Visagie, Jaco},
  title  = {A critical review of existing and new population stability testing procedures in credit risk scoring},
  year   = {2023}, eprint = {2303.01227}, archivePrefix = {arXiv}
}
@article{taplin2019pai,
  author  = {Taplin, Ross and Hunt, Clive},
  title   = {The Population Accuracy Index: A New Measure of Population Stability for Model Monitoring},
  journal = {Risks}, year = {2019}, volume = {7}, number = {2}, pages = {53},
  doi     = {10.3390/risks7020053}
}
@misc{singh2026cry,
  author = {Singh, Raj Shekhar},
  title  = {When Drift Detectors cry Wolf: False Alarm Rates in continuous {ML} Monitoring},
  year   = {2026}, eprint = {2607.17336}, archivePrefix = {arXiv},
  note   = {ICLR 2026 CAO workshop}
}
@misc{rabanser2019failing,
  author = {Rabanser, Stephan and G{\"u}nnemann, Stephan and Lipton, Zachary C.},
  title  = {Failing Loudly: An Empirical Study of Methods for Detecting Dataset Shift},
  year   = {2019}, eprint = {1810.11953}, archivePrefix = {arXiv}, note = {NeurIPS 2019}
}
@misc{podkopaev2022tracking,
  author = {Podkopaev, Aleksandr and Ramdas, Aaditya},
  title  = {Tracking the risk of a deployed model and detecting harmful distribution shifts},
  year   = {2021}, eprint = {2110.06177}, archivePrefix = {arXiv}, note = {ICLR 2022}
}
@misc{ginsberg2023detectron,
  author = {Ginsberg, Tom and Liang, Zhongyuan and Krishnan, Rahul G.},
  title  = {A Learning Based Hypothesis Test for Harmful Covariate Shift},
  year   = {2022}, eprint = {2212.02742}, archivePrefix = {arXiv}, note = {ICLR 2023}
}
@misc{garg2022atc,
  author = {Garg, Saurabh and Balakrishnan, Sivaraman and Lipton, Zachary C. and Neyshabur, Behnam and Sedghi, Hanie},
  title  = {Leveraging Unlabeled Data to Predict Out-of-Distribution Performance},
  year   = {2022}, eprint = {2201.04234}, archivePrefix = {arXiv}, note = {ICLR 2022}
}
@article{bayram2022performance,
  author  = {Bayram, Firas and Ahmed, Bestoun S. and Kassler, Andreas},
  title   = {From concept drift to model degradation: An overview on performance-aware drift detectors},
  journal = {Knowledge-Based Systems}, year = {2022}, volume = {245}, pages = {108632},
  doi     = {10.1016/j.knosys.2022.108632}, note = {arXiv:2203.11070; volume to re-check}
}
@article{lu2019drift,
  author  = {Lu, Jie and Liu, Anjin and Dong, Fan and Gu, Feng and Gama, Jo{\~a}o and Zhang, Guangquan},
  title   = {Learning under Concept Drift: A Review},
  journal = {IEEE Transactions on Knowledge and Data Engineering}, year = {2019}, volume = {31}, number = {12}, pages = {2346--2363},
  doi     = {10.1109/TKDE.2018.2876857}
}
@article{gama2014survey,
  author  = {Gama, Jo{\~a}o and {\v{Z}}liobait{\.e}, Indr{\.e} and Bifet, Albert and Pechenizkiy, Mykola and Bouchachia, Abdelhamid},
  title   = {A survey on concept drift adaptation},
  journal = {ACM Computing Surveys}, year = {2014}, volume = {46}, number = {4}, pages = {44:1--44:37},
  doi     = {10.1145/2523813}
}
@misc{kivimaki2025cbpe,
  author = {Kivim{\"a}ki, Juhani and Bia{\l}ek, Jakub and Kuberski, Wojtek and Nurminen, Jukka K.},
  title  = {Performance Estimation in Binary Classification Using Calibrated Confidence},
  year   = {2025}, eprint = {2505.05295}, archivePrefix = {arXiv}
}
@misc{vaquet2026better,
  author = {Vaquet, Valerie and Hinder, Fabian},
  title  = {Does Better Drift Detection Always Yield Better Models? An Empirical Study on Stream Learning},
  year   = {2026}, eprint = {2611.37631}, archivePrefix = {arXiv}
}
@inproceedings{johari2017peeking,
  author    = {Johari, Ramesh and Koomen, Pete and Pekelis, Leonid and Walsh, David},
  title     = {Peeking at {A/B} Tests: Why it matters, and what to do about it},
  booktitle = {Proceedings of the 23rd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining}, year = {2017}, pages = {1517--1525},
  doi       = {10.1145/3097983.3097992}
}
@article{johari2022always,
  author  = {Johari, Ramesh and Koomen, Pete and Pekelis, Leonid and Walsh, David},
  title   = {Always Valid Inference: Continuous Monitoring of {A/B} Tests},
  journal = {Operations Research}, year = {2022}, volume = {70}, number = {3}, pages = {1806--1821},
  doi     = {10.1287/opre.2021.2135}
}
@article{howard2021cs,
  author  = {Howard, Steven R. and Ramdas, Aaditya and McAuliffe, Jon and Sekhon, Jasjeet},
  title   = {Time-uniform, nonparametric, nonasymptotic confidence sequences},
  journal = {The Annals of Statistics}, year = {2021}, volume = {49}, number = {2}, pages = {1055--1080},
  doi     = {10.1214/20-AOS1991}
}
@book{kohavi2020trustworthy,
  author    = {Kohavi, Ron and Tang, Diane and Xu, Ya},
  title     = {Trustworthy Online Controlled Experiments: A Practical Guide to {A/B} Testing},
  publisher = {Cambridge University Press}, year = {2020},
  doi       = {10.1017/9781108653985}
}
@inproceedings{deng2013cuped,
  author    = {Deng, Alex and Xu, Ya and Kohavi, Ron and Walker, Toby},
  title     = {Improving the sensitivity of online controlled experiments by utilizing pre-experiment data},
  booktitle = {Proceedings of the Sixth ACM International Conference on Web Search and Data Mining (WSDM)}, year = {2013}, pages = {123--132},
  doi       = {10.1145/2433396.2433413}
}
@article{zliobaite2015cost,
  author  = {{\v{Z}}liobait{\.e}, Indr{\.e} and Budka, Marcin and Stahl, Frederic},
  title   = {Towards cost-sensitive adaptation: When is it worth updating your predictive model?},
  journal = {Neurocomputing}, year = {2015}, volume = {150}, pages = {240--249},
  doi     = {10.1016/j.neucom.2014.05.084}
}
@inproceedings{mallick2022matchmaker,
  author    = {Mallick, Ankur and Hsieh, Kevin and Arzani, Behnaz and Joshi, Gauri},
  title     = {Matchmaker: Data Drift Mitigation in Machine Learning for Large-Scale Systems},
  booktitle = {Proceedings of Machine Learning and Systems (MLSys)}, year = {2022}, volume = {4}
}
@misc{mahadevan2023cara,
  author = {Mahadevan, Ananth and Mathioudakis, Michael},
  title  = {Cost-Effective Retraining of Machine Learning Models},
  year   = {2023}, eprint = {2310.04216}, archivePrefix = {arXiv}
}
@misc{regol2025retrain,
  author = {Regol, Florence and Schwinn, Leo and Sprague, Kyle and Coates, Mark and Markovich, Thomas},
  title  = {When to retrain a machine learning model},
  year   = {2025}, eprint = {2505.14903}, archivePrefix = {arXiv}, note = {ICML 2025}
}
@misc{vovk2021retrain,
  author = {Vovk, Vladimir and Petej, Ivan and Nouretdinov, Ilia and Ahlberg, Ernst and Carlsson, Lars and Gammerman, Alex},
  title  = {Retrain or not retrain: Conformal test martingales for change-point detection},
  year   = {2021}, eprint = {2102.10439}, archivePrefix = {arXiv}
}
@misc{sadeghian2026rar,
  author = {Sadeghian, Ali and Shafaei, Alireza and Hadibeik, Hamid and Khalaj, Babak Hossein},
  title  = {Retrain, Alert, or Rollback? A Three-Response Decision Framework for Production {ML} Under Concept Drift},
  year   = {2026}, eprint = {2611.02251}, archivePrefix = {arXiv}
}
@misc{dasari2026retrain,
  author = {Dasari, Sawan},
  title  = {When to Retrain: An Empirical Study of Retraining Policies for Streaming {ML} Under Concept Drift, Budget, and Latency Constraints},
  year   = {2026}, eprint = {2608.19488}, archivePrefix = {arXiv}
}
@misc{chakraborty2026timegate,
  author = {Chakraborty, Abhijit and Das, Suddhasvatta and Shah, Yash and Gupta, Vivek and Gary, Kevin A.},
  title  = {{TIMEGATE}: Sustainable Time-Boxed Promotion Gates for Continual {ML} Adaptation Under Resource Constraints},
  year   = {2026}, eprint = {2605.29183}, archivePrefix = {arXiv}
}
@inproceedings{bansal2019updates,
  author    = {Bansal, Gagan and Nushi, Besmira and Kamar, Ece and Weld, Daniel S. and Lasecki, Walter S. and Horvitz, Eric},
  title     = {Updates in Human-{AI} Teams: Understanding and Addressing the Performance/Compatibility Tradeoff},
  booktitle = {Proceedings of the AAAI Conference on Artificial Intelligence}, year = {2019}, volume = {33}, pages = {2429--2437},
  doi       = {10.1609/aaai.v33i01.33012429}
}
@inproceedings{yan2021pct,
  author    = {Yan, Sijie and Xiong, Yuanjun and Kundu, Kaustav and Yang, Shuo and Deng, Siqi and Wang, Meng and Xia, Wei and Soatto, Stefano},
  title     = {Positive-Congruent Training: Towards Regression-Free Model Updates},
  booktitle = {IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)}, year = {2021}, pages = {14294--14303},
  doi       = {10.1109/CVPR46437.2021.01407}
}
```

Not included because they are unverified, so check before use: Blum & Hardt 2015 (Ladder); Bengio & Grandvalet 2004 (JMLR); Benavoli et al. 2017 (JMLR); Sculley et al. 2015; Sun & Xu 2014 (fast DeLong); Siddiqi (edition); Wu & Olson for PSI content.

---

## Gap assessment

**Is the planned contribution novel?** Yes, as an **integrated empirical and statistical audit**, but not as a set of new methods. Each corrected rule already exists in some literature:
- Gate: DeLong, bootstrap, non-inferiority testing, and Feng et al.'s online approval policies.
- PSI threshold: Yurdakul & Naranjo; Potgieter et al.
- Performance-relevant drift check: Podkopaev & Ramdas; Ginsberg et al.; CBPE.
- Sequential A/B tests: Johari et al.; Howard et al.

I found no paper, peer-reviewed or preprint, that measures **decision-level error rates of the default MLOps rules** (absolute or margin AUC gate, the PSI ∧ p-value ∧ 10 %-of-features drift rule, peeked A/B) **together with loop-level harm** (harmful promotions, useless retrains, cumulative degradation) **in small-n tabular worlds with known ground truth**.

**Most novel parts.**
1. The **loop-level accounting**: how drift false alarms multiply gate opportunities and therefore harmful promotions. This is the interaction between components, which no paper covers.
2. The quantification of the **composite drift rule** and its batch-share threshold on small batches. Prior PSI work studies single-variable PSI in credit risk, not the multi-feature OR/AND rule that drives retraining.
3. A small-data framing (n of a few hundred) with a semi-synthetic world, which yields actionable minimum sample sizes or margins for practitioners.

**Already known, so present it as background and not as a finding.** That PSI depends on sample size; that peeking inflates type I error; that data drift does not imply degradation; that single-split comparisons have high variance; that repeated non-inferiority approvals cause bio-creep.

**Strongest related papers to cite and position against.**
1. **Feng, Emerson & Simon (2021), Biometrics, doi:10.1111/biom.13379**, plus Feng et al. 2022 (arXiv:2203.11377). They already formalise error control for automated model-update approval and show bio-creep by simulation. Positioning: their work is regulatory and gate-only, with no drift trigger, no PSI and no A/B stage. Ours audits the full MLOps loop with the rules used in practice and on small tabular data. Measure bio-creep in our loop.
2. **Podkopaev & Ramdas (2022), ICLR, arXiv:2110.06177**. They give principled harmful-shift detection with false-alarm control. Positioning: our "performance-relevant drift check" should either be benchmarked against their approach or be described as a simplified batch instance of it.
3. **Yurdakul & Naranjo (2020), JRMV, doi:10.21314/JRMV.2020.227**, together with **Potgieter et al. (arXiv:2307.11878; Annals of OR, accepted)**. They give the sample-size-dependent PSI null distribution and critical values. Positioning: we adopt their correction and contribute its effect on retraining decisions.

Recent loop-level preprints to mention, since a reviewer may raise them: Sadeghian et al. 2026 (arXiv:2611.02251), Vaquet & Hinder 2026 (arXiv:2611.37631) and Singh 2026 (arXiv:2607.17336). None reports per-decision error rates of a statistical promotion gate under small test sets.
