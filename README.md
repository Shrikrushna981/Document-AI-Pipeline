# Document AI Service

A comprehensive microservices-based Document AI service that processes documents through OCR and entity extraction using Google Document AI.

## Architecture

The service consists of 5 microservices:

1. **Orchestrator**: Handles initial request validation, base64 decoding, and transaction management
2. **Preprocessing**: Converts documents to JPEG format and splits multipage documents
3. **OCR**: Extracts text from images and classifies document types
4. **Entity Extraction**: Uses Google Document AI to extract structured entities
5. **Post Processing**: Applies custom processing to entities (special character removal, date normalization)
6. **Response Builder**: Formats the final response with extracted data

## Features

- Support for multiple document types (PAN Card, Aadhar Card, Driving License, Passport)
- Automatic document type classification based on keywords
- Multi-page document processing (PDF, TIFF)
- Google Document AI integration for entity extraction
- Comprehensive logging and transaction tracking
- Source validation and document type validation
- Confidence scoring for both OCR and entity extraction
- **Unique Transaction ID Generation**: Automatically appends `--` and 6-character random string to handle multiple requests with same txnId
- **Database Storage**: Automatic storage of request and response packets in SQL Server database tables (MAIN_REQUEST and MAIN_RESPONSE)
- **Entity Post-Processing**: Custom processing for entities including special character removal and date normalization

## Prerequisites

- Python 3.11+
## Document AI Service

A microservice-based Document AI application for OCR, document classification, and structured entity extraction using Google Document AI.

This repository contains a FastAPI-based service that:
- Accepts base64-encoded documents (PDF/images)
- Runs preprocessing and OCR
- Uses Google Document AI for entity extraction
- Applies post-processing and builds a structured JSON response
- Logs request and response packets to a SQL Server database for traceability



## Quick start

Prerequisites:
- Python 3.11+
- Docker (optional for container runs)
- Google Cloud project with Document AI enabled
- SQL Server (for request/response logging)

1. Copy env example and update values:

```cmd
copy env.example .env
```

2. Install dependencies (local dev):

```cmd
python -m pip install -r requirements.txt
```

3. Run locally:

```cmd
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

The service exposes:
- Health check: `GET /health`
- Process document: `POST /process-document`

See the "API" section below for request/response examples.

## Configuration

All runtime configuration is via environment variables. Use `env.example` as the template. Important values include:
- `GOOGLE_CLOUD_PROJECT_ID`, `GOOGLE_CLOUD_LOCATION` and processor IDs for Document AI
- `OCR_API_URL` (if using an external OCR service)
- SQL Server connection details for logging

Sensitive items (service account key files, `.env`) must never be committed. A `.gitignore` has been added to prevent common secrets and runtime files from being checked in (e.g., `**/key.json`, `services/service_account/`, `logs/`, `.env`).

If you deploy to Kubernetes, place configuration in a `ConfigMap` and secrets (keys) in `Secrets`.

## API (examples)

Process document — POST /process-document

Request body (JSON):

```json
{
  "txnId": "unique-transaction-id",
  "docType": ".pdf",
  "type": "sync",
  "documentBlob": "base64_encoded_document",
  "source": "KYC",
  "documentName": "document_name.pdf"
}
```

Response: a JSON structure containing `results`, status, `txnId`, and related metadata. See the full example in the old README for a full response sample.

Health: GET /health

```json
{ "status": "healthy", "service": "Document AI Service" }
```

## Docker & Kubernetes

Build the image locally:

```cmd
docker build -t document-ai-service .
```

Push to your registry and deploy using the provided `k8s-*.yaml` files. Use `k8s-configmap.yaml` for environment configuration and `k8s-deployment.yaml` to deploy the container.

## Database

Two tables are used for logging: `MAIN_REQUEST` and `MAIN_RESPONSE`. Create them in your SQL Server instance prior to running the service. Example DDLs were provided in the original README and remain valid.

## File structure

Key files and folders:

```
main.py                 # FastAPI application
requirements.txt        # Python dependencies
Dockerfile              # Docker build
env.example             # Template environment variables
config/                 # Configuration loader
services/               # Business logic per stage (orchestrator, preprocessing, ocr, etc.)
logs/                   # Runtime logs (ignored by git)
```



