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
    COMPOSE_PROJECT_NAME = "idea-generator-ci-${BUILD_NUMBER}"
    TEST_DATABASE_URL = 'postgresql://idea:idea@localhost:5432/idea_test'
    TEST_REDIS_URL = 'redis://localhost:6379/15'
  }
  stages {
    stage('Checkout') {
      steps {
        checkout scm
        script {
          env.TAG = sh(returnStdout: true, script: 'git rev-parse --short=7 HEAD').trim()
        }
      }
    }
    stage('Validate') {
      steps {
        sh '''
          python3 -m venv .venv-ci
          .venv-ci/bin/pip install ruff
          .venv-ci/bin/ruff check services jobs eval
          docker compose config --quiet
          bash -n scripts/*.sh
        '''
      }
    }
    stage('Start test dependencies') {
      steps {
        sh '''
          docker compose up -d postgres redis
          for attempt in $(seq 1 30); do
            if docker compose exec -T postgres pg_isready -U idea -d idea_validator >/dev/null 2>&1 \
              && docker compose exec -T redis redis-cli ping 2>/dev/null | grep -q PONG; then
              break
            fi
            sleep 2
          done
          docker compose exec -T postgres pg_isready -U idea -d idea_validator
          docker compose exec -T redis redis-cli ping | grep -q PONG
          docker compose exec -T postgres createdb -U idea idea_test
        '''
      }
    }
    stage('Test services') {
      matrix {
        axes {
          axis {
            name 'SERVICE'
            values 'gateway', 'orchestrator', 'store', 'tools', 'kb', 'niches',
              'ideation', 'scorer', 'model-server', 'verdict', 'critic', 'agentops'
          }
        }
        stages {
          stage('Lint, type-check, and test') {
            steps {
              sh '''
                python3 -m venv ".venv-${SERVICE}"
                ".venv-${SERVICE}/bin/pip" install -r "services/${SERVICE}/requirements-dev.txt" ruff mypy
                ".venv-${SERVICE}/bin/ruff" check "services/${SERVICE}"
                (cd "services/${SERVICE}" && "../../.venv-${SERVICE}/bin/mypy" src --ignore-missing-imports)
                (cd "services/${SERVICE}" && VERDICT_CONFIG="$WORKSPACE/config/verdict.json" \
                  "../../.venv-${SERVICE}/bin/python" -m pytest -q)
              '''
            }
          }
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
          sh '''
            set -eu
            printf "%s" "$DOCKERHUB_TOKEN" | docker login -u "$DOCKERHUB_USER" --password-stdin
            trap 'docker logout "$REGISTRY" >/dev/null 2>&1 || true' EXIT
            ./scripts/push_images.sh "$TAG"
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
          sh '''
            ./scripts/deploy.sh "$TAG"
            ./scripts/smoke_test.sh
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
          sh '''
            kubectl delete job evaluation -n idea-validator --ignore-not-found=true
            kubectl create job evaluation -n idea-validator \
              --image="$REGISTRY/$IMAGE_PREFIX-eval:$TAG"
            ./scripts/check_eval.sh
          '''
        }
      }
    }
  }
  post {
    always {
      sh 'docker compose down --volumes --remove-orphans'
    }
    failure {
      echo 'Pipeline failed; deployment and evaluation results must be checked before promotion.'
    }
  }
}
