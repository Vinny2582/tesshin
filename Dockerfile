FROM python:3.12-slim

WORKDIR /app

# ffmpeg provides ffplay for local playback; edge-tts needs network
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*

COPY edo_poetry.py requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# build-time meter check
RUN python3 edo_poetry.py --verify

EXPOSE 9090

ENTRYPOINT ["python3", "edo_poetry.py"]
CMD ["--serve"]
