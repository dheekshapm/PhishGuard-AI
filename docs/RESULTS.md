# Experimental Results & Performance Analysis – PhishGuard AI

## 1. Evaluation Protocol
- **Dataset:** Cleaned UCI PhiUSIIL (`235,362` URLs across `157,349` registered domain groups).
- **Split Strategy:** Domain-grouped stratified split (`StratifiedGroupKFold`, `n_splits=20`) — Train `164,576` (70%), Validation `35,687` (15%), Test `35,099` (15%). Zero domain overlap across splits (`0`).
- **Model Selection Rule:** Candidate models were tuned and compared exclusively on the **Validation** split (`35,687` rows) prioritizing phishing F1-score, Recall, and ROC-AUC. The **Test** split (`35,099` rows) remained untouched until final champion evaluation.

---

## 2. Candidate Model Comparison (Validation Split, `n = 35,687`)

| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC | Brier Score | FPR | FNR | Train Time (s) | Infer (ms / 1k) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **DecisionTree** *(Champion)* | **0.995881** | 0.998828 | **0.991658** | **0.995230** | 0.997773 | 0.003902 | 0.000890 | **0.008342** | **0.6397** | **0.2975** |
| **RandomForest** *(Tuned)* | 0.995825 | 0.999283 | 0.991075 | 0.995162 | 0.998252 | 0.004553 | 0.000544 | 0.008925 | 47.8679 | 3.2604 |
| **XGBoost** *(Tuned)* | 0.995713 | 0.998632 | 0.991463 | 0.995035 | **0.998483** | **0.003786** | 0.001038 | 0.008537 | 28.5191 | 2.1041 |
| **LogisticRegression** | 0.994256 | **0.999607** | 0.987131 | 0.993330 | 0.997181 | 0.005297 | **0.000297** | 0.012869 | 0.7006 | 0.3424 |
| **LinearSVM_Calibrated** | 0.993415 | 0.998625 | 0.986161 | 0.992353 | 0.996816 | 0.005828 | 0.001038 | 0.013839 | 9.2709 | 0.7520 |

### Tuned Hyperparameters
- **DecisionTree:** `max_depth=14`, `min_samples_leaf=5`
- **RandomForest (`RandomizedSearchCV`):** `n_estimators=80`, `max_depth=12`, `min_samples_split=2`, `min_samples_leaf=1`
- **XGBoost (`RandomizedSearchCV`):** `n_estimators=200`, `max_depth=6`, `learning_rate=0.05`, `subsample=0.8`, `colsample_bytree=0.8`

---

## 3. Champion Model Untouched Test Set Evaluation (`n = 35,099`)
- **Registered Model:** `PhishGuardChampion` **Version 1** (Alias: `@champion`, MLflow Run ID: `ef71bd744a1143b0b304425b186f1201`)
- **Accuracy:** `0.995954`
- **Precision (Phishing):** `0.998849`
- **Recall (Phishing):** `0.991595`
- **F1-Score (Phishing):** `0.995209`
- **ROC-AUC:** `0.996758`
- **Brier Score (Calibration):** `0.003874`
- **Confusion Matrix:** `TN = 20,210`, `FP = 17`, `FN = 125`, `TP = 14,747`
- **False Positive Rate (FPR):** `0.000840` (`0.084%`)
- **False Negative Rate (FNR):** `0.008405` (`0.841%`)
- **Inference Latency:** `0.00894 s` total for 35,099 rows (`0.2547 ms / 1,000 URLs`)

---

## 4. Analytical Discussion & Limitations
1. **Why DecisionTree Won on Validation F1 & Recall:** On the 27 pure lexical features, the `DecisionTreeClassifier (max_depth=14, min_samples_leaf=5)` captured crisp threshold splits (`is_https`, `num_slashes`, `url_length`, `num_dots`) with `0.995230` validation F1 and sub-millisecond inference latency (`0.2975 ms/1k`). Meanwhile, `XGBoost` achieved the highest ROC-AUC (`0.998483`) and lowest Brier score (`0.003786`), making it a strong runner-up for ranking tasks.
2. **Dataset Bias Caveat:** In UCI PhiUSIIL, almost all legitimate samples are short `https://` root URLs (`avg_len = 27.23`, `max_len = 58`), whereas phishing URLs are longer (`avg_len = 45.87`) and include all `51,634` `http://` URLs. Consequently, `is_https` (`51.4%` normalized importance in DecisionTree) and `num_slashes` (`45.7%`) dominate tree splits. In real-world deployment, legitimate deep links or internal `http://` tools may exhibit higher false-positive risk, which is explicitly surfaced in the UI's `About` and `URL Scanner` disclaimers.
3. **Probability vs. Heuristic Score Separation:** The UI displays the model's `predict_proba` output (`Brier = 0.003874`) separately from the rule-based `heuristic_risk_score` (`src/explain.py`), preventing users from conflating statistical likelihood with deterministic security flags.

---

## 5. Data Leakage & Dataset Shortcut Audit
To verify why the champion model achieved `99.60%` test accuracy without hidden data leakage:
- **Exact URL Overlap (`train/val`, `train/test`, `val/test`):** `0`, `0`, `0`
- **Registered Domain Group Overlap (`train/val`, `train/test`, `val/test`):** `0`, `0`, `0`
- **PhiUSIIL Structural Distribution on Untouched Test Split (`n = 35,099`):**
  - `http://` URLs (`is_https == 0`, `8,787` rows): **`100.0%` phishing** (`1.0000`)
  - Deep-path `https://` URLs (`is_https == 1` & `num_slashes > 2`, `5,827` rows): **`100.0%` phishing** (`1.0000`)
  - Root `https://` URLs (`is_https == 1` & `num_slashes <= 2`, `20,485` rows): **`1.26%` phishing** (`0.0126`)

This confirms **zero leakage** across splits while revealing a genuine **dataset collection shortcut**: UCI PhiUSIIL's legitimate URLs are predominantly root `https://` homepages, enabling lexical trees to reach `99.60%` accuracy on in-distribution data.

---

## 6. Independent External Dataset Evaluation (Without Retraining)
To measure out-of-distribution generalization honestly, the exported champion `DecisionTree` was evaluated without retraining on **`9,043`** non-overlapping URLs (`2` overlapping PhiUSIIL URLs excluded) from the public **`DatasetWebFraudDetection`** benchmark (`4,925` phishing, `4,118` legitimate):
- **External Distribution Differences:** Legitimate URLs in `DatasetWebFraudDetection` had **`47.35%` HTTPS** and averaged **`3.8033` slashes**, whereas phishing URLs had **`83.13%` HTTPS** and averaged **`3.2457` slashes** (an inversion of PhiUSIIL's root-HTTPS legitimate pattern).
- **Observed External Metrics:**
  - **Accuracy:** `0.5422` | **Precision:** `0.5437` | **Recall:** `0.9907` | **F1-Score:** `0.7021` | **ROC-AUC:** `0.4980`
  - **Confusion Matrix:** `TN = 24`, `FP = 4,094`, `FN = 46`, `TP = 4,879` (`FPR = 0.9942`, `FNR = 0.0093`)
- **Engineering Takeaway:** High phishing recall (`99.07%`) transfers well, but false positives spike on legitimate deep-path and HTTP URLs when evaluated outside PhiUSIIL's root-homepage distribution. Future training rounds should augment legitimate samples with diverse deep-path URLs.

