pipeline {
    agent any

    environment {
        PYTHON_BIN = 'python'
        VENV_DIR   = '.venv-ci'
        IMAGE_NAME = 'phishguard-ai'
        IMAGE_TAG  = "${env.BUILD_NUMBER ?: 'local'}"
    }

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    parameters {
        booleanParam(
            name: 'DEPLOY_TO_HF',
            defaultValue: false,
            description: 'CI-only mode when false (runs Stages 1-9, records/archives pip-audit, marks UNSTABLE on findings). CD mode when true (enforces blocking Stage 10 gate before Stage 11 Hugging Face deploy).'
        )
    }

    stages {
        stage('1. Source Code Checkout') {
            steps {
                checkout scm
            }
        }

        stage('2. Environment Setup') {
            steps {
                script {
                    if (isUnix()) {
                        sh "${PYTHON_BIN} -m venv ${VENV_DIR}"
                    } else {
                        bat "${PYTHON_BIN} -m venv ${VENV_DIR}"
                    }
                }
            }
        }

        stage('3. Dependency Installation') {
            steps {
                script {
                    if (isUnix()) {
                        sh """
                            set -e
                            . ${VENV_DIR}/bin/activate
                            python -m pip install --upgrade pip
                            pip install -r requirements-dev.txt
                            pip check
                        """
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            if errorlevel 1 exit /b %errorlevel%
                            python -m pip install --upgrade pip
                            if errorlevel 1 exit /b %errorlevel%
                            pip install -r requirements-dev.txt
                            if errorlevel 1 exit /b %errorlevel%
                            pip check
                            if errorlevel 1 exit /b %errorlevel%
                        """
                    }
                }
            }
        }

        stage('4. Code Quality & Security Checks') {
            steps {
                script {
                    if (isUnix()) {
                        sh """
                            set -e
                            . ${VENV_DIR}/bin/activate
                            ruff check src app.py tests
                            bandit -r src app.py -ll
                        """
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            if errorlevel 1 exit /b %errorlevel%
                            ruff check src app.py tests
                            if errorlevel 1 exit /b %errorlevel%
                            bandit -r src app.py -ll
                            if errorlevel 1 exit /b %errorlevel%
                        """
                    }
                }
            }
        }

        stage('5. Unit Testing') {
            steps {
                script {
                    if (isUnix()) {
                        sh """
                            set -e
                            . ${VENV_DIR}/bin/activate
                            pytest tests/test_features.py tests/test_security.py tests/test_data_loader.py tests/test_database.py tests/test_explain.py -v --junitxml=unit-results.xml
                        """
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            if errorlevel 1 exit /b %errorlevel%
                            pytest tests/test_features.py tests/test_security.py tests/test_data_loader.py tests/test_database.py tests/test_explain.py -v --junitxml=unit-results.xml
                            if errorlevel 1 exit /b %errorlevel%
                        """
                    }
                }
            }
        }

        stage('6. Integration Testing') {
            steps {
                script {
                    if (isUnix()) {
                        sh """
                            set -e
                            . ${VENV_DIR}/bin/activate
                            pytest tests/test_etl.py tests/test_spark_etl.py tests/test_training_eval.py tests/test_app_integration.py -v --junitxml=integration-results.xml
                        """
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            if errorlevel 1 exit /b %errorlevel%
                            pytest tests/test_etl.py tests/test_spark_etl.py tests/test_training_eval.py tests/test_app_integration.py -v --junitxml=integration-results.xml
                            if errorlevel 1 exit /b %errorlevel%
                        """
                    }
                }
            }
        }

        stage('7. Model Artifact Validation') {
            steps {
                script {
                    if (isUnix()) {
                        sh """
                            set -e
                            . ${VENV_DIR}/bin/activate
                            python -c "from pathlib import Path; import json; from src.predict import PhishGuardPredictor; assert Path('models/champion_pipeline.joblib').exists(); meta=json.loads(Path('models/model_metadata.json').read_text()); assert 'champion_model' in meta; pred=PhishGuardPredictor(); res=pred.predict_single('https://www.example.com', log_to_db=False); assert res['is_valid']; print('Validated champion:', meta['champion_model'], res['predicted_label'])"
                        """
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            if errorlevel 1 exit /b %errorlevel%
                            python -c "from pathlib import Path; import json; from src.predict import PhishGuardPredictor; assert Path('models/champion_pipeline.joblib').exists(); meta=json.loads(Path('models/model_metadata.json').read_text()); assert 'champion_model' in meta; pred=PhishGuardPredictor(); res=pred.predict_single('https://www.example.com', log_to_db=False); assert res['is_valid']; print('Validated champion:', meta['champion_model'], res['predicted_label'])"
                            if errorlevel 1 exit /b %errorlevel%
                        """
                    }
                }
            }
        }

        stage('8. Docker Image Build') {
            steps {
                script {
                    if (isUnix()) {
                        sh "docker build -t ${IMAGE_NAME}:${IMAGE_TAG} ."
                    } else {
                        bat "docker build -t ${IMAGE_NAME}:${IMAGE_TAG} ."
                    }
                }
            }
        }

        stage('9. Deployment Preparation') {
            steps {
                script {
                    if (isUnix()) {
                        sh """
                            set -e
                            rm -rf dist_hf
                            mkdir -p dist_hf/data/processed
                            cp app.py requirements.txt README.md LICENSE dist_hf/
                            cp -r src models assets dist_hf/
                            rm -rf dist_hf/src/__pycache__
                            cp data/processed/*.json dist_hf/data/processed/
                            . ${VENV_DIR}/bin/activate
                            python -c "from pathlib import Path; root=Path('dist_hf'); forbidden=['.env','.venv','Dockerfile','mlruns.db','data/raw']; assert all(not (root/p).exists() for p in forbidden); assert not list(root.rglob('*.db')) and not list(root.rglob('*.parquet')) and not list(root.rglob('__pycache__')); assert (root/'app.py').exists() and (root/'models/champion_pipeline.joblib').exists()"
                        """
                    } else {
                        bat """
                            if exist dist_hf (rmdir /s /q dist_hf || exit /b 1)
                            mkdir dist_hf\\data\\processed
                            if errorlevel 1 exit /b %errorlevel%
                            copy app.py dist_hf\\
                            if errorlevel 1 exit /b %errorlevel%
                            copy requirements.txt dist_hf\\
                            if errorlevel 1 exit /b %errorlevel%
                            copy README.md dist_hf\\
                            if errorlevel 1 exit /b %errorlevel%
                            copy LICENSE dist_hf\\
                            if errorlevel 1 exit /b %errorlevel%
                            xcopy /E /I /Y src dist_hf\\src
                            if errorlevel 1 exit /b %errorlevel%
                            if exist dist_hf\\src\\__pycache__ (rmdir /s /q dist_hf\\src\\__pycache__ || exit /b 1)
                            xcopy /E /I /Y models dist_hf\\models
                            if errorlevel 1 exit /b %errorlevel%
                            xcopy /E /I /Y assets dist_hf\\assets
                            if errorlevel 1 exit /b %errorlevel%
                            copy data\\processed\\*.json dist_hf\\data\\processed\\
                            if errorlevel 1 exit /b %errorlevel%
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            if errorlevel 1 exit /b %errorlevel%
                            python -c "from pathlib import Path; root=Path('dist_hf'); forbidden=['.env','.venv','Dockerfile','mlruns.db','data/raw']; assert all(not (root/p).exists() for p in forbidden); assert not list(root.rglob('*.db')) and not list(root.rglob('*.parquet')) and not list(root.rglob('__pycache__')); assert (root/'app.py').exists() and (root/'models/champion_pipeline.joblib').exists()"
                            if errorlevel 1 exit /b %errorlevel%
                        """
                    }
                }
            }
        }

        stage('10. Dependency Security Audit Gate') {
            steps {
                script {
                    int envAuditRc = 1
                    int distAuditRc = 1

                    if (isUnix()) {
                        sh """
                            set -e
                            . ${VENV_DIR}/bin/activate
                            pip check
                            pip freeze > ci-packages-freeze.txt
                        """
                        envAuditRc = sh(returnStatus: true, script: """
                            . ${VENV_DIR}/bin/activate
                            set +e
                            pip-audit --desc > pip-audit-env-report.txt 2>&1
                            AUDIT_RC=\$?
                            cat pip-audit-env-report.txt
                            exit \$AUDIT_RC
                        """)
                        distAuditRc = sh(returnStatus: true, script: """
                            . ${VENV_DIR}/bin/activate
                            set +e
                            pip-audit --desc -r dist_hf/requirements.txt > pip-audit-dist-report.txt 2>&1
                            AUDIT_RC=\$?
                            cat pip-audit-dist-report.txt
                            exit \$AUDIT_RC
                        """)
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            if errorlevel 1 exit /b %errorlevel%
                            pip check
                            if errorlevel 1 exit /b %errorlevel%
                            pip freeze > ci-packages-freeze.txt
                            if errorlevel 1 exit /b %errorlevel%
                        """
                        envAuditRc = bat(returnStatus: true, script: """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            if errorlevel 1 exit /b 99
                            pip-audit --desc > pip-audit-env-report.txt 2>&1
                            set AUDIT_RC=%errorlevel%
                            type pip-audit-env-report.txt
                            exit /b %AUDIT_RC%
                        """)
                        distAuditRc = bat(returnStatus: true, script: """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            if errorlevel 1 exit /b 99
                            pip-audit --desc -r dist_hf\\requirements.txt > pip-audit-dist-report.txt 2>&1
                            set AUDIT_RC=%errorlevel%
                            type pip-audit-dist-report.txt
                            exit /b %AUDIT_RC%
                        """)
                    }

                    if (envAuditRc != 0 || distAuditRc != 0) {
                        if (params.DEPLOY_TO_HF) {
                            error("BLOCKING SECURITY GATE FAILED: pip-audit did not pass (env rc=${envAuditRc}, dist rc=${distAuditRc}). Public deployment to Hugging Face Spaces is blocked.")
                        } else {
                            catchError(buildResult: 'UNSTABLE', stageResult: 'UNSTABLE') {
                                error("CI Dependency Audit FAILED (env rc=${envAuditRc}, dist rc=${distAuditRc}). Vulnerabilities remain; marking build UNSTABLE. See archived pip-audit reports.")
                            }
                        }
                    } else {
                        echo "Dependency security audit passed with 0 vulnerabilities across CI environment and dist_hf/requirements.txt."
                    }
                }
            }
        }

        stage('11. Deploy to Hugging Face Spaces (Approved)') {
            when {
                allOf {
                    expression { return params.DEPLOY_TO_HF }
                    anyOf {
                        branch 'main'
                        expression { env.GIT_BRANCH == 'origin/main' || env.GIT_BRANCH == 'main' }
                    }
                }
            }
            steps {
                input message: 'Approve deployment of PhishGuard AI to Hugging Face Spaces?', ok: 'Deploy'
                withCredentials([string(credentialsId: 'HF_TOKEN', variable: 'HF_TOKEN'),
                                 string(credentialsId: 'HF_SPACE_ID', variable: 'HF_SPACE_ID')]) {
                    script {
                        if (isUnix()) {
                            sh """
                                set -e
                                . ${VENV_DIR}/bin/activate
                                python -c "from huggingface_hub import HfApi; import os; api=HfApi(token=os.environ['HF_TOKEN']); api.upload_folder(folder_path='dist_hf', repo_id=os.environ['HF_SPACE_ID'], repo_type='space', delete_patterns=['Dockerfile', '*.db', '*.parquet'], commit_message='CI/CD Deploy Gradio Space Build ${IMAGE_TAG}')"
                            """
                        } else {
                            bat """
                                call ${VENV_DIR}\\Scripts\\activate.bat
                                if errorlevel 1 exit /b %errorlevel%
                                python -c "from huggingface_hub import HfApi; import os; api=HfApi(token=os.environ['HF_TOKEN']); api.upload_folder(folder_path='dist_hf', repo_id=os.environ['HF_SPACE_ID'], repo_type='space', delete_patterns=['Dockerfile', '*.db', '*.parquet'], commit_message='CI/CD Deploy Gradio Space Build ${IMAGE_TAG}')"
                                if errorlevel 1 exit /b %errorlevel%
                            """
                        }
                    }
                }
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: '*-results.xml'
            archiveArtifacts allowEmptyArchive: true, artifacts: '*-results.xml, pip-audit-*.txt, ci-packages-freeze.txt, dist_hf/requirements.txt, dist_hf/README.md, models/model_metadata.json, models/model_comparison.json, data/processed/validation_report.json, data/processed/spark_analytics.json'
        }
    }
}
