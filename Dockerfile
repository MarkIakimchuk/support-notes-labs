FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY alembic.ini .
COPY migrations migrations
COPY entrypoint.sh .
ENTRYPOINT ["/bin/sh", "/srv/entrypoint.sh"]
