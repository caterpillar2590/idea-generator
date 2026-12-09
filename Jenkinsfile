pipeline {
  agent any
  options { timestamps() }
  environment {
    TAG = "${env.GIT_COMMIT ? env.GIT_COMMIT.take(7) : 'dev'}"
    REGISTRY = "docker.io/123ah"
  }
  stages {
    stage('Checkout') { steps { checkout scm } }
    stage('Build and Test') {
      steps {
        sh 'docker build -t gateway:$TAG services/gateway'
        sh 'docker build -t store:$TAG services/store'
        sh 'docker build -t tools:$TAG services/tools'
        sh 'docker build -t verdict:$TAG services/verdict'
      }
    }
    stage('Push') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'dockerhub', usernameVariable: 'DOCKERHUB_USER', passwordVariable: 'DOCKERHUB_TOKEN')]) {
          sh 'printf "%s" "$DOCKERHUB_TOKEN" | docker login -u "$DOCKERHUB_USER" --password-stdin'
          sh './scripts/push_images.sh "$TAG"'
        }
      }
    }
    stage('Deploy') {
      steps { sh './scripts/deploy.sh $TAG' }
    }
    stage('Smoke') {
      steps { sh './scripts/smoke_test.sh' }
    }
    stage('Nightly Evaluation') {
      when { triggeredBy 'TimerTrigger' }
      steps {
        sh 'kubectl apply -f k8s/eval-job.yaml'
        sh './scripts/check_eval.sh'
      }
    }
  }
  post {
    failure { echo 'Pipeline failed: deployment was not promoted' }
  }
}
