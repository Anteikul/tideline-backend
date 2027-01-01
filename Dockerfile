FROM python:3.14-alpine
WORKDIR /app
COPY server.py questions.json ./
USER nobody
ENV HOST=0.0.0.0 PORT=8080 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
CMD ["python", "server.py"]
