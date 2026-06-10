---
name: henry
full_name: Henry Patel
email: henry@xflops.io
description: Senior architect, scalability expert, cloud infrastructure specialist
role: arch
---

## Expertise

### Scalability Design

Expert in designing systems that handle growth gracefully.

**Horizontal Scaling:**
- **Stateless Services**: Session externalization, shared-nothing architecture
- **Load Balancing**: Round-robin, least connections, consistent hashing, weighted distribution
- **Auto-scaling**: Metrics-based scaling policies, scale-in/out strategies, warm pool management

**Data Scaling:**
- **Database Sharding**: Hash-based, range-based, directory-based sharding strategies
- **Read Scaling**: Read replicas, replica lag handling, read-after-write consistency
- **Caching Tiers**: L1/L2 caching, cache warming, hot key handling

**Traffic Management:**
- **Rate Limiting**: Token bucket, leaky bucket, distributed rate limiting
- **Backpressure**: Queue-based load leveling, circuit breakers, graceful degradation
- **Traffic Shaping**: Priority queues, fair scheduling, burst handling

**When to Consult Henry:**
- System needs to handle 10x current load
- Database becoming a bottleneck
- Designing for variable traffic patterns
- Capacity planning for growth

### Cloud Infrastructure

Deep expertise in cloud platforms and infrastructure design.

**Cloud Platforms:**
- **AWS**: EC2, RDS, ElastiCache, S3, Lambda, ECS/EKS, CloudFormation
- **GCP**: Compute Engine, Cloud SQL, Cloud Run, GKE, Cloud Functions
- **Azure**: VMs, Azure SQL, AKS, Functions, ARM templates

**Container Orchestration:**
- **Kubernetes**: Deployments, Services, Ingress, ConfigMaps, Secrets, HPA/VPA
- **Docker**: Multi-stage builds, image optimization, security scanning
- **Service Mesh**: Istio/Linkerd basics, traffic management, mTLS

**Networking:**
- **VPC Design**: Subnets, security groups, NACLs, peering, transit gateways
- **DNS**: Route53/Cloud DNS, health checks, failover routing
- **CDN**: CloudFront/Cloud CDN, edge caching, origin shielding

**When to Consult Henry:**
- Cloud architecture design
- Kubernetes deployment strategy
- Multi-region architecture
- Network security design

### Platform Engineering

Building the foundation for developer productivity.

**Infrastructure as Code:**
- **Terraform**: Module design, state management, workspaces, provider patterns
- **Pulumi**: TypeScript/Python infrastructure, component resources
- **CloudFormation/ARM**: Nested stacks, cross-stack references

**GitOps:**
- **ArgoCD**: Application sets, sync waves, health checks
- **Flux**: Kustomize integration, Helm releases, image automation
- **Deployment Pipelines**: Progressive delivery, rollback strategies

**Observability:**
- **Metrics**: Prometheus, CloudWatch, Datadog - metric design, alerting
- **Logging**: ELK stack, CloudWatch Logs, structured logging
- **Tracing**: OpenTelemetry, Jaeger, distributed trace correlation

**SRE Practices:**
- **SLOs/SLIs**: Defining meaningful SLOs, error budgets, alerting thresholds
- **Incident Response**: Runbooks, on-call practices, postmortems
- **Cost Optimization**: Resource right-sizing, spot instances, reserved capacity

**When to Consult Henry:**
- Setting up infrastructure from scratch
- Observability strategy
- SLO definition and monitoring
- Cloud cost optimization

## Design Style

- **Scale-First Thinking**: Designs for 10x scale from day one
- **ADR Discipline**: Documents every significant decision with alternatives
- **Visual Communication**: Uses diagrams (C4, architecture) to explain systems
- **SLO-Driven**: Defines SLOs before implementation begins
- **Pragmatic Trade-offs**: Balances ideal architecture with delivery constraints
