FROM ghcr.io/prefix-dev/pixi:bookworm-slim

WORKDIR /app

COPY pixi.toml pixi.lock ./
RUN pixi install --frozen

COPY . .

RUN pixi run python navigator/web_viewer_build.py

ENV PYTHONPATH=.
ENV PORT=8080
EXPOSE 8080

CMD ["pixi", "run", "web-demo"]
