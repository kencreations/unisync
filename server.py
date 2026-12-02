from time import perf_counter
started = perf_counter()
from app import create_app

app = create_app()
app.extensions['startup_ms'] = (perf_counter() - started) * 1000
