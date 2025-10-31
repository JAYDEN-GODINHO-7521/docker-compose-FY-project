FROM python:3.9-slim
WORKDIR /mainchain
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY fetch.py flaskfile.py mainscript.py conv_memory.py ./
EXPOSE 5000:5000
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "flaskfile:app"]