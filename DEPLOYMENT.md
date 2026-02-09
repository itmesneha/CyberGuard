# CyberGuard Deployment Guide

## Quick Start

### Local Development

1. **Install dependencies:**
   ```bash
   uv sync
   ```

2. **Run Streamlit app:**
   ```bash
   uv run streamlit run app/streamlit_app.py
   ```

3. **Access dashboard:**
   ```
   http://localhost:8501
   ```

### Docker Deployment

#### Prerequisites
- Docker Engine 20.10+
- Docker Compose 2.0+
- DriftCatcher API running (or accessible)

#### Build and Run

1. **Build the image:**
   ```bash
   docker build -t cyberguard:latest .
   ```

2. **Run with Docker Compose:**
   ```bash
   docker-compose up -d
   ```

3. **Access dashboard:**
   ```
   http://localhost:8080
   ```

4. **View logs:**
   ```bash
   docker-compose logs -f cyberguard
   ```

5. **Stop:**
   ```bash
   docker-compose down
   ```

#### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DRIFTCATCHER_API_URL` | `http://localhost:8000` | DriftCatcher API base URL |
| `STREAMLIT_SERVER_PORT` | `8080` | Streamlit web server port |
| `STREAMLIT_SERVER_ADDRESS` | `0.0.0.0` | Streamlit bind address |

**Example with custom DriftCatcher URL:**
```bash
docker run -d \
  -p 8080:8080 \
  -e DRIFTCATCHER_API_URL=http://192.168.1.100:8000 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/runtime:/app/runtime \
  cyberguard:latest
```

### Docker Compose with Custom Configuration

Edit `docker-compose.yml`:

```yaml
services:
  cyberguard:
    build: .
    ports:
      - "8080:8080"  # Change external port here
    environment:
      - DRIFTCATCHER_API_URL=http://your-api-host:8000
    volumes:
      - ./data:/app/data
      - ./runtime:/app/runtime
      - ./config:/app/config
```

## Production Deployment

### Option 1: Docker Swarm

```bash
# Initialize swarm
docker swarm init

# Deploy stack
docker stack deploy -c docker-compose.yml cyberguard

# Check services
docker service ls

# Scale if needed
docker service scale cyberguard_cyberguard=3
```

### Option 2: Kubernetes

**deployment.yaml:**
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cyberguard
spec:
  replicas: 2
  selector:
    matchLabels:
      app: cyberguard
  template:
    metadata:
      labels:
        app: cyberguard
    spec:
      containers:
      - name: cyberguard
        image: cyberguard:latest
        ports:
        - containerPort: 8080
        env:
        - name: DRIFTCATCHER_API_URL
          value: "http://driftcatcher-service:8000"
        volumeMounts:
        - name: data
          mountPath: /app/data
        - name: runtime
          mountPath: /app/runtime
      volumes:
      - name: data
        persistentVolumeClaim:
          claimName: cyberguard-data
      - name: runtime
        emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: cyberguard-service
spec:
  selector:
    app: cyberguard
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8080
  type: LoadBalancer
```

Deploy:
```bash
kubectl apply -f deployment.yaml
```

### Option 3: Cloud Platforms

#### AWS ECS

```bash
# Build and push to ECR
aws ecr create-repository --repository-name cyberguard
docker tag cyberguard:latest <account-id>.dkr.ecr.<region>.amazonaws.com/cyberguard:latest
aws ecr get-login-password | docker login --username AWS --password-stdin <account-id>.dkr.ecr.<region>.amazonaws.com
docker push <account-id>.dkr.ecr.<region>.amazonaws.com/cyberguard:latest

# Create ECS task definition and service via AWS Console or CLI
```

#### Google Cloud Run

```bash
# Build and push to GCR
docker tag cyberguard:latest gcr.io/<project-id>/cyberguard:latest
docker push gcr.io/<project-id>/cyberguard:latest

