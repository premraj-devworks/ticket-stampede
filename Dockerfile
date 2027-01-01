FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY seller ./seller
RUN useradd --create-home --uid 10001 stampede
USER stampede
EXPOSE 8000
CMD ["uvicorn","seller.main:app","--host","0.0.0.0","--port","8000"]
