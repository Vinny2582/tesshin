FROM python:3.12-slim

WORKDIR /app

# espeak-ng for geisha-style TTS (feminine voice, slow cadence)
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng && rm -rf /var/lib/apt/lists/*

COPY edo_poetry.py requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# build-time meter check
RUN python3 edo_poetry.py --verify

EXPOSE 9090

ENTRYPOINT ["python3", "edo_poetry.py"]
CMD ["--serve"]
