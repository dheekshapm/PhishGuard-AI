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
                            . ${VENV_DIR}/bin/activate
                            python -m pip install --upgrade pip
                            pip install -r requirements-dev.txt
                        """
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            python -m pip install --upgrade pip
                            pip install -r requirements-dev.txt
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
                            . ${VENV_DIR}/bin/activate
                            ruff check src app.py tests
                            bandit -r src app.py -ll
                        """
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            ruff check src app.py tests
                            bandit -r src app.py -ll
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
                            . ${VENV_DIR}/bin/activate
                            pytest tests/test_features.py tests/test_security.py tests/test_data_loader.py tests/test_database.py tests/test_explain.py -v --junitxml=unit-results.xml
                        """
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            pytest tests/test_features.py tests/test_security.py tests/test_data_loader.py tests/test_database.py tests/test_explain.py -v --junitxml=unit-results.xml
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
                            . ${VENV_DIR}/bin/activate
                            pytest tests/test_etl.py tests/test_spark_etl.py tests/test_training_eval.py tests/test_app_integration.py -v --junitxml=integration-results.xml
                        """
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            pytest tests/test_etl.py tests/test_spark_etl.py tests/test_training_eval.py tests/test_app_integration.py -v --junitxml=integration-results.xml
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
                            . ${VENV_DIR}/bin/activate
                            python -c "from pathlib import Path; import json; assert Path('models/champion_pipeline.joblib').exists(); meta=json.loads(Path('models/model_metadata.json').read_text()); assert 'champion_model' in meta; print('Validated champion:', meta['champion_model'])"
                        """
                    } else {
                        bat """
                            call ${VENV_DIR}\\Scripts\\activate.bat
                            python -c "from pathlib import Path; import json; assert Path('models/champion_pipeline.joblib').exists(); meta=json.loads(Path('models/model_metadata.json').read_text()); assert 'champion_model' in meta; print('Validated champion:', meta['champion_model'])"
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
                            mkdir -p dist_hf/data/processed
                            cp app.py requirements.txt Dockerfile README.md LICENSE dist_hf/
                            cp -r src models assets dist_hf/
                            cp data/processed/*.json dist_hf/data/processed/
                        """
                    } else {
                        bat """
                            if not exist dist_hf\\data\\processed mkdir dist_hf\\data\\processed
                            copy app.py dist_hf\\
                            copy requirements.txt dist_hf\\
                            copy Dockerfile dist_hf\\
                            copy README.md dist_hf\\
                            copy LICENSE dist_hf\\
                            xcopy /E /I /Y src dist_hf\\src
                            xcopy /E /I /Y models dist_hf\\models
                            xcopy /E /I /Y assets dist_hf\\assets
                            copy data\\processed\\*.json dist_hf\\data\\processed\\
                        """
                    }
                }
            }
        }

        stage('10. Deploy to Hugging Face Spaces (Approved)') {
            when {
                anyOf {
                    branch 'main'
                    expression { env.GIT_BRANCH == 'origin/main' || env.GIT_BRANCH == 'main' }
                }
            }
            steps {
                input message: 'Approve deployment of PhishGuard AI to Hugging Face Spaces?', ok: 'Deploy'
                withCredentials([string(credentialsId: 'HF_TOKEN', variable: 'HF_TOKEN'),
                                 string(credentialsId: 'HF_SPACE_ID', variable: 'HF_SPACE_ID')]) {
                    script {
                        if (isUnix()) {
                            sh """
                                . ${VENV_DIR}/bin/activate
                                python -c "from huggingface_hub import HfApi; import os; api=HfApi(token=os.environ['HF_TOKEN']); api.upload_folder(folder_path='dist_hf', repo_id=os.environ['HF_SPACE_ID'], repo_type='space', commit_message='CI/CD Deploy Build ${IMAGE_TAG}')"
                            """
                        } else {
                            bat """
                                call ${VENV_DIR}\\Scripts\\activate.bat
                                python -c "from huggingface_hub import HfApi; import os; api=HfApi(token=os.environ['HF_TOKEN']); api.upload_folder(folder_path='dist_hf', repo_id=os.environ['HF_SPACE_ID'], repo_type='space', commit_message='CI/CD Deploy Build ${IMAGE_TAG}')"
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
        }
    }
}
