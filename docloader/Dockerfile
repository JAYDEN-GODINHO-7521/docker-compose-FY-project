FROM python:3.9-slim
WORKDIR /app
COPY dockloaderv2.py flaskdocload.py requirements.txt ./
RUN mkdir /app/data/ 
RUN pip install -r requirements.txt
EXPOSE 5001:5000
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "flaskdocload:app"]