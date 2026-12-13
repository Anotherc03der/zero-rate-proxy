FROM alpine:3.21
ARG SINGBOX_VERSION=1.12.4
ARG SINGBOX_SHA256=8c770d34d27fa81c4d6533bfc75489d706c613831fc8234ca0a7be51e6af2a32
RUN apk add --no-cache nginx ca-certificates curl \
 && curl -fsSL -o /tmp/sb.tar.gz \
      "https://github.com/SagerNet/sing-box/releases/download/v${SINGBOX_VERSION}/sing-box-${SINGBOX_VERSION}-linux-amd64.tar.gz" \
 && echo "${SINGBOX_SHA256}  /tmp/sb.tar.gz" | sha256sum -c - \
 && tar xzf /tmp/sb.tar.gz -C /usr/local/bin --strip-components=1 \
      "sing-box-${SINGBOX_VERSION}-linux-amd64/sing-box" \
 && rm /tmp/sb.tar.gz
WORKDIR /app
COPY server.json nginx.conf entrypoint.sh ./
COPY site ./site
EXPOSE 8080
CMD ["sh", "/app/entrypoint.sh"]
