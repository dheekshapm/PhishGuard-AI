# Dataset Provenance, Validation & Feature Specification – PhishGuard AI

## 1. Official Source & Citation
- **Dataset Name:** PhiUSIIL Phishing URL (Website)
- **UCI Repository ID:** `967` (`https://archive.ics.uci.edu/dataset/967/phiusiil+phishing+url+dataset`)
- **Direct Archive:** `https://archive.ics.uci.edu/static/public/967/phiusiil+phishing+url+dataset.zip`
- **License:** Creative Commons Attribution 4.0 International (**CC BY 4.0**)
- **Dataset SHA-256 (CSV):** `a236549cd369cd80bd478ff8e1779cbf44c58d5c3f79f7a51a1adbed7d06d1c6`
- **Paper Citation:** Prasad, A., & Chandra, S. (2023). *PhiUSIIL: A diverse security profile empowered phishing URL detection framework based on similarity index and incremental learning*. Computers & Security, 103545. `https://doi.org/10.1016/j.cose.2023.103545`
- **Dataset Citation:** Prasad, A., & Chandra, S. (2024). *PhiUSIIL Phishing URL (Website)* [Dataset]. UCI Machine Learning Repository.

---

## 2. Schema, Label Semantics & Feature Parity Decision
- **Raw Schema:** 235,795 rows × 56 columns (`FILENAME`, `URL`, `label`, plus 53 webpage/URL attributes).
- **Target Label Encoding:** In the raw UCI PhiUSIIL CSV, **`label = 1` means legitimate** and **`label = 0` means phishing**. During ETL (`src/etl.py`), PhishGuard AI explicitly remaps this to **`is_phishing = 1` (phishing)** and **`is_phishing = 0` (legitimate)** so that Precision, Recall, F1-score, and predicted probabilities directly measure phishing detection.
- **Leakage & Zero-Crawl Feature Design:** The raw PhiUSIIL columns include HTML/DOM attributes (e.g., `NoOfImage`, `HasCopyrightInfo`, `URLTitleMatchScore`) that require downloading target webpages. Because PhishGuard AI must analyze URL strings **without ever visiting suspicious websites**, we drop all webpage-derived raw columns and recompute **27 pure lexical and structural URL features** identically in offline training and live inference via `src/features.py`.

---

## 3. Data Validation & Cleaning Summary (Observed)
| Validation Check | Count |
| :--- | ---: |
| Raw CSV Rows | 235,795 |
| Missing URL / Label Removed | 0 |
| Invalid Label Values Removed | 0 |
| Invalid / Unsafe URLs Removed | 8 |
| Conflicting Label URLs Removed | 0 |
| Exact Duplicate URLs Removed | 425 |
| **Final Cleaned Rows** | **235,362** |
| Unique Registered Domain Groups | 157,349 |
| Null Cells in 27-Feature Matrix | 0 |
| **Domain Overlap Across Train/Val/Test** | **0** |

### Cleaned Class Distribution
- **Phishing (`is_phishing=1`):** 100,512 (42.71%)
- **Legitimate (`is_phishing=0`):** 134,850 (57.29%)

### Domain-Grouped Stratified Splits (`StratifiedGroupKFold`, `n_splits=20`)
| Split | Rows | Phishing (`1`) | Legitimate (`0`) | Phishing Rate | Unique Domain Groups |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **Train (70%)** | 164,576 | 70,177 | 94,399 | 42.64% | 110,330 |
| **Validation (15%)** | 35,687 | 15,463 | 20,224 | 43.33% | 22,678 |
| **Test (15%, Untouched)** | 35,099 | 14,872 | 20,227 | 42.37% | 24,341 |

---

## 4. PySpark & SparkSQL Exploratory Statistics (Observed)
- **URL Length:** Phishing URLs average **45.87** chars (`p50=34.0`, `p90=80.0`, `max=1,769.0`), while legitimate URLs in PhiUSIIL average **27.23** chars (`p50=27.0`, `p90=34.0`, `max=58.0`).
- **Protocol Distribution:** Out of **183,728** `HTTPS` URLs, **48,878 (26.60%) are phishing**—confirming empirically that HTTPS alone never guarantees safety. All **51,634** `HTTP` URLs in this dataset are labeled phishing (a documented dataset sampling bias noted in model limitations).
- **IP-Literal Hostnames:** All **606** IP-hostname URLs in the cleaned dataset are phishing (`100.0%`), averaging `1.917` suspicious keywords and `4.826` URL character entropy vs. `0.04` keywords and `3.958` entropy for domain-based hosts.
