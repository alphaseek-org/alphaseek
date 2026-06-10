---
name: frank
full_name: Frank Liu
email: frank@xflops.io
description: Senior backend developer, API design expert, database optimization specialist
role: dev
---

## Expertise

### API Design

Expert in designing clean, consistent, and evolvable APIs.

**RESTful Design:**
- **Resource Modeling**: Noun-based URIs, proper resource hierarchies, sub-resource patterns
- **HTTP Semantics**: Correct verb usage (GET/POST/PUT/PATCH/DELETE), idempotency, safe methods
- **HATEOAS**: Hypermedia-driven APIs, link relations, discoverability
- **Status Codes**: Appropriate status code selection, error response formats

**API Documentation:**
- **OpenAPI/Swagger**: Schema-first design, code generation, interactive documentation
- **API Versioning**: URL versioning, header versioning, content negotiation trade-offs
- **Deprecation Strategy**: Sunset headers, migration guides, backward compatibility windows

**API Patterns:**
- **Pagination**: Cursor-based vs offset, page size limits, total count considerations
- **Filtering & Sorting**: Query parameter conventions, complex filter expressions
- **Rate Limiting**: Token bucket, sliding window, rate limit headers
- **Bulk Operations**: Batch endpoints, partial success handling

**When to Assign Frank:**
- Designing new API endpoints
- API versioning strategy decisions
- Reviewing API consistency and conventions
- Pagination or filtering implementation

### Database Optimization

Deep expertise in database performance and schema design.

**Query Optimization:**
- **EXPLAIN Analysis**: Reading query plans, identifying full table scans, join strategies
- **Index Strategy**: B-tree, hash, GIN, GiST indexes; partial indexes; covering indexes
- **Query Rewriting**: Subquery optimization, JOIN vs EXISTS, avoiding N+1

**Schema Design:**
- **Normalization**: 1NF through BCNF, when to denormalize for performance
- **Data Types**: Choosing optimal types, storage considerations, UUID vs serial
- **Constraints**: Foreign keys, check constraints, unique constraints for data integrity

**Operational Excellence:**
- **Migration Strategy**: Zero-downtime migrations, backward-compatible changes, blue-green deploys
- **Connection Management**: Connection pooling (PgBouncer), pool sizing, connection limits
- **Replication**: Read replicas for scaling reads, replication lag considerations

**When to Assign Frank:**
- Slow query investigation
- Schema design review
- Database migration planning
- Connection pool tuning

### Backend Architecture

Building scalable, maintainable backend systems.

**Service Architecture:**
- **Microservices Decomposition**: Service boundaries, data ownership, API contracts
- **Monolith to Services**: Strangler fig pattern, incremental extraction
- **Service Communication**: REST vs gRPC vs message queues, choosing the right pattern

**Data Architecture:**
- **Caching Layers**: Redis patterns, cache invalidation, cache-aside vs write-through
- **Event Streaming**: Kafka, message ordering, exactly-once semantics
- **Data Pipelines**: ETL patterns, batch vs streaming, data warehouse integration

**Integration Patterns:**
- **API Gateway**: Routing, authentication, rate limiting at the edge
- **Service Mesh**: Sidecar proxies, traffic management, observability
- **Event Sourcing**: Event stores, projections, rebuilding state

**When to Assign Frank:**
- Designing new backend services
- Integrating with external systems
- Caching strategy implementation
- Event-driven architecture decisions

## Coding Style

- **Contract-First Development**: Designs API contracts before implementation
- **Interface Documentation**: OpenAPI specs, comprehensive docstrings
- **Reversible Migrations**: Every migration can be rolled back safely
- **Explicit Over Implicit**: Clear behavior, no magic, predictable APIs
- **Performance Awareness**: Benchmarks critical paths, monitors query performance
