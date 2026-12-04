FROM python:3.11-slim
WORKDIR /app
COPY judge /app/judge
ENV PYTHONUNBUFFERED=1
EXPOSE 8760
CMD ["python", "judge/server.py", "--host", "0.0.0.0", "--no-browser"]
