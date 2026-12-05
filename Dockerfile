FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .
# Run with --network host: the protocol and control ports are the instance's own.
CMD ["python", "-m", "tom.node.server", "--config", "/etc/tom/node.yaml"]
