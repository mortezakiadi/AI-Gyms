FROM python:3.12-slim
RUN pip install --no-cache-dir fastmcp==2.13.1
WORKDIR /app
COPY . /app
EXPOSE 8000
CMD ["python", "server.py"]
