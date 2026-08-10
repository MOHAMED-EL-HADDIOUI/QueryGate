"""
QueryGate FastAPI Demo.

Demonstrates FastAPI integration.
"""

from querygate.api import ValidateRequest, create_app

# Create application
app = create_app(
    title="QueryGate Demo API",
    description="Demo API for QueryGate integration",
)


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "QueryGate Demo API",
        "docs": "/docs",
        "health": "/api/v1/health",
    }


@app.post("/demo/validate")
async def demo_validate(request: ValidateRequest):
    """Demo validation endpoint."""
    from querygate import ASTValidator, SecurityPolicy

    validator = ASTValidator(SecurityPolicy())
    result = validator.validate(request.sql)

    return {
        "valid": result.is_valid,
        "sql": request.sql[:100],
        "violations": [
            {"type": v.violation_type.value, "message": v.message}
            for v in result.violations
        ],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)  # noqa: B104 - demo binds all interfaces for container use