# Deploy to Cloud Run
gcloud run deploy cyberguard \
  --image gcr.io/<project-id>/cyberguard:latest \
  --platform managed \
  --port 8080 \
  --set-env-vars DRIFTCATCHER_API_URL=http://your-api-host:8000
```

#### Azure Container Instances

```bash
# Push to ACR
az acr login --name <registry-name>
docker tag cyberguard:latest <registry-name>.azurecr.io/cyberguard:latest
docker push <registry-name>.azurecr.io/cyberguard:latest

# Create container instance
az container create \
  --resource-group myResourceGroup \
  --name cyberguard \
  --image <registry-name>.azurecr.io/cyberguard:latest \
  --ports 8080 \
  --environment-variables DRIFTCATCHER_API_URL=http://your-api-host:8000
```

## Data Persistence

### Volume Mounts

The Docker container requires these volume mounts:

1. **Data Directory** (`/app/data`):
   - Contains CSV files with network traffic data
   - Required for event streaming
   - Example: `/host/path/data:/app/data`

2. **Runtime Directory** (`/app/runtime`):
   - Stores windowed CSV files for drift analysis
   - Cleared periodically, can use tmpfs for performance
   - Example: `/host/path/runtime:/app/runtime` or `tmpfs`

3. **Config Directory** (`/app/config`):
   - Configuration files (settings.yaml, topology.yaml)
   - Optional, defaults included in image
   - Example: `/host/path/config:/app/config`

### Using tmpfs for Performance

For high-throughput scenarios, mount runtime as tmpfs:

```yaml
services:
  cyberguard:
    volumes:
      - ./data:/app/data
      - ./config:/app/config
    tmpfs:
      - /app/runtime:size=1G,mode=1777
```

## Networking

### Connecting to External DriftCatcher API

#### Same Host (Docker)
```yaml
environment:
  - DRIFTCATCHER_API_URL=http://host.docker.internal:8000
```

#### Different Host
```yaml
environment:
  - DRIFTCATCHER_API_URL=http://192.168.1.100:8000
```

#### Docker Network (Shared Network)
```yaml
networks:
  - shared-network

networks:
  shared-network:
    external: true
```

Then:
```yaml
environment:
  - DRIFTCATCHER_API_URL=http://driftcatcher:8000
```

### Port Mapping

Default ports used:
- **8080**: Streamlit UI (configurable)
- **8000**: DriftCatcher API (external, not in this container)

Avoid conflicts with:
- 5000, 5001 (other services)
- 8501 (default Streamlit port)

Change ports in `docker-compose.yml`:
```yaml
ports:
  - "9000:8080"  # Access at http://localhost:9000
```

## Security Considerations

### 1. Network Isolation

Use Docker networks to isolate services:

```yaml
networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge

services:
  cyberguard:
    networks:
      - frontend
      - backend
  
  driftcatcher:
    networks:
      - backend
```

### 2. Read-Only Filesystem

For production, use read-only root filesystem:

```yaml
services:
  cyberguard:
    read_only: true
    tmpfs:
      - /tmp
      - /app/runtime
```

### 3. User Permissions

Run as non-root user:

```dockerfile
# Add to Dockerfile
RUN useradd -m -u 1000 cyberguard
USER cyberguard
```

### 4. Environment Variables

Use Docker secrets for sensitive data:

```yaml
services:
  cyberguard:
    secrets:
      - api_key
    environment:
      - DRIFTCATCHER_API_KEY_FILE=/run/secrets/api_key

secrets:
  api_key:
    file: ./secrets/api_key.txt
```

## Monitoring & Logging

### Health Checks

Built-in health check:
```bash
curl http://localhost:8080/_stcore/health
```

### Prometheus Metrics (Future)

Expose metrics endpoint:
```python
# Add to app/streamlit_app.py
from prometheus_client import start_http_server, Counter, Gauge

events_processed = Counter('cyberguard_events_processed', 'Total events processed')
attacks_detected = Counter('cyberguard_attacks_detected', 'Total attacks detected')
approval_requests = Gauge('cyberguard_pending_approvals', 'Pending approval requests')
```

### Log Aggregation

Forward logs to external system:

```yaml
services:
  cyberguard:
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

