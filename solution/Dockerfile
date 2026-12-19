# Two small search models, at fixed versions. To reuse a local copy: docker build --build-context models=<folder> .
FROM scratch AS models
ARG E5=https://huggingface.co/intfloat/multilingual-e5-small/resolve/614241f622f53c4eeff9890bdc4f31cfecc418b3
ARG RERANKER=https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1/resolve/1427fd652930e4ba29e8149678df786c240d8825
ADD --checksum=sha256:dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88 $E5/onnx/model_qint8_avx512_vnni.onnx /multilingual-e5-small/model.onnx
ADD --checksum=sha256:0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39 $E5/tokenizer.json /multilingual-e5-small/tokenizer.json
ADD --checksum=sha256:6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b $RERANKER/onnx/model_quint8_avx2.onnx /mmarco-mMiniLMv2-L12-H384-v1/model.onnx
ADD --checksum=sha256:62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626 $RERANKER/tokenizer.json /mmarco-mMiniLMv2-L12-H384-v1/tokenizer.json

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-fra && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=models / /models
ENV MODELS_DIR=/models
COPY . .
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
