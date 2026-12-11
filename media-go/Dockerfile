FROM golang:1.23-alpine AS builder
WORKDIR /src
COPY go.mod ./
COPY main.go ./
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-s -w" -o /out/selfix-media-go .

FROM alpine:3.21
RUN apk add --no-cache ffmpeg ca-certificates && addgroup -S app && adduser -S app -G app
COPY --from=builder /out/selfix-media-go /usr/local/bin/selfix-media-go
USER app
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/selfix-media-go"]
