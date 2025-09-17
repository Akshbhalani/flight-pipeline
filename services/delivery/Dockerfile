FROM tiangolo/uvicorn-gunicorn-fastapi:python3.11

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app
COPY app.py .

# the base image already starts: uvicorn app.main:app
# For our single-file app, override to app:app and port 8080
ENV PORT=8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
