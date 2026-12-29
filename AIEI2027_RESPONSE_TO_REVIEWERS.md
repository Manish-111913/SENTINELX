# Response to Reviewers

Paper ID 776: SENTILEX: An Explainable and Justification-Gated Network Intrusion Detection and Simulated Prevention Framework

Track 5: AI for Aerospace, Defense and Intelligent Security Systems, IEEE AIEI 2027

Dear Reviewers,

Thank you for the time you spent on our paper and for the detailed comments. They led us to go back through the implementation and the stored experiment records line by line, and that check turned up more than wording problems. Two equations in the submitted version, the faithfulness metric (Eq. 5) and the response rule (Eq. 4), did not describe what our code actually computes, and the "confidence change" we reported for the perturbation test turned out not to be a meaningful number. We have corrected all of this, so the revised paper now describes the system as it is implemented. Where the code itself did not do what the paper claimed, we fixed the code, added tests, and say so in the paper.

We also ran four new analyses for this revision: a random-feature baseline for the SHAP test, a count of duplicate records across the data partitions, a retraining run on a duplicate-free split, and 14 scripted scenarios that exercise the response gate, including actions whose justification is missing or damaged. Section and table numbers below refer to the revised manuscript.

---

## Reviewer 1

**Comment 1.1.** The novelty needs a stronger comparison with related work.

**Response.** We agree that the original Section II mostly described the methods we used instead of comparing SENTILEX with other systems, and we have rewritten it. Section II-A now covers detection, known problems with CICIDS2017, and explainable IDS. Section II-B covers the faithfulness of generated explanations and positions SENTILEX against systems that combine detection, explanation, and response.

The new Table I compares four kinds of earlier work on six capabilities. X-IDS frameworks (Wang et al. 2020; Abou El Houda et al. 2022) stop at the attribution. LLM-based systems such as HuntGPT (Ali et al. 2026), Baral et al. (2024), and XG-NID (Farrukh et al. 2025) pass attributions to an LLM that explains the detection, and the last two also suggest mitigations, but none of them checks the generated text against the attributions or makes a response depend on such a check. ChatIDS (Jüttner et al. 2024) explains rule-based alerts without model attribution, and intrusion response systems (Inayat et al. 2016) act without attribution-level evidence. What SENTILEX adds is that a measured faithfulness score is required before an action can run automatically. The reference list has grown from 6 to 25 entries, most of them from 2020 to 2026.

**Comment 1.2.** Clarify how EFM and justification validity are computed.

**Response.** Section III-F now defines EFM exactly as the code computes it (Eqs. 4–6). H is the share of cited feature names that were not in the evidence given to the LLM. A is coverage, the share of the top-10 SHAP features that the narrative cites. P is a deletion test: it equals 1 when setting all the cited features to zero at once changes the prediction. This corresponds to the comprehensiveness criterion of DeYoung et al. (ERASER), and the paper states that it is not a sufficiency test, which would keep only the cited features. The score is EFM = α·max(0, A − λH) + (1 − α)·P with α = λ = 0.5, and a narrative is flagged when EFM < 0.6 or when the LLM output could not be parsed and a template was used instead. The submitted paper wrote the hallucination penalty as a separate term subtracted from the total, but the code applies it inside the alignment term. The paper now matches the code.

For justification validity, Section III-D lists the fields of the justification object and explains that "valid" means structurally complete, with all 13 required fields present. The object is written in the same database transaction as the action record, before any effect. Completeness is now checked again on every path that can reach the enforcer: analyst approval, automatic release, and application. Eq. (3) replaces the submitted proceed/hold rule with the gate the code actually uses.

**Comment 1.3.** Strengthen the validation with larger samples, additional datasets, and an independent assessment of explanation quality.

**Response.** We added three analyses that did not need extra LLM runs. The first is a random-feature baseline for the SHAP test (Section VI-A, Table V). Zeroing the top-10 SHAP features changes the prediction for all 53 alerts, against 45.5% for random sets of ten non-zero features and 3.9% for random sets taken from outside the top 10. Replacing the features with training means instead of zero gives the same 100%. The second is a duplicate-aware evaluation (Section V). On the 303,772 test rows that never appear in training, the model reaches 99.97% accuracy and 99.60% macro F1, and XGBoost retrained on a duplicate-free split reaches 99.97% and 99.51%. The third is a set of 14 scripted gating scenarios on real held-out flows (Section VII-B, Table VII), which together cover every branch of the response gate.

