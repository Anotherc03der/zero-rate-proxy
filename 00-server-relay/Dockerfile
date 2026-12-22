FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates nginx-light \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
# sing-box is NOT in this repo — place the static binary here before building
# (see README: upstream releases, or `go build` from source).
COPY sing-box /app/sing-box
COPY server.json /app/server.json
COPY nginx.conf /app/nginx.conf
COPY entrypoint.sh /app/entrypoint.sh
COPY site/ /app/site/
RUN chmod +x /app/sing-box /app/entrypoint.sh
EXPOSE 8080
# TLS is terminated upstream — Cloud Run at the platform edge, or the edge
# front's own HTTPS hop. Inside the container everything is plain HTTP:
# nginx owns :8080, sing-box serves /ws on 127.0.0.1:8081 and /up on :8082.
# For direct (no-front) deployments, terminate TLS in nginx or re-add the
# tls block to the sing-box inbound instead.
CMD ["/app/entrypoint.sh"]
