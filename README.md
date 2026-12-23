# kube_docker_lab

A container workflow exercise covering:

1. Build and test a Docker image locally, including installing application dependencies. **(Completed)**
2. Create an Amazon ECR repository with Terraform and push the image.
3. Create an Amazon EKS cluster with Terraform.
4. Deploy the image to EKS with Kubernetes manifests and verify the application.

The application is intentionally small so the exercise can focus on the container and deployment workflow.

## Project structure

```text
kube_docker_lab/
├── app/
│   ├── Dockerfile         # Image build instructions
│   ├── requirements.txt   # Pinned application dependency
│   └── server.py          # Flask HTTP application
└── README.md
```

Terraform and Kubernetes directories will be added in later stages.

## Stage 1: Build and run the Docker image

### Prerequisites

- Docker Desktop for Windows, using the WSL 2 backend when prompted
- Docker Desktop running before executing Docker commands

Python, AWS CLI, Terraform, and `kubectl` are not required for this stage. The base image supplies Python inside the container, and Docker installs the application dependencies while building the image.

Confirm that Docker is available:

```bat
docker version
docker run --rm hello-world
```

### Application and dependencies

`app/server.py` is a Flask application that listens on port `8080`.

| Request | Response |
| --- | --- |
| `GET /` | `hello from <hostname>` |
| `GET /healthz` | `ok` |
| Any other path | HTTP `404` |

The root endpoint displays the container hostname, which will help demonstrate different pods after the application is deployed to Kubernetes. The health endpoint will be suitable for Kubernetes readiness and liveness probes.

The server binds to `0.0.0.0`, allowing connections through Docker's port mapping. Binding only to `127.0.0.1` would restrict access to the container itself.

Flask is the application's third-party dependency. It is declared in `app/requirements.txt`:

```text
Flask==3.1.2
```

The exact version makes builds more repeatable. Flask also has its own dependencies, which pip installs automatically.

Flask's built-in server keeps this exercise simple. It is suitable for local development and this introductory lab, but it is not the server choice for a production deployment.

### Dockerfile

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY server.py .

USER 10001:10001

EXPOSE 8080

CMD ["python", "server.py"]
```

| Instruction | Purpose |
| --- | --- |
| `FROM python:3.12-slim` | Starts from a small Linux image containing Python 3.12 and pip. |
| `ENV PYTHONDONTWRITEBYTECODE=1` | Prevents Python from writing `.pyc` files. |
| `ENV PYTHONUNBUFFERED=1` | Sends Python output directly to the container logs. |
| `WORKDIR /app` | Sets the working directory for later instructions and the running container. |
| `COPY requirements.txt .` | Copies the dependency declaration into the image. |
| `RUN python -m pip install --no-cache-dir -r requirements.txt` | Installs Flask and its dependencies during the image build. `--no-cache-dir` avoids retaining pip's download cache in the image. |
| `COPY server.py .` | Copies the application into `/app/server.py` after the dependency layer. |
| `USER 10001:10001` | Runs the application as an unprivileged user and group instead of root. |
| `EXPOSE 8080` | Documents that the application listens on port 8080. This does not publish the port. |
| `CMD ["python", "server.py"]` | Starts the application when the container runs. |

Dependencies are installed at **build time**, not when the container starts. The resulting image contains the application code, Flask, and the other Python packages required to run it. Every container created from that image starts with the same packaged dependencies.

The requirements file is copied before the application code to make use of Docker's build cache. Changing only `server.py` allows Docker to reuse the dependency-installation layer. Changing `requirements.txt` causes that layer and subsequent layers to be rebuilt.

### Build the image

Run from the repository root:

```bat
docker build --platform linux/amd64 -t container-lab:local ./app
```

- `docker build` reads `app/Dockerfile` and builds an image.
- `--platform linux/amd64` produces an x86-64 Linux image, matching the planned EKS node architecture.
- `-t container-lab:local` assigns the repository name `container-lab` and tag `local`.
- `./app` is the build context, which makes the Dockerfile, requirements, and application available to Docker.

The build downloads dependencies from PyPI, so it requires internet access. The running container does not need to contact PyPI.

Confirm that the image exists:

```bat
docker image ls container-lab
```

### Run the container

```bat
docker run --rm -p 8080:8080 container-lab:local
```

- `docker run` creates and starts a container from the image.
- `-p 8080:8080` forwards port 8080 on Windows to port 8080 in the container.
- `--rm` removes the stopped container automatically. It does not remove the image.
- Leave this terminal running while testing. Press **Ctrl+C** to stop the container.

### Test the application

In a second terminal:

```bat
curl http://localhost:8080/
curl http://localhost:8080/healthz
```

Expected results:

```text
hello from <container-id>
ok
```

### Image versus container

An **image** is the packaged application, Python runtime, installed dependencies, filesystem, and startup configuration. A **container** is a running instance of that image. Multiple containers can be created from the same image.

At this point, the image exists only in the local Docker image store. It has not been published to AWS.

## Cleanup for this stage

Stop the foreground container with **Ctrl+C**. Because it was started with `--rm`, Docker removes the container automatically.

The image can remain available for the ECR stage. To remove it later:

```bat
docker image rm container-lab:local
```

## Next stage

Create an ECR repository with Terraform, authenticate Docker to ECR, tag the image with its versioned ECR URI, and push it. The EKS deployment will later reference that published image rather than rebuilding it.