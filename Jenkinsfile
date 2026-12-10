pipeline {
  agent any
  options {
    timestamps()
    disableConcurrentBuilds()
  }
  triggers {
    cron('H 2 * * *')
  }
  environment {
    REGISTRY = 'docker.io/123ah'
    IMAGE_PREFIX = 'idea-generator'
    GIT_BASH = 'C:\\Program Files\\Git\\bin\\bash.exe'
    COMPOSE_PROJECT_NAME = "idea-generator-ci-${BUILD_NUMBER}"
    POSTGRES_PASSWORD = 'idea'
    POSTGRES_DB = 'idea_test'
    TEST_DATABASE_URL = 'postgresql://idea:idea@host.docker.internal:5432/idea_test'
    TEST_REDIS_URL = 'redis://host.docker.internal:6379/15'
  }
  stages {
    stage('Checkout') {
      steps {
        checkout scm
        script {
          env.TAG = bat(returnStdout: true, script: '@git rev-parse --short=7 HEAD').trim()
          def jobName = env.JOB_NAME.toLowerCase().replaceAll(/[^a-z0-9-]/, '-')
          env.COMPOSE_PROJECT_NAME = "ig-${jobName}-${env.BUILD_NUMBER}".take(63)
        }
      }
    }
    stage('Validate') {
      steps {
        bat '''
          @echo off
          docker run --rm -v "%WORKSPACE%:/workspace" -w /workspace python:3.12-slim sh -c "pip install ruff && ruff check services jobs eval"
          if errorlevel 1 exit /b 1
          docker compose config --quiet || exit /b 1
          "%GIT_BASH%" -n scripts\\deploy.sh scripts\\push_images.sh scripts\\smoke_test.sh scripts\\check_eval.sh scripts\\test_networkpolicy.sh
          if errorlevel 1 exit /b 1
        '''
      }
    }
    stage('Start test dependencies') {
      steps {
        bat '''
          @echo off
          docker compose up -d --wait postgres redis || exit /b 1
        '''
      }
    }
    stage('Test services') {
      steps {
        script {
          def serviceGroups = [
            'Batch 1': ['gateway', 'orchestrator', 'store', 'tools'],
            'Batch 2': ['kb', 'niches', 'ideation', 'scorer'],
            'Batch 3': ['model-server', 'verdict', 'critic', 'agentops']
          ]
          def branches = [:]
          serviceGroups.each { batchName, services ->
            def groupName = batchName
            def groupServices = services
            branches[groupName] = {
              groupServices.each { service ->
                withEnv(["SERVICE=${service}"]) {
                  bat '''
                    @echo off
                    docker run --rm ^
                      -e "TEST_DATABASE_URL=%TEST_DATABASE_URL%" ^
                      -e "TEST_REDIS_URL=%TEST_REDIS_URL%" ^
                      -e "VERDICT_CONFIG=/workspace/config/verdict.json" ^
                      -v "%WORKSPACE%:/workspace" -w /workspace ^
                      python:3.12-slim sh -c "pip install -r services/%SERVICE%/requirements-dev.txt ruff mypy && ruff check services/%SERVICE% && cd services/%SERVICE% && mypy src --ignore-missing-imports && python -m pytest -q"
                    if errorlevel 1 exit /b 1
                  '''
                }
              }
            }
          }
          parallel branches
        }
      }
    }
    stage('Publish images') {
      when {
        allOf {
          branch 'main'
          not { triggeredBy 'TimerTrigger' }
        }
      }
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub', usernameVariable: 'DOCKERHUB_USER', passwordVariable: 'DOCKERHUB_TOKEN')]) {
          bat '''
            @echo off
            powershell -NoProfile -Command "$env:DOCKERHUB_TOKEN | docker login -u $env:DOCKERHUB_USER --password-stdin"
            if errorlevel 1 exit /b 1
            "%GIT_BASH%" -c "./scripts/push_images.sh %TAG%"
            set "PUSH_STATUS=%ERRORLEVEL%"
            docker logout %REGISTRY% >NUL 2>&1
            exit /b %PUSH_STATUS%
          '''
        }
      }
    }
    stage('Deploy and smoke test') {
      when {
        allOf {
          branch 'main'
          not { triggeredBy 'TimerTrigger' }
        }
      }
      steps {
        withCredentials([file(credentialsId: 'idea-validator-kubeconfig', variable: 'KUBECONFIG')]) {
          bat '''
            @echo off
            "%GIT_BASH%" -c "./scripts/deploy.sh %TAG%" || exit /b 1
            "%GIT_BASH%" -c "./scripts/smoke_test.sh"
          '''
        }
      }
    }
    stage('Nightly evaluation') {
      when {
        allOf {
          branch 'main'
          triggeredBy 'TimerTrigger'
        }
      }
      steps {
        withCredentials([file(credentialsId: 'idea-validator-kubeconfig', variable: 'KUBECONFIG')]) {
          bat '''
            @echo off
            kubectl delete job evaluation -n idea-validator --ignore-not-found=true || exit /b 1
            kubectl create job evaluation -n idea-validator --image="%REGISTRY%/%IMAGE_PREFIX%-eval:%TAG%" || exit /b 1
            "%GIT_BASH%" -c "./scripts/check_eval.sh"
          '''
        }
      }
    }
  }
  post {
    always {
      bat 'docker compose down --volumes --remove-orphans'
    }
    failure {
      echo 'Pipeline failed; deployment and evaluation results must be checked before promotion.'
    }
  }
}
