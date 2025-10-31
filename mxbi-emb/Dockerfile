FROM debian:bookworm-slim

WORKDIR /llama_app

RUN apt-get update && \
        apt-get install -y --no-install-recommends \
        curl \
        wget \
        vim \
        ssh \
        ca-certificates \
        && rm -rf /var/lib/apt/lists/*


# Copy your llamafile into the container
COPY mxbai-embed-large-v1-f16.llamafile .

RUN mv ./mxbai-embed-large-v1-f16.llamafile llama8b.llamafile
# Make sure it's executable
RUN chmod +x llama8b.llamafile

EXPOSE 8082:8082

CMD ["/bin/bash", "./llama8b.llamafile", "--server", "--nobrowser", "--embedding","--host", "0.0.0.0", "--port", "8082"]

