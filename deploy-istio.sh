#!/usr/bin/env bash
# =============================================================================
# python-system Istio 一键部署脚本
#
# 用法:
#   ./deploy-istio.sh install         # 完整安装 (Istio + 微服务 + 治理 + 可观测性 + 验证)
#   ./deploy-istio.sh istio           # 仅安装 Istio 控制平面
#   ./deploy-istio.sh microservices   # 仅部署微服务 (Helm)
#   ./deploy-istio.sh governance      # 仅配置熔断/限流/网关
#   ./deploy-istio.sh observability   # 仅安装 Kiali/Prometheus/Grafana/Jaeger
#   ./deploy-istio.sh verify          # 验证部署
#   ./deploy-istio.sh test            # 运行治理测试 (fortio 压测熔断/限流)
#   ./deploy-istio.sh cleanup         # 清理全部环境
# =============================================================================
set -euo pipefail

ISTIO_VERSION="${ISTIO_VERSION:-1.20.0}"
NAMESPACE="${NAMESPACE:-default}"
CHART_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ADDONS_BASE="https://raw.githubusercontent.com/istio/istio/release-${ISTIO_VERSION%.*}/samples/addons"

log()  { echo -e "\033[1;32m[$(date +%H:%M:%S)] $*\033[0m"; }
warn() { echo -e "\033[1;33m[$(date +%H:%M:%S)] $*\033[0m"; }
die()  { echo -e "\033[1;31m[$(date +%H:%M:%S)] $*\033[0m" >&2; exit 1; }

need() { command -v "$1" >/dev/null 2>&1 || die "missing required tool: $1"; }

check_prereqs() {
    need kubectl
    need helm
    need istioctl
    kubectl cluster-info >/dev/null 2>&1 || die "cannot reach the Kubernetes cluster"
}

install_istio() {
    log "Installing Istio control plane..."
    istioctl install -f "${CHART_DIR}/istio-config/istio-config.yaml" -y
    log "Enabling sidecar injection on namespace '${NAMESPACE}'..."
    kubectl label namespace "${NAMESPACE}" istio-injection=enabled --overwrite
    log "Istio installed."
}

deploy_microservices() {
    log "Deploying microservices with Helm..."
    helm upgrade --install python-system "${CHART_DIR}/python-system-chart" \
        --namespace "${NAMESPACE}" \
        --create-namespace \
        --wait \
        --timeout 10m
    log "Microservices deployed. Restarting pods to ensure sidecar injection..."
    kubectl -n "${NAMESPACE}" rollout restart deployment/python-app deployment/python-app2 || true
    kubectl -n "${NAMESPACE}" rollout status deployment/python-app --timeout=5m
    kubectl -n "${NAMESPACE}" rollout status deployment/python-app2 --timeout=5m
    log "Running database migrations..."
    kubectl -n "${NAMESPACE}" exec deploy/python-app -- \
        python -m alembic -c python-app/alembic.ini upgrade head
    kubectl -n "${NAMESPACE}" exec deploy/python-app2 -- \
        python -m alembic -c python-app2/alembic.ini upgrade head
}

apply_governance() {
    log "Applying governance configurations (circuit breaking / rate limiting / gateway)..."
    kubectl apply -f "${CHART_DIR}/istio-config/destination-rule-circuit-breaking.yaml"
    kubectl apply -f "${CHART_DIR}/istio-config/envoy-filter-rate-limiting.yaml"
    kubectl apply -f "${CHART_DIR}/istio-config/gateway.yaml" || \
        warn "gateway.yaml failed (cert-manager CRDs missing? TLS 部分可先忽略)"
    kubectl apply -f "${CHART_DIR}/istio-config/virtual-service-gateway.yaml"
    log "Governance configurations applied."
}

install_observability() {
    log "Installing observability addons (Kiali / Prometheus / Grafana / Jaeger)..."
    for addon in prometheus grafana jaeger kiali; do
        kubectl apply -f "${ADDONS_BASE}/${addon}.yaml" || warn "failed to install ${addon}"
    done
    log "Observability addons installed."
}

verify() {
    log "=== Istio control plane ==="
    kubectl get pods -n istio-system
    log "=== Workloads (expect 2/2 READY with sidecar) ==="
    kubectl get pods -n "${NAMESPACE}"
    log "=== Governance resources ==="
    kubectl get gateway,virtualservice,destinationrule,envoyfilter -n "${NAMESPACE}"
    log "Verification completed."
}

run_tests() {
    log "Deploying fortio for load testing..."
    kubectl apply -f https://raw.githubusercontent.com/istio/istio/master/samples/httpbin/sample-client/fortio-deploy.yaml || true
    kubectl rollout status deployment/fortio --timeout=3m

    log "Testing east-west traffic (fortio -> python-app)..."
    kubectl exec fortio -- curl -s http://python-app:8080/rest/v1/items | head -5

    log "Testing rate limiting (200 requests @ 50 QPS, expect some 429)..."
    kubectl exec fortio -- fortio load -qps 50 -n 200 -quiet http://python-app:8080/rest/v1/items | grep -E "Code|Response" || true

    INGRESS_IP=$(kubectl get svc istio-ingressgateway -n istio-system \
        -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null || echo "127.0.0.1")
    log "Testing north-south traffic via ingress gateway (${INGRESS_IP})..."
    curl -s "http://${INGRESS_IP}/rest/v1/items" -H "Host: api.example.com" | head -5 || \
        warn "ingress gateway not reachable (LoadBalancer pending?)"
    log "Tests completed."
}

cleanup() {
    warn "Cleaning up python-system and Istio configurations..."
    kubectl delete -f "${CHART_DIR}/istio-config/virtual-service-gateway.yaml" --ignore-not-found=true
    kubectl delete -f "${CHART_DIR}/istio-config/gateway.yaml" --ignore-not-found=true
    kubectl delete -f "${CHART_DIR}/istio-config/envoy-filter-rate-limiting.yaml" --ignore-not-found=true
    kubectl delete -f "${CHART_DIR}/istio-config/destination-rule-circuit-breaking.yaml" --ignore-not-found=true
    helm uninstall python-system -n "${NAMESPACE}" --ignore-not-found 2>/dev/null || true
    kubectl delete deployment fortio --ignore-not-found=true
    log "Cleanup completed. (Istio control plane kept; use 'istioctl uninstall -y --purge' to remove)"
}

main() {
    local cmd="${1:-help}"
    case "${cmd}" in
        install)
            check_prereqs
            install_istio
            deploy_microservices
            apply_governance
            install_observability
            verify
            ;;
        istio)          check_prereqs; install_istio ;;
        microservices)  check_prereqs; deploy_microservices ;;
        governance)     check_prereqs; apply_governance ;;
        observability)  check_prereqs; install_observability ;;
        verify)         verify ;;
        test)           run_tests ;;
        cleanup)        cleanup ;;
        *)
            echo "Usage: $0 {install|istio|microservices|governance|observability|verify|test|cleanup}"
            exit 1
            ;;
    esac
}

main "$@"
