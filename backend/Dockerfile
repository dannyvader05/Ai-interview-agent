# Backend API image. The code sandbox still runs as SIBLING containers on the host's
# Docker (via the mounted /var/run/docker.sock), so only the docker CLI is needed here.
FROM python:3.14-slim

COPY --from=docker:27-cli /usr/local/bin/docker /usr/local/bin/docker

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1 PORT=8000
EXPOSE 8000
CMD ["sh", "start.sh"]
