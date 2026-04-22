FROM python:3.11-slim

WORKDIR /app

# Abhängigkeiten installieren
RUN apt-get update && apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Python-Packages installieren
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Applikation kopieren
COPY app.py .
COPY templates/ templates/

# Uploads-Ordner erstellen
RUN mkdir -p /app/uploads

# Port exponieren
EXPOSE 5000

# Start
CMD ["python", "app.py"]
