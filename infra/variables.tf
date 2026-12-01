variable "aws_region" {
  description = "AWS region to deploy into"
  type        = string
  default     = "ap-south-1"
}

variable "project" {
  description = "Name prefix for every resource"
  type        = string
  default     = "agentcost"
}

variable "owner" {
  description = "Who owns this stack (shows up in tags)"
  type        = string
  default     = "khushi"
}

variable "image_tag" {
  description = "Container image tag to deploy from ECR"
  type        = string
  default     = "latest"
}

variable "task_cpu" {
  description = "Fargate CPU units (256 = 0.25 vCPU)"
  type        = number
  default     = 256
}

variable "task_memory" {
  description = "Fargate memory in MiB"
  type        = number
  default     = 512
}

variable "desired_count" {
  description = "How many tasks to run"
  type        = number
  default     = 1
}

variable "budget_usd" {
  description = "Daily budget the app alerts on"
  type        = string
  default     = "5.00"
}

variable "require_api_key" {
  description = "1 = reject calls without a valid X-API-Key"
  type        = string
  default     = "0"
}
