"""Request timing without recording SQL, parameters, identities, or credentials."""
from time import perf_counter
from threading import Lock
from flask import g, has_request_context, request


def measure(name, started=None):
    if has_request_context() and hasattr(g, 'performance'):
        metrics = g.performance
        metrics[name] = metrics.get(name, 0) + (1 if started is None else (perf_counter() - started) * 1000)


def install(app):
    first = True
    lock = Lock()

    @app.before_request
    def begin():
        nonlocal first
        with lock:
            cold = first
            first = False
        g.performance = {'started': perf_counter(), 'first_request': cold}

    @app.after_request
    def finish(response):
        metrics = getattr(g, 'performance', {})
        elapsed = (perf_counter() - metrics.get('started', perf_counter())) * 1000
        values = [f'app;dur={elapsed:.2f}',
                  f'app_init;dur={app.extensions.get("startup_ms", app.extensions.get("init_ms", 0)):.2f}',
                  f'db_connect;dur={metrics.get("db_connect", 0):.2f}',
                  f'db_query;dur={metrics.get("db_query", 0):.2f}',
                  f'db_connections;desc="{metrics.get("db_connections", 0)}"',
                  f'db_queries;desc="{metrics.get("db_queries", 0)}"',
                  f'first_request;desc="{str(metrics.get("first_request", False)).lower()}"']
        existing = response.headers.get('Server-Timing')
        response.headers['Server-Timing'] = ', '.join(([existing] if existing else []) + values)
        app.logger.info('request_metrics endpoint=%s status=%s duration_ms=%.2f connections=%s queries=%s',
                        request.endpoint, response.status_code, elapsed,
                        metrics.get('db_connections', 0), metrics.get('db_queries', 0))
        return response

    @app.teardown_request
    def close_connections(_error):
        for conn in g.pop('_postgres_connections', {}).values():
            conn.close()
