FROM python@sha256:afc139a0a640942491ec481ad8dda10f2c5b753f5c969393b12480155fe15a63
ENV OPENBLAS_CORETYPE=ATOM OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    NPY_DISABLE_CPU_FEATURES=AVX2,AVX512F,FMA3
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements.txt
WORKDIR /work
CMD ["python", "forecast_adp.py"]
