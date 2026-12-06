#!/usr/bin/env bash
# Поднятие Kubernetes-профиля лабораторной (kind + operators + манифесты)
set -euo pipefail

kind create cluster --name lab6 || true
kubectl cluster-info --context kind-lab6

# Spark Operator
helm repo add spark-operator https://googlecloudplatform.github.io/spark-on-k8s-operator
helm repo add flink-operator-repo https://downloads.apache.org/flink/flink-kubernetes-operator-1.3.1/
helm repo update
helm upgrade --install spark-operator spark-operator/spark-operator \
  --namespace spark-operator --create-namespace
helm upgrade --install flink-kubernetes-operator \
  flink-operator-repo/flink-kubernetes-operator --namespace flink --create-namespace

kubectl apply -f kubernetes/spark-operator/spark-operator.yaml
kubectl apply -f kubernetes/flink-operator/flink-operator.yaml
kubectl apply -f kubernetes/manifests/

# Валидация GPU-манифеста без кластера с NVIDIA (см. README)
kubectl --dry-run=client apply -f kubernetes/manifests/gpu-job.yaml && \
  echo "gpu-job.yaml: манифест валиден (dry-run)"
