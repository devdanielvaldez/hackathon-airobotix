# VeriPaper — container build (core + agents + sandbox runtime)
# Daniel Valdez <hello@daniel-valdez.com>
FROM rust:1.95-slim AS build
WORKDIR /src
COPY core/ core/
RUN cargo build --release --manifest-path core/Cargo.toml

FROM python:3.12-slim
# workers get a real scientific stack; R is there for .rda / Bioconductor data
RUN apt-get update && apt-get install -y --no-install-recommends r-base-core ca-certificates && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir numpy pandas scipy statsmodels scikit-learn matplotlib openpyxl lifelines
WORKDIR /app
COPY --from=build /src/core/target/release/veripaper /app/core/target/release/veripaper
COPY agents/ agents/
COPY run.sh .env.example ./
ENV PYTHONPATH=/app/agents VERIPAPER_HOST=0.0.0.0 VERIPAPER_WORKSPACE=/data/workspace VERIPAPER_OUTPUT=/data/output
ENTRYPOINT ["./run.sh"]