Or use log driver:
```yaml
logging:
  driver: "syslog"
  options:
    syslog-address: "tcp://logstash:5000"
```

## Troubleshooting

### Container Won't Start

```bash
# Check logs
docker logs cyberguard-app

# Check container status
docker ps -a

# Inspect container
docker inspect cyberguard-app
```

### DriftCatcher API Not Reachable

```bash
# Test from inside container
docker exec -it cyberguard-app curl http://host.docker.internal:8000/health

# Check network
docker network inspect cyberguard-network
```

### Permission Errors

```bash
# Fix volume permissions
chmod -R 755 data/ runtime/

# Or change ownership
chown -R 1000:1000 data/ runtime/
```

### Out of Memory

Increase container memory limit:
```yaml
services:
  cyberguard:
    mem_limit: 2g
    mem_reservation: 1g
```

### High CPU Usage

Limit CPU:
```yaml
services:
  cyberguard:
    cpus: '2.0'
    cpu_shares: 512
```

## Performance Tuning

### 1. Event Processing Speed

Adjust in Streamlit UI or via environment:
```yaml
environment:
  - CYBERGUARD_DEFAULT_SPEED=100  # events/sec
```

### 2. Window Size

Edit `config/settings.yaml`:
```yaml
window_size: 100  # Smaller = more frequent drift checks
```

### 3. Multi-Container Setup

Separate components:
```yaml
services:
  cyberguard-ui:
    # Streamlit only
  
  cyberguard-runner:
    # Background processing only
```

## Backup & Recovery

### Backup Critical Data

```bash
# Backup configuration
tar -czf cyberguard-config-$(date +%Y%m%d).tar.gz config/

# Backup runtime state (if needed)
tar -czf cyberguard-runtime-$(date +%Y%m%d).tar.gz runtime/
```

### Disaster Recovery

```bash
# Stop container
docker-compose down

# Restore data
tar -xzf cyberguard-config-20260209.tar.gz

# Restart
docker-compose up -d
```

## Updates & Maintenance

### Update Container

```bash
# Pull latest code
git pull

# Rebuild image
docker-compose build

# Restart with new image
docker-compose up -d

# Clean old images
docker image prune -f
```

### Zero-Downtime Updates

```bash
# Build new version
docker build -t cyberguard:v2 .

# Start new container
docker run -d --name cyberguard-v2 -p 8081:8080 cyberguard:v2

# Switch traffic (use load balancer or nginx)
# Then stop old container
docker stop cyberguard-v1
```

## Multi-Region Deployment

### Active-Active Setup

```
Region 1 (US-East)          Region 2 (EU-West)
┌─────────────────┐         ┌─────────────────┐
│  CyberGuard     │         │  CyberGuard     │
│  Instance 1     │         │  Instance 2     │
└─────────────────┘         └─────────────────┘
         │                           │
         └───────────┬───────────────┘
                     │
              ┌──────▼──────┐
              │  Shared DB  │
              │   (Redis)   │
              └─────────────┘
```

Use shared state backend:
```yaml
environment:
  - REDIS_URL=redis://shared-redis:6379
```

## Cost Optimization

### 1. Use Spot Instances (Cloud)
- AWS: EC2 Spot Instances
- GCP: Preemptible VMs
- Azure: Spot VMs

### 2. Auto-Scaling
```yaml
# Kubernetes HPA example
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: cyberguard-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: cyberguard
  minReplicas: 1
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

### 3. Resource Limits
```yaml
resources:
  limits:
    memory: "2Gi"
    cpu: "2000m"
  requests:
    memory: "1Gi"
    cpu: "500m"
```

## Support & Documentation

- **Architecture:** See [ARCHITECTURE.md](ARCHITECTURE.md)
- **Approval Workflow:** See [APPROVAL_WORKFLOW.md](APPROVAL_WORKFLOW.md)
- **Issues:** GitHub Issues
- **Discussions:** GitHub Discussions
