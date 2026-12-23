from flask import Flask
from socket import gethostname


app = Flask(__name__)


@app.get("/")
def index():
    return f"hello from {gethostname()}\n"


@app.get("/healthz")
def health():
    return "ok\n"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)