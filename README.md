# kube_docker_lab

A container workflow exercise covering:

1. Build and test a Docker image locally, including installing application dependencies. **(Completed)**
2. Configure AWS CLI access and select the local AWS profile. **(In progress)**
3. Create an Amazon ECR repository with Terraform and push the image.
4. Create an Amazon EKS cluster with Terraform.
5. Deploy the image to EKS with Kubernetes manifests and verify the application.

The application is intentionally small so the exercise can focus on the container and deployment workflow.

## Project structure

```text
kube_docker_lab/
├── app/
│   ├── Dockerfile         # Image build instructions
│   ├── requirements.txt   # Pinned application dependency
│   └── server.py          # Flask HTTP application
├── setup.rc               # Selects the AWS CLI profile for the current shell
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

## Stage 2: Configure the local AWS CLI profile

### Create an IAM access key

The exercise uses an **IAM user**, not IAM Identity Center and not the AWS account root user. Console access and CLI access are configured separately: an IAM username and password are used to sign in to the console, while the AWS CLI uses an access key.

1. Sign in to the AWS console as the IAM user.
2. Open **IAM** and select **Users**.
3. Select the IAM user and open its **Security credentials** tab.
4. Under **Access keys**, create an access key for CLI use.
5. Save the secret access key when it is displayed. It cannot be retrieved later.

Never commit the access key ID or secret access key to the repository, place them in the Dockerfile or application, or share them in chat. Keep the credentials in the standard AWS CLI configuration outside the project. An access key is a long-term credential; deactivate and delete it when it is no longer needed, and rotate it immediately if it is exposed.

The IAM user also needs permission to use ECR. Creating the repository requires Terraform to manage the ECR repository. Authenticating and pushing the image requires permission to obtain an ECR authorization token and upload image layers. A least-privilege policy should scope repository permissions to `container-lab` where supported and allow `ecr:GetAuthorizationToken` on `*`. The later EKS stage will require additional permissions.

### Create the local AWS CLI profile

The local AWS CLI profile used in this exercise is named `kube-docker-lab`:

```bash
aws configure --profile kube-docker-lab
```

Enter the IAM user's access key ID and secret access key when prompted. Choose an AWS region and use that region consistently when creating and accessing the ECR repository. The output format can be `json`.

By default, the AWS CLI reads credentials from `~/.aws/credentials` and other profile settings from `~/.aws/config`. On Windows, `~` refers to the user's home directory, such as `C:\Users\<username>`. These are user-level files outside the repository.

List the locally configured profile names with:

```bash
aws configure list-profiles
```

This lists profile names without displaying their secret credentials.

### Select the profile in each terminal session

The repository provides `setup.rc`:

```bash
export AWS_PROFILE="kube-docker-lab"
```

The environment variable applies only to the current shell and processes started from it. A newly opened terminal does not inherit it, so source this file again before running AWS CLI or Terraform commands.

Because `setup.rc` uses shell `export` syntax, run it from the repository root in **Git Bash or WSL**:

```bash
source setup.rc
```

Confirm which profile and identity the shell will use:

```bash
printf '%s\n' "$AWS_PROFILE"
aws configure list
aws sts get-caller-identity
```

The profile should be `kube-docker-lab`, and the caller identity should show the expected AWS account and IAM user ARN. The CLI should not be using the root user.

`setup.rc` selects a profile; it does not log in or create credentials. It is also not a command to execute as a standalone program. Running `source setup.rc` updates the current shell, whereas executing it as a separate process would lose the environment change when that process exits.

## Next stage

Create an ECR repository with Terraform, authenticate Docker to ECR, tag the image with its versioned ECR URI, and push it. The EKS deployment will later reference that published image rather than rebuilding it.