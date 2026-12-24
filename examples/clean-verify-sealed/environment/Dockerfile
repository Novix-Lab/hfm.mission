FROM python:3.11-slim

WORKDIR /app
COPY data/ /app/data/
COPY predict.py /app/predict.py
RUN chmod -R a+rX /app && chmod 0777 /app
