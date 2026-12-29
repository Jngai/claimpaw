output "aws_account_id" {
  value = local.account_id
}

output "frontend_bucket" {
  value = aws_s3_bucket.frontend.bucket
}

output "documents_bucket" {
  value = aws_s3_bucket.documents.bucket
}

output "cloudfront_domain" {
  value = aws_cloudfront_distribution.app.domain_name
}

output "api_endpoint" {
  value = aws_apigatewayv2_api.http.api_endpoint
}

output "cognito_user_pool_id" {
  value = aws_cognito_user_pool.owners.id
}

output "cognito_client_id" {
  value = aws_cognito_user_pool_client.dashboard.id
}

output "cognito_domain" {
  value = aws_cognito_user_pool_domain.owners.domain
}

output "agent_ecr_repository_url" {
  value = aws_ecr_repository.agent.repository_url
}

output "knowledge_base_id" {
  value = try(aws_bedrockagent_knowledge_base.policies[0].id, null)
}

output "agent_runtime_arn" {
  value = try(aws_bedrockagentcore_agent_runtime.agent[0].agent_runtime_arn, null)
}

output "gateway_url" {
  value = try(aws_bedrockagentcore_gateway.tools[0].gateway_url, null)
}
