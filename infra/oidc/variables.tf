variable "aws_region" {
  description = "AWS region for the ECR repository."
  type        = string
  default     = "us-east-1"
}

variable "github_owner" {
  description = "GitHub user or organization that owns the repository."
  type        = string
  default     = "asDaviesJr"
}

variable "github_repository" {
  description = "Repository name, without the owner."
  type        = string
  default     = "secure-cicd-template"
}

variable "github_branch" {
  description = "Only workflow runs on this branch can assume the role."
  type        = string
  default     = "main"
}

variable "role_name" {
  description = "Name of the IAM role that GitHub Actions assumes."
  type        = string
  default     = "github-actions-secure-cicd-template-deploy"
}

variable "ecr_repository_name" {
  description = "Name of the ECR repository the deploy workflow pushes to."
  type        = string
  default     = "secure-cicd-template-app"
}

variable "ecr_force_delete" {
  description = "Allow `terraform destroy` to delete the ECR repository even when it still contains images."
  type        = bool
  default     = true
}

variable "ecr_keep_images" {
  description = "Number of most recent images the ECR lifecycle policy keeps."
  type        = number
  default     = 10
}

variable "create_oidc_provider" {
  description = "Create the GitHub OIDC identity provider. Set to false if the AWS account already has one for token.actions.githubusercontent.com (an account can have only one)."
  type        = bool
  default     = true
}
