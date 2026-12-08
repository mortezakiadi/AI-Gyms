FROM python:3.12-slim
RUN pip install --no-cache-dir fastmcp==2.13.1
COPY certgym-server /opt/certgym
RUN mkdir -p /var/lib/certgym/state
WORKDIR /app
