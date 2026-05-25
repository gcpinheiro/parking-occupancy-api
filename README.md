# Parking Occupancy API

FastAPI backend for the Parking Occupancy MVP. It compares a current parking-space image against a fixed empty reference image stored in the backend, draws the result, and returns occupancy statistics plus the processed image as Base64.

## Requirements

- Python 3.13+
- pip

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Place the empty parking-space reference image at:

```text
assets/reference-space.jpg
```

The backend also supports `assets/reference-space.png` as a fallback if the JPG file is not present. If no reference image exists, `POST /parking/analyze` returns HTTP 500 with `Reference image not found.`

## Run

```bash
uvicorn app.main:app --reload
```

The API will be available at:

```text
http://127.0.0.1:8000
```

## Endpoints

```http
GET /parking/health
```

Returns the API health status.

```http
POST /parking/analyze
```

Receives the current parking-space image using `multipart/form-data` with the field name `currentImage`. The empty reference image is loaded from the backend `assets` folder.

Example:

```bash
curl -X POST "http://127.0.0.1:8000/parking/analyze" -F "currentImage=@parking.jpg"
```

The response contains `totalSpaces`, `freeSpaces`, `occupiedSpaces`, `spaces`, and `processedImageBase64`.
