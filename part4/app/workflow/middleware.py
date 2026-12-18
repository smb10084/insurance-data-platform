"""Development aid: report how many SQL statements each page issued (used to find and fix N+1 queries)."""
import time
from django.db import connection


class QueryCountMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_q, t0 = len(connection.queries_log), time.perf_counter()
        response = self.get_response(request)
        if getattr(response, "headers", None) is not None:
            response.headers["X-SQL-Queries"] = str(len(connection.queries_log) - start_q)
            response.headers["X-Response-ms"] = f"{(time.perf_counter() - t0) * 1000:.1f}"
        return response
