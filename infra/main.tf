locals {
  tags = {
    Project   = var.project
    ManagedBy = "terraform"
    Owner     = var.owner
  }
}

data "aws_caller_identity" "current" {}

# Use the account's default VPC so this stays a small, readable module.
# A production setup would create its own VPC, private subnets and a NAT gateway.
data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}
