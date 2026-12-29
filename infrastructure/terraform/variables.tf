variable "aws_profile" {
  type        = string
  description = "Named AWS CLI profile. Must be the personal account, never the Ennovara default."
  default     = "claimpaw-personal"

  validation {
    condition     = var.aws_profile != "default" && var.aws_profile != "vivi-deploy"
    error_message = "Use the claimpaw-personal profile. Do not deploy ClaimPaw with the Ennovara default or vivi-deploy credentials."
  }
}

variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "expected_account_id" {
  type        = string
  description = "Personal AWS account that is allowed to receive ClaimPaw resources."
  default     = "145732032202"
}

variable "project_name" {
  type    = string
  default = "claimpaw"
}

variable "environment" {
  type    = string
  default = "dev"
}

variable "enable_knowledge_base" {
  type        = bool
  description = "Create a Managed Knowledge Base. Leave false until apply is approved and policy documents are ready."
  default     = false
}

variable "enable_agentcore" {
  type        = bool
  description = "Create AgentCore Runtime and Gateway. Requires a pushed ARM64 image."
  default     = false
}

variable "agent_container_uri" {
  type        = string
  description = "ECR image URI for AgentCore Runtime, including tag."
  default     = ""
}

variable "lambda_package_path" {
  type        = string
  description = "Path to the packaged FastAPI Lambda zip."
  default     = "../../dist/claimpaw-api.zip"
}
