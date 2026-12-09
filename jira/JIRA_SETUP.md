# Jira Scrum Board Setup Guide – PhishGuard AI

Use this guide to configure the **PhishGuard AI** Scrum project in Jira Cloud (Free Tier) for the 25-mark academic evaluation.

> **Academic Integrity Note:** Do not fabricate sprint burndown charts or completed task screenshots. Create the project cleanly, import `jira/backlog.csv`, and capture screenshots of your actual Jira Board, Backlog, Epics, and Sprint views as your team executes each sprint.

---

## Step 1: Create a Jira Scrum Project
1. Log in to your Atlassian Jira Cloud workspace (`https://<your-domain>.atlassian.net`).
2. Click **Projects -> Create project**.
3. Select **Scrum** template (choose **Company-managed** if available so CSV Epic/Sprint mapping is straightforward, or **Team-managed**).
4. Set:
   - **Project Name:** `PhishGuard AI`
   - **Key:** `PG` (or `PHISH`)

---

## Step 2: Import the Product Backlog CSV
1. Navigate to **Jira Settings (Gear icon) -> System -> External System Import -> CSV** (or **Project -> List / Backlog -> Import** depending on Jira UI).
2. Select `jira/backlog.csv`.
3. Map the CSV columns to Jira fields:
   - `Issue Type` -> **Issue Type**
   - `Summary` -> **Summary**
   - `Epic Name` -> **Epic Name** (for Epics)
   - `Epic Link` -> **Epic Link / Parent**
   - `Sprint` -> **Sprint**
   - `Story Points` -> **Story Points** (or Story point estimate)
   - `Priority` -> **Priority**
   - `Labels` -> **Labels**
   - `Description` -> **Description** (append `Acceptance Criteria` into Description during mapping or map to a custom field)
4. Run the import and verify that **3 Epics**, **14 Stories**, **3 Testing Tasks**, and **1 Bug** appear in the Backlog.

---

## Step 3: Configure Sprints 1, 2, and 3
1. Go to **Backlog** in the `PhishGuard AI` project.
2. Create three sprints:
   - `Sprint 1` (Duration: 2 weeks) – Foundation, Dataset, ETL, Features, PySpark
   - `Sprint 2` (Duration: 2 weeks) – 5 ML Models, MLflow, SHAP, Gradio UI
   - `Sprint 3` (Duration: 2 weeks) – Security, Star Schema, Testing, Jenkins, Docker, HF, Report
3. Drag/confirm stories in each sprint matching `jira/SPRINT_PLAN.md`.
4. Assign team members (up to 4) to their respective stories.
5. Configure board columns: **To Do -> In Progress -> In Review -> Testing -> Done**.

---

## Step 4: Recommended Screenshots for Academic Submission
Take real screenshots from your live Jira workspace showing:
1. **Product Backlog & Epics Panel** (all 3 Epics and 3 Sprints visible).
2. **Active Sprint Scrum Board** (columns + story point badges + assignees).
3. **Sample User Story Detail View** (showing Description, Acceptance Criteria, Story Points, Epic Link).
4. **Sprint Report / Velocity / Burndown Chart** (generated naturally by Jira as stories move to Done).
