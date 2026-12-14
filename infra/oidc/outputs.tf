output "role_arn" {
  description = "Set this as the repository variable AWS_ROLE_ARN."
  value       = aws_iam_role.deploy.arn
}

output "ecr_repository_name" {
  description = "Set this as the repository variable ECR_REPOSITORY if you changed the default."
  value       = aws_ecr_repository.app.name
}

output "ecr_repository_url" {
  description = "Registry URL of the ECR repository."
  value       = aws_ecr_repository.app.repository_url
}

output "oidc_provider_arn" {
  description = "ARN of the GitHub OIDC identity provider used by the role."
  value       = local.oidc_provider_arn
}

output "allowed_subject" {
  description = "The only OIDC subject the role trusts."
  value       = local.allowed_subject
}