We could not enlarge the LLM-based samples for this revision, because narration on our CPU takes about 50 seconds per alert. Results on a second dataset (UNSW-NB15) and a human rating study of EFM are listed as limitations and future work in Section IX, and we have been careful not to claim validation we have not done. The computational ablation in Section VI-C is now described together with its limits: with only 10 stimuli, it shows that EFM separates the two groups but not that its two components complement each other.

---

## Reviewer 2

**Comment 2.1.** More recent references need to be cited.

**Response.** We added 19 references, mostly from 2020 to 2026. They cover known pitfalls of CICIDS2017 and of machine learning in security (Engelen et al. 2021; Arp et al. 2022), surveys and frameworks for explainable IDS (Neupane et al. 2022; Nadeem et al. 2023; Wang et al. 2020; Abou El Houda et al. 2022), the evaluation and manipulation of explanations (Warnecke et al. 2020; Slack et al. 2020), and the faithfulness of explanations (Jacovi and Goldberg 2020; DeYoung et al. 2020; Turpin et al. 2023). We also cite work on LLMs in security and LLM-explained IDS (Xu et al., ACM TOSEM 2026; HuntGPT, Telecom 2026; Baral et al. 2024; XG-NID 2025; ChatIDS 2024), retrieval-augmented generation (Lewis et al. 2020), intrusion response (Inayat et al. 2016), and the Llama 3 model we use for narration.

**Comment 2.2.** References are not in the proper format.

**Response.** The bibliography is now produced with BibTeX and the IEEEtran style. Titles are in sentence case, venue names are abbreviated, and entries with more than six authors list the first author followed by "et al.". The MITRE ATT&CK entry now has a URL and an access date. We checked every entry against its publisher or Crossref record (or the ACL Anthology, NeurIPS proceedings, USENIX, or arXiv), including author names, page ranges, and article numbers. For HuntGPT, Xu et al., and XG-NID we cite the 2025–2026 journal versions.

**Comment 2.3.** What is the training–testing ratio?

**Response.** We use a stratified 60/20/20 split with seed 42, which gives 928,691 training, 309,564 validation, and 309,564 test flows. Section IV-A and the new Table II give the count for each class in each partition. Section IV-B also notes that the validation partition was used only to monitor MLP training, and that the test partition was not used for any model selection.

**Comment 2.4.** Add sample data from the dataset.

**Response.** The new Table III shows one randomly drawn test record for each class, with six of the 77 features: protocol, flow duration, forward and backward packet counts, forward bytes, initial TCP window, and mean inter-arrival time. Section IV-A lists the groups of features that make up the full 77-feature schema.

**Comment 2.5.** How many output classes?

**Response.** There are seven: BENIGN, DoS-GoldenEye, DoS-Hulk, DoS-slowloris, FTP-Patator, PortScan, and SSH-Patator (Section III-B). Table II lists them with their counts.

---

## Reviewer 3

**Comment 3.0.** The main issue is the reproducibility of EFM, including the rule behind the 18.9% flagged rate.

**Response.** Please see our response to Comment 1.2. EFM is now fully specified in Section III-F (Eqs. 4–6). A narrative is flagged when EFM < 0.6 or when the template fallback was used, and Table VI reports the components A, P, and H for each class.

**Comment 3.1.** Sections VI-A and VI-B need reconciliation: if P is the binary class-flip result, Eq. (5) implies EFM ≥ 0.5. Provide worked examples, including a flagged FTP-Patator narrative, and explain how the ten ablation stimuli were constructed and labeled.

**Response.** Your reading of the submitted Eq. (5) was correct, and this comment is what led us to find that the equation did not match the code. The two experiments perturb different sets of features. Section VI-A sets all ten top SHAP features to zero, while EFM's P sets to zero only the features the narrative cites, usually between three and ten. All ten flagged narratives have P = 0: removing the three or four features they cited did not change the class, although removing all ten always did. Their EFM is therefore 0.5·A, which is at most 0.2.

Section VI-B now includes the worked example you asked for. One flagged FTP-Patator narrative cites the features ranked 1, 2, and 5 by SHAP, so H = 0 and A = 0.3. Setting those three to zero leaves the prediction unchanged, so P = 0 and EFM = 0.15. The narrative left out the rank-3 feature, a correlated packet-size feature that is enough on its own to keep the prediction. Table VI shows that the differences between classes come from P rather than A. FTP-Patator narratives cite as many attributed features as DoS-Hulk narratives (A = 0.50 for both), yet six of the eight fail the deletion test. We have changed our interpretation accordingly: these narratives were incomplete, because they left out evidence the model still relied on, rather than misaligned.

