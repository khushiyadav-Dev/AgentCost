output "url" {
  description = "Open this in a browser"
  value       = "http://${aws_lb.app.dns_name}/dashboard"
}

output "health_url" {
  value = "http://${aws_lb.app.dns_name}/healthz"
}

output "ecr_repository_url" {
  description = "docker push target"
  value       = aws_ecr_repository.app.repository_url
}

output "cluster_name" {
  value = aws_ecs_cluster.app.name
}

output "service_name" {
  value = aws_ecs_service.app.name
}

output "log_group" {
  value = aws_cloudwatch_log_group.app.name
}

output "aws_account_id" {
  value = data.aws_caller_identity.current.account_id
}
