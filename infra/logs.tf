resource "aws_cloudwatch_log_group" "app" {
  name              = "/ecs/${var.project}"
  retention_in_days = 14

  tags = { Name = "${var.project}-logs" }
}
