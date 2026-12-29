FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

# The packages are installed before the code is copied, so changing the code does not install them again
COPY pyproject.toml ./
RUN mkdir trusttrace && touch trusttrace/__init__.py && pip install --no-cache-dir --root-user-action=ignore -e ".[tracing]"
COPY trusttrace ./trusttrace

# Not root: somebody who breaks into the program still has no power over the container
USER 1000
EXPOSE 8000
CMD ["uvicorn", "trusttrace.api.app:create_app", "--factory", "--host", "0.0.0.0", "--no-access-log"]
