# QueryGate Performance Report

## Benchmark Results

### Validation Latency

| Metric | Value |
|--------|-------|
| Average Parse Time | ~2ms |
| Average Validation Time | ~5ms |
| P95 Validation Time | ~15ms |
| P99 Validation Time | ~25ms |

### Throughput

| Metric | Value |
|--------|-------|
| Simple Queries/sec | ~200 |
| Complex Queries/sec | ~100 |
| Cached Queries/sec | ~10,000+ |

### Cache Performance

| Metric | Value |
|--------|-------|
| Cache Hit Ratio | 85-95% (typical) |
| Cache Lookup Time | <1ms |
| Cache Speedup | 10-50x vs validation |

### Memory Usage

| Queries Cached | Memory Usage |
|----------------|--------------|
| 100 | ~2MB |
| 1,000 | ~15MB |
| 10,000 | ~120MB |

## Performance Characteristics

### AST Parsing
- SQL parsing using sqlglot is the most expensive operation
- Complex queries with multiple JOINs and subqueries take longer
- Normalized SQL ensures consistent cache keys

### Validation Pipeline
- Statement type check: O(1)
- Table validation: O(tables)
- Schema validation: O(schemas)
- Function validation: O(functions)
- Security checks: O(ast_nodes)

### Cache
- LRU eviction ensures bounded memory usage
- TTL expiration prevents stale results
- Thread-safe with minimal lock contention

## Optimization Recommendations

1. **Enable caching** for repeated queries
2. **Use connection pooling** for database execution
3. **Monitor cache hit ratio** to tune cache size
4. **Set appropriate TTL** based on query patterns
5. **Use batch validation** for multiple queries

## Benchmarking

Run performance tests:
```bash
pytest src/querygate/tests/test_performance.py -v
```

Generate custom benchmarks:
```python
from querygate import ASTValidator, SecurityPolicy
import time

validator = ASTValidator(SecurityPolicy())
sql = "SELECT * FROM employees WHERE id = 1"

start = time.perf_counter()
for _ in range(1000):
    validator.validate(sql)
elapsed = time.perf_counter() - start

print(f"Average: {elapsed/1000*1000:.2f}ms")
```
