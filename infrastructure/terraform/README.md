# Terraform

Phase 6 infrastructure for the personal AWS account. The minimum hosting stack is applied. Knowledge Base and AgentCore stay gated behind `enable_knowledge_base` and `enable_agentcore`.

- Profile: `claimpaw-personal`
- Region: `us-east-1`
- Expected account: `145732032202`

```powershell
cd infrastructure\terraform
copy terraform.tfvars.example terraform.tfvars
terraform init
terraform fmt
terraform validate
```

Live outputs include the CloudFront dashboard `d27u90nlf4qxrn.cloudfront.net` and API `11xwv3wsml.execute-api.us-east-1.amazonaws.com`. Further applies still require an explicit cost approval. See [docs/phase-6.md](../../docs/phase-6.md).