The same example shows a limitation that we now state in the paper. H only checks whether the cited feature names were in the evidence list, so it cannot judge the claims made in the free text. This narrative says that a PSH flag value "indicates an attempt to manipulate packet flags", which the evidence does not support, and H does not catch it.

Section VI-C now explains how the ten ablation stimuli were built. Five "low-faithfulness" narratives were generated from a manipulated LIME explanation, produced with a scaffolded wrapper following Slack et al., and scored against the true SHAP attribution. Five "faithful" narratives were picked at random from the main run. The labels come from this construction. With only 25 pairs, the AUC difference between EFM (0.92) and A alone (0.90) amounts to a single tied pair, so we no longer claim that the two components complement each other. We also report that three of the five manipulated narratives would not have been flagged.

**Comment 3.2.** The perturbation procedure does not say how the top-10 features were replaced or how the confidence change was computed. A matched random-feature comparison would help, and the small confidence changes, including the negative SSH-Patator value, need interpretation.

**Response.** Section VI-A now gives the procedure: the raw values of the ten features are set to zero and the flow is scored again with XGBoost. We also added the random comparison you suggested, using 200 random ten-feature sets per alert. The results, reported in Table V, are:

| Features perturbed | Prediction changed |
|---|---|
| Top-10 SHAP features | 100% |
| 10 random non-zero features | 45.5% |
| 10 random features (any) | 18.8% |
| 10 random features outside the top 10 | 3.9% |
| Features cited by the narrative (P) | 81.1% |
| Random set of the same size as the cited set | 8.0% |

When we replace the features with training means instead of zero, the top 10 still change every prediction (against 40.7% for random non-zero sets), so the effect is not caused by out-of-range values.

You were right to question the confidence values. The submission computed the "confidence change" as the top-class probability before perturbation minus the top-class probability after it. Once the class flips, the second number is the probability of a different class (BENIGN in all 53 cases), so the difference has no clear meaning, and this is also why it could come out negative for SSH-Patator. We now report the drop in the probability of the original class, which is 0.999 on average.

**Comment 3.3.** Sections III-D, III-E, and VII need the threat-context mapping, the available response actions, and the criteria for a valid justification. The 53/53 result does not demonstrate the hold behavior for missing or invalid justifications. Explain whether a flagged EFM result changes the response, triggers review, or is only recorded.

**Response.** Section III-C now gives the threat context. It covers the mapping from class to ATT&CK technique with its severity (DoS → T1498, 0.8; FTP- and SSH-Patator → T1110, 0.7; PortScan → T1046, 0.5), how the technique description is retrieved, the incident correlation rule, and the risk formula with its bands (Eq. 2). We also state that the dataset release has no IP addresses, so the correlation step was not really exercised in the replay. Section III-D lists the seven action types, which of them are reversible and how rollback works, the fields of the justification object, and the completeness criterion. Eq. (3) gives the actual response gate, which depends on safe mode, the risk band, the policy's autonomy level, whether the action is reversible, and the EFM flag. Under an autonomous policy, an action waits until EFM has been computed.

Section VII-A is now explicit about what a flag actually did. In the replay run, 27 actions were suggestions (three classes had no policy), 26 were waiting for approval, and none was applied. None of the ten flagged narratives changed an action's status, because no policy was autonomous, so in that run the flag was only recorded.

To show the hold behavior directly, we ran 14 held-out flows through the real pipeline with the LLM replaced by a deterministic stub (Section VII-B, Table VII). An unfaithful narrative, an invented feature name, and an unparseable reply each kept an autonomous action on hold with an approval request (G2–G4). A flagged narrative turned a suggestion into an approval request (G7). Medium risk, an irreversible action, and safe mode always sent the decision to a human (G9–G11). Only an autonomous policy with a faithful narrative reached the simulated enforcer (G1).

Scenarios G12–G14 cover the case you asked about, a missing or invalid justification. In each one we damaged the justification of an otherwise valid action and then tried to make the action take effect. In G12 the justification was emptied and an analyst tried to approve the action. In G13 the evidence field was removed and an analyst tried to approve it. In G14 the evidence field was removed during narration, just before the action would have been released automatically after a faithful narrative with EFM 1.0. All three attempts were refused, the actions stayed on hold, no simulated rule was written, and an audit event was logged.

