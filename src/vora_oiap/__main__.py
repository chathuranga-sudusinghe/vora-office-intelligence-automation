"""Start the API for local development: ``python -m vora_oiap``."""

import uvicorn

if __name__ == "__main__":
    # Fixed settings: this machine only, port 8000. Unlike the uvicorn command, it ignores
    # UVICORN_* environment variables.
    uvicorn.run("vora_oiap.main:app", host="127.0.0.1", port=8000)
