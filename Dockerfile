FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml .
COPY src ./src
RUN pip install --no-cache-dir . && useradd --create-home app && mkdir data && chown -R app:app /app
COPY --chown=app:app main.py .
USER app
ENV PYTHONUNBUFFERED=1
CMD ["python", "main.py"]