These scenarios also uncovered two bugs in the submitted implementation. An irreversible action under an autonomous policy was released once its narrative passed EFM, and justification completeness was checked only when the object was first built, not again before enforcement. Both are now fixed and covered by regression tests. Neither could have affected the replay run, which had no autonomous policy and no damaged justification, and the paper reports both.

**Comment 3.4.** Section IV should identify the source files and subset construction, the 77-feature schema, the preprocessing, and the duplicate handling across partitions.

**Response.** Section IV-A now names the four CICIDS2017 day files with their row counts and the Parquet release we used, which has the identifier columns removed. It explains that 5,239 rows with the two out-of-scope labels were dropped, and that the files contain no missing or non-finite values and no duplicate rows within a file. It also lists the feature groups of the 77-feature schema. Standardization, fitted on the training partition only, is described in Section III-B.

The main split was not de-duplicated, and we now report what that means. Across the day files there are 23,803 duplicate rows, and 84 feature vectors appear with more than one label. In the test partition, 5,792 rows (1.87%) have an identical feature vector in training: 5,784 of them are BENIGN, 8 are DoS-Hulk, and none belong to the other five attack classes. To check whether this inflates the results, we scored the reported model on the 303,772 test rows that never appear in training and obtained 99.97% accuracy and 99.60% macro F1. We also retrained XGBoost with the same settings on a split built after removing exact duplicates and conflicting-label vectors, so that no test row occurs in training, and obtained 99.97% and 99.51%. The overlap therefore does not inflate the reported numbers (Section V). Even so, we do not present these scores as evidence that the model generalizes to other networks.

**Comment 3.5.** Section II mainly describes the individual methods; explain how SENTILEX differs from earlier systems that connect intrusion detection, explanations, and response decisions.

**Response.** Please see our response to Comment 1.1, together with Section II-B and Table I.

**Comment 3.6.** Figure 1 shows the full retained dataset although it is labeled as training data. Figure 5 shows an undefended attack-success rate of about 0.75, while Section VIII reports 1.0.

**Response.** You are right about Figure 1: it plotted all retained rows. We replaced it with Table II, which gives the counts for each partition.

For Figure 5, the records showed that the figure and the text came from two separate executions. The figure used the primary run, where every attack's record is kept and 3 of 4 attacks succeeded without the defense. The text reported a second execution that kept only aggregate figures and gave 4 of 4. Both executions used the same two alerts, seeded attacks, and temperature-0 decoding, so the only component that was not fixed is CPU LLM inference, which can still vary between runs. With only four binary outcomes, a single changed narrative moves the rate by 0.25.

Section VIII-A now reports the primary run, explains the difference, and describes how the attacks and the defense work. It also states two limitations of the defense. It relies on the true attribution, which an attacker-controlled explainer would not provide. In addition, the average agreement between SHAP and LIME on unattacked alerts was only 0.08, so the defense probably raises many false alarms, which we did not measure. We present these numbers as describing the pilot only.

---

## Other corrections

While checking the paper against the code, we also made the following changes.

1. The action record is created at the XPE stage, before narration and EFM run. EFM then decides the action's status, so it does not come before the response. Eq. (1) now shows this order.
2. The MLP was trained with Keras 3.15.0. The submission listed tf-keras 2.18.0, which is only a compatibility package.
3. Numbers are now reported with sensible precision. All seven figures were replaced by tables or text, because they repeated table contents, contained internal labels, or (Figures 1 and 5) did not match the text. The detection errors shown in the old confusion matrix are now summarized in Section V.
4. Section V now places the near-perfect detection scores in the context of the known limitations of CICIDS2017.
5. We dropped an EFM sensitivity statistic from our analysis after finding that its implementation computed Kendall's τ on argsort orderings with arbitrary tie order.
6. P is now called a deletion (comprehensiveness) test rather than a sufficiency test, and H is described as checking feature names rather than the correctness of free-text claims. The action status in Eq. (3) is now written σ, so it no longer shares the symbol s with technique severity in Eq. (2).
7. Turning on safe mode no longer fails when a pending action has an incomplete justification. Such an action still becomes a suggestion with no effect.

All the new analyses are scripted and can be reproduced from the stored model artifacts and the experiment database of the original run.

Thank you again for your careful reading and helpful suggestions.

Sincerely,

The authors
