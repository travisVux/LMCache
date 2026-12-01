#!/usr/bin/env bash
# Install the isolated k8s-unit and k8s-mp runners next to the existing k8s one.
#
# Usage:
#   install.sh <UNIT_AGENT_TOKEN> <MP_AGENT_TOKEN>
#
# Arguments:
#   UNIT_AGENT_TOKEN  agent token of the Buildkite cluster holding queue k8s-unit
#   MP_AGENT_TOKEN    agent token of the existing Buildkite cluster (queue k8s-mp)
#
# Also removes the GitHub credentials of the existing k8s controller and caps
# its job pods. No runner gets GitHub credentials. Run once per K3s cluster; rerunning
# applies changes. The egress responders start in dry-run (audit) mode; see
# README.md for switching them to enforcement.
set -euo pipefail

export KUBECONFIG="${KUBECONFIG:-/etc/rancher/k3s/k3s.yaml}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNIT_TOKEN="${1:?Usage: $0 <UNIT_AGENT_TOKEN> <MP_AGENT_TOKEN>}"
MP_TOKEN="${2:?Usage: $0 <UNIT_AGENT_TOKEN> <MP_AGENT_TOKEN>}"
CHART=oci://ghcr.io/buildkite/helm/agent-stack-k8s
CHART_VERSION=0.38.0

# Namespaces and their limits first: the admission policy reads them, and
# job pods must never start without the policy in place.
kubectl apply -f "${HERE}/unit-namespace.yaml" -f "${HERE}/mp-namespace.yaml" \
    -f "${HERE}/k8s-namespace.yaml"

# The existing k8s controller drops its repository credentials before its
# namespace is bound to the policy, which denies pods that mount Secrets.
# The repository is public, so checkout needs none.
helm upgrade agent-stack-k8s "${CHART}" --version "${CHART_VERSION}" \
    --namespace buildkite --reuse-values \
    --set config.default-checkout-params=null \
    --set config.pod-spec-patch=null \
    --wait --timeout 3m

kubectl apply -f "${HERE}/admission-policy.yaml"

kubectl create namespace egress-guard --dry-run=client -o yaml | kubectl apply -f -
kubectl create configmap egress-responder -n egress-guard \
    --from-file=egress_responder.py="${HERE}/egress_responder.py" \
    --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f "${HERE}/egress-guard.yaml"
kubectl rollout restart -n egress-guard deployment/egress-proxy daemonset/egress-nflog
kubectl rollout status -n egress-guard deployment/egress-proxy --timeout=3m

helm upgrade --install agent-stack-k8s-unit "${CHART}" --version "${CHART_VERSION}" \
    --namespace buildkite-unit \
    --values "${HERE}/unit-values.yaml" \
    --set agentToken="${UNIT_TOKEN}" \
    --wait --timeout 3m

helm upgrade --install agent-stack-k8s-mp "${CHART}" --version "${CHART_VERSION}" \
    --namespace buildkite-mp \
    --values "${HERE}/mp-values.yaml" \
    --set agentToken="${MP_TOKEN}" \
    --wait --timeout 3m

echo "Installed k8s-unit (buildkite-unit) and k8s-mp (buildkite-mp)."
kubectl get pods -A | grep -E '^(buildkite-unit|buildkite-mp|egress-guard) '
