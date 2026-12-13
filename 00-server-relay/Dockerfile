FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates openssl \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY sing-box /app/sing-box
COPY server.json /app/server.json
COPY cert.pem /app/cert.pem
COPY key.pem /app/key.pem
RUN chmod +x /app/sing-box
EXPOSE 8080
CMD ["/app/sing-box", "run", "-c", "/app/server.json"]
