# AgentCore Runtime container

AgentCore Runtime requires an ARM64 image. Build and push only after Terraform has created the ECR repository and you have approved `terraform apply`.

```powershell
$env:AWS_PROFILE="claimpaw-personal"
aws ecr get-login-password --region us-east-1 --profile claimpaw-personal
docker buildx build --platform linux/arm64 -f deploy/agent/Dockerfile -t claimpaw-agent:latest .
```

The HTTP protocol contract uses `GET /ping` and `POST /invocations`, and listens on port 8080.
