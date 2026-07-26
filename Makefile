.PHONY: help all install sync test lint format docker-up docker-down docker-logs migrate migrate-up migrate-down migrate-version migrate-create run-app run-app2 docker-build clean helm-deps helm-template helm-install helm-uninstall

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

all: lint test ## Lint + test

install sync: ## Install all workspace dependencies (uv sync --all-packages)
	uv sync --all-packages

test: ## Run all unit tests (pytest, asyncio auto mode)
	uv run pytest -v

lint: ## Run ruff lint + format check
	uv run ruff check .
	uv run ruff format --check .

format: ## Auto-fix lint issues and format code
	uv run ruff check --fix .
	uv run ruff format .

docker-up: ## Start infrastructure (PostgreSQL x2 + NATS) via Docker Compose
	docker compose up -d
	@echo "Waiting for services to be ready..."
	@sleep 5

docker-down: ## Stop and remove all containers
	docker compose down

docker-logs: ## Tail logs of the infrastructure services (PostgreSQL + NATS)
	docker compose logs -f postgres-app postgres-app2 nats

migrate: migrate-up ## Run database migrations (default: up)

migrate-up: ## Run all available migrations on both databases (alembic upgrade head)
	@echo "Running migrations for python-app (app_db)..."
	uv run --package python-app alembic -c python-app/alembic.ini upgrade head
	@echo "Running migrations for python-app2 (app2_db)..."
	uv run --package python-app2 alembic -c python-app2/alembic.ini upgrade head

migrate-down: ## Roll back last migration (use COUNT=n to roll back more)
	@COUNT=$(or $(COUNT),1); \
	echo "Rolling back $$COUNT migration(s) for python-app..."; \
	uv run --package python-app alembic -c python-app/alembic.ini downgrade -$$COUNT; \
	echo "Rolling back $$COUNT migration(s) for python-app2..."; \
	uv run --package python-app2 alembic -c python-app2/alembic.ini downgrade -$$COUNT

migrate-version: ## Show current migration version
	@echo "python-app:"; \
	uv run --package python-app alembic -c python-app/alembic.ini current; \
	echo "python-app2:"; \
	uv run --package python-app2 alembic -c python-app2/alembic.ini current

migrate-create: ## Create a new empty migration (usage: make migrate-create NAME=add_xxx)
	@if [ -z "$(NAME)" ]; then \
		echo "Error: NAME is required"; \
		echo "Usage: make migrate-create NAME=add_xxx"; \
		exit 1; \
	fi
	uv run --package python-app alembic -c python-app/alembic.ini revision -m "$(NAME)"
	uv run --package python-app2 alembic -c python-app2/alembic.ini revision -m "$(NAME)"

run-app: ## Run the item service locally (:8080)
	uv run --package python-app python -m python_app.main

run-app2: ## Run the order service locally (:8081)
	uv run --package python-app2 python -m python_app2.main

docker-build: ## Build service images (context must be repo root)
	docker build -f python-app/Dockerfile -t python-app:latest .
	docker build -f python-app2/Dockerfile -t python-app2:latest .

clean: ## Remove caches and build artifacts
	rm -rf .pytest_cache .ruff_cache htmlcov dist build
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

helm-deps: ## Update Helm Chart dependencies
	cd python-system-chart && helm dependency update

helm-template: ## Render Helm templates locally
	helm template python-system ./python-system-chart

helm-install: ## Deploy to Kubernetes
	helm install python-system ./python-system-chart --namespace python-system --create-namespace

helm-uninstall: ## Uninstall from Kubernetes
	helm uninstall python-system -n python-system
	kubectl delete namespace python-system

# =============================================================================
# Istio 服务治理命令
# =============================================================================

.PHONY: istio-install istio-uninstall istio-deploy istio-governance istio-verify istio-test istio-cleanup istio-dashboard istio-all

istio-install: ## Install Istio service mesh
	@echo "Installing Istio..."
	istioctl install -f istio-config/istio-config.yaml -y
	kubectl label namespace default istio-injection=enabled --overwrite
	@echo "Istio installed successfully"

istio-uninstall: ## Uninstall Istio service mesh
	istioctl uninstall -y --purge
	kubectl delete namespace istio-system --ignore-not-found=true

istio-deploy: ## Deploy microservices with Istio sidecar
	helm upgrade --install python-system ./python-system-chart \
		--namespace default \
		--create-namespace \
		--values python-system-chart/values.yaml \
		--wait \
		--timeout 10m

istio-governance: ## Apply service governance configurations (circuit breaking, rate limiting, API gateway)
	kubectl apply -f istio-config/destination-rule-circuit-breaking.yaml
	kubectl apply -f istio-config/envoy-filter-rate-limiting.yaml
	kubectl apply -f istio-config/gateway.yaml
	kubectl apply -f istio-config/virtual-service-gateway.yaml

istio-verify: ## Verify Istio deployment and configurations
	kubectl get pods -n istio-system
	kubectl get pods -n default
	kubectl get gateway,virtualservice,destinationrule,envoyfilter -n default

istio-test: ## Run service governance tests
	kubectl apply -f https://raw.githubusercontent.com/istio/istio/master/samples/httpbin/sample-client/fortio-deploy.yaml || true
	kubectl rollout status deployment/fortio
	kubectl exec fortio -- curl -s http://python-app:8080/rest/v1/items | head -20

istio-cleanup: ## Clean up Istio configurations and microservices
	kubectl delete -f istio-config/gateway.yaml --ignore-not-found=true
	kubectl delete -f istio-config/virtual-service-gateway.yaml --ignore-not-found=true
	kubectl delete -f istio-config/destination-rule-circuit-breaking.yaml --ignore-not-found=true
	kubectl delete -f istio-config/envoy-filter-rate-limiting.yaml --ignore-not-found=true
	helm uninstall python-system -n default --ignore-not-found=true

istio-dashboard: ## Open Istio dashboards (Kiali, Prometheus, Grafana, Jaeger)
	istioctl dashboard kiali &
	istioctl dashboard prometheus &
	istioctl dashboard grafana &
	istioctl dashboard jaeger &

istio-all: istio-install istio-deploy istio-governance ## Complete Istio setup (install + deploy + governance)
	@make istio-verify
