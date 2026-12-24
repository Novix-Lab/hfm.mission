FROM python:3.11-slim

WORKDIR /app
COPY data/ /app/data/
COPY solve.py /app/solve.py
RUN chmod -R a+rX /app && chmod 0777 /app
