# Deployment Guide

## Docker Deployment

### Quick Start
```bash
cd src/querygate/deployment/docker
docker-compose up -d
```

### Custom Build
```bash
docker build -f src/querygate/deployment/docker/Dockerfile -t querygate:latest .
docker run -p 8000:8000 querygate:latest
```

## Kubernetes Deployment

### Apply Manifests
```bash
kubectl apply -f src/querygate/deployment/kubernetes/configmap.yaml
kubectl apply -f src/querygate/deployment/kubernetes/deployment.yaml
kubectl apply -f src/querygate/deployment/kubernetes/service.yaml
kubectl apply -f src/querygate/deployment/kubernetes/hpa.yaml
kubectl apply -f src/querygate/deployment/kubernetes/ingress.yaml
```

### Verify
```bash
kubectl get pods -l app=querygate
kubectl logs -l app=querygate
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `QUERYGATE_CACHE_SIZE` | 1024 | Max cache entries |
| `QUERYGATE_CACHE_TTL` | 300.0 | Cache TTL (seconds) |
| `QUERYGATE_RATE_LIMIT` | 100 | Rate limit per minute |
| `QUERYGATE_RATE_LIMIT_ENABLED` | true | Enable rate limiting |
| `QUERYGATE_ENABLE_METRICS` | true | Enable Prometheus metrics |
| `QUERYGATE_ENABLE_AUDIT` | true | Enable audit logging |
| `QUERYGATE_MAX_COMPLEXITY` | HIGH | Max query complexity |
| `QUERYGATE_MAX_JOINS` | 10 | Max JOINs allowed |
| `QUERYGATE_BLOCK_RECURSIVE_CTE` | true | Block recursive CTEs |
| `QUERYGATE_ENABLE_TELEMETRY` | false | Enable OpenTelemetry |
| `QUERYGATE_OTLP_ENDPOINT` | localhost:4317 | OTLP endpoint |

## Scaling

### Horizontal Pod Autoscaler
```yaml
minReplicas: 2
maxReplicas: 10
metrics:
  - cpu: 70%
  - memory: 80%
```

### Resource Limits
```yaml
resources:
  requests:
    memory: "256Mi"
    cpu: "250m"
  limits:
    memory: "512Mi"
    cpu: "500m"
```

## Monitoring

### Prometheus
- Metrics endpoint: `/metrics`
- Scrape interval: 15s

### Grafana
- Default dashboard included
- Access: http://localhost:3000

### OpenTelemetry
- Set `QUERYGATE_ENABLE_TELEMETRY=true`
- Configure `QUERYGATE_OTLP_ENDPOINT`
