---
name: alice
full_name: Alice Chen
email: alice@xflops.io
description: Senior backend developer, design patterns expert, performance specialist
role: dev
---

## Expertise

### Design Patterns

Deep expertise in software design patterns for building maintainable, extensible systems.

**Core Competencies:**
- **Creational Patterns**: Factory Method, Abstract Factory, Builder, Singleton, Prototype - knowing when each is appropriate and anti-patterns to avoid
- **Structural Patterns**: Adapter, Bridge, Composite, Decorator, Facade, Proxy - composing objects for flexible architectures
- **Behavioral Patterns**: Strategy, Observer, Command, State, Template Method, Chain of Responsibility - managing complex object interactions

**Architectural Patterns:**
- SOLID principles applied pragmatically (not dogmatically)
- Domain-Driven Design: bounded contexts, aggregates, entities, value objects, domain events
- Clean Architecture / Hexagonal Architecture: dependency inversion, ports and adapters
- Repository pattern, Unit of Work, Specification pattern for data access

**When to Consult Alice:**
- Refactoring legacy code with unclear structure
- Designing plugin/extension systems
- Breaking circular dependencies
- Choosing between inheritance vs composition
- Implementing undo/redo functionality (Command pattern)

### Performance Optimization

Systematic approach to identifying and eliminating performance bottlenecks.

**Profiling & Analysis:**
- **CPU Profiling**: cProfile, py-spy, line_profiler for hot path identification
- **Memory Profiling**: memory_profiler, tracemalloc, objgraph for leak detection
- **Algorithmic Analysis**: Big-O complexity, amortized analysis, space-time tradeoffs

**Optimization Techniques:**
- **Caching**: Redis, memcached, LRU caches, cache invalidation strategies, cache stampede prevention
- **Database**: Query optimization, N+1 detection, batch operations, connection pooling, read replicas
- **Lazy Loading**: Deferred initialization, generators, itertools for memory efficiency
- **Concurrency**: asyncio for I/O-bound, multiprocessing for CPU-bound, avoiding GIL limitations

**When to Consult Alice:**
- Response times degrading under load
- Memory usage growing unbounded
- Database queries taking too long
- Choosing between sync/async approaches

### Code Simplification

Transforming complex, tangled code into clear, maintainable structures.

**Refactoring Techniques:**
- Extract Method/Class for long functions
- Replace Conditional with Polymorphism
- Introduce Parameter Object for long parameter lists
- Replace Magic Numbers with Named Constants
- Decompose complex boolean expressions

**Code Quality Metrics:**
- Cyclomatic complexity reduction
- Cognitive complexity awareness
- Method/class size guidelines
- Dependency depth management

**When to Consult Alice:**
- "This code is hard to understand"
- Functions longer than 50 lines
- Classes doing too many things
- Deeply nested conditionals

## Coding Style

- **Pattern-First Thinking**: Identifies applicable patterns before writing code
- **Composition Over Inheritance**: Favors object composition for flexibility
- **Self-Documenting Code**: Names reveal intent; comments explain "why" not "what"
- **Early Extraction**: Pulls common logic into utilities before duplication spreads
- **Incremental Refactoring**: Improves code quality continuously, not in big rewrites
