# Local Jenkins CI/CD Setup Guide – PhishGuard AI

## 1. Prerequisites
- Java 17 or 21 LTS installed (verified on this system: OpenJDK 21)
- Python 3.11+ installed and available on `PATH`
- Docker Desktop running (required for Stage 8: Docker Image Build)
- Git installed

---

## 2. Install & Start Jenkins Locally (Windows / macOS / Linux)

### Option A: Official Jenkins LTS WAR (Recommended for University Evaluation)
1. Download `jenkins.war` from `https://www.jenkins.io/download/`.
2. Start Jenkins:
   ```powershell
   java -jar jenkins.war --httpPort=8080
   ```
3. Open `http://localhost:8080`, enter the initial admin password from the console log, and install **Suggested Plugins** (includes Git, Pipeline, JUnit).

### Option B: Dockerized Jenkins
```bash
docker run -d --name phishguard-jenkins -p 8080:8080 -p 50000:50000 \
  -v jenkins_home:/var/jenkins_home jenkins/jenkins:lts-jdk21
```

---

## 3. Configure Required Jenkins Credentials (No Hardcoded Secrets)
1. In Jenkins UI, go to **Manage Jenkins -> Credentials -> System -> Global credentials (unrestricted) -> Add Credentials**.
2. Add two **Secret text** credentials:
   - **ID:** `HF_TOKEN` | **Secret:** Your Hugging Face User Access Token (`Write` permission)
   - **ID:** `HF_SPACE_ID` | **Secret:** `<your-hf-username>/phishguard-ai`

---

## 4. Create the Pipeline Job
1. Click **New Item -> Pipeline**, name it `PhishGuard-AI-Pipeline`, and click **OK**.
2. Under **Pipeline**, set **Definition** to **Pipeline script from SCM**.
3. Select **SCM: Git**, enter your GitHub repository URL (or local repo path for testing), set branch specifier to `*/main`, and keep **Script Path** as `Jenkinsfile`.
4. Save and click **Build Now** (first run discovers the `DEPLOY_TO_HF` boolean parameter; subsequent runs show **Build with Parameters**).

---

## 5. Execution Modes (`DEPLOY_TO_HF` Parameter)

| Mode | `DEPLOY_TO_HF` | Stages Executed | Dependency Audit Behavior (Stage 10) | Hugging Face Deploy (Stage 11) |
| :--- | :--- | :--- | :--- | :--- |
| **CI-Only (Default)** | `false` | Stages 1–10 | Runs `pip check`, `pip-audit`, and `pip-audit -r dist_hf/requirements.txt`; archives `pip-audit-*.txt` reports and marks Stage 10 & build **`UNSTABLE`** if vulnerabilities remain (never reported as passed). | **Skipped** |
| **CD / Release** | `true` | Stages 1–11 | Acts as a **mandatory blocking gate** — fails the build immediately if any vulnerability is found. | Executes on `main` **only** after Stage 10 passes (0 vulnerabilities) **and** manual `input` approval is granted, using `HF_TOKEN` & `HF_SPACE_ID`. |

All builds archive JUnit XML test reports (`*-results.xml`), `pip-audit-*.txt`, `ci-packages-freeze.txt`, `dist_hf/requirements.txt`, `dist_hf/README.md`, model metadata/comparison JSONs, and data validation/Spark summary JSONs in `post { always { ... } }`.

---

## 6. Pipeline Stages Overview (`Jenkinsfile`)
1. **Source Code Checkout** (`checkout scm`)
2. **Environment Setup** (isolated `.venv-ci`)
3. **Dependency Installation** (`requirements-dev.txt` + `pip check`)
4. **Code Quality & Security Checks** (`ruff check`, `bandit -r src app.py -ll`)
5. **Unit Testing** (`pytest` unit suite with JUnit XML output)
6. **Integration Testing** (`pytest` ETL, PySpark, MLflow, and UI handler tests)
7. **Model Artifact Validation** (verifies `models/champion_pipeline.joblib`, `models/model_metadata.json`, and sample inference)
8. **Docker Image Build** (`docker build -t phishguard-ai:<BUILD_NUMBER> .` — retained for local containerization & CPPE demonstration)
9. **Deployment Preparation** (stages clean Gradio Space `dist_hf/` bundle excluding `Dockerfile`, `.env`, `.venv`, `.db`, `.parquet`, raw data, and `__pycache__`)
10. **Dependency Security Audit Gate** (`pip check`, `pip-audit`, and `pip-audit -r dist_hf/requirements.txt`; marks build `UNSTABLE` in CI mode or blocks deployment in CD mode on any findings)
11. **Deploy to Hugging Face Spaces (Approved)** (runs only when `DEPLOY_TO_HF=true`, on `main` branch, after Stage 10 passes and manual Jenkins `input` approval is given, using `HF_TOKEN` / `HF_SPACE_ID` credentials)

> **Verification Note:** Do not mark the Jenkins pipeline as executed/passed until you actually run a build inside your local Jenkins instance and observe all stages pass.
