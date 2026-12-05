terraform {
  required_providers {
    aws = { source = "hashicorp/aws" }
  }
}

data "aws_region" "current" {}

data "aws_vpc" "default" {
  default = true
}

data "aws_subnet" "zone" {
  for_each          = var.nodes
  vpc_id            = data.aws_vpc.default.id
  availability_zone = "${data.aws_region.current.name}${each.value.zone_suffix}"
  default_for_az    = true
}

data "aws_ami" "al2023" {
  most_recent = true
  owners      = ["amazon"]
  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }
  filter {
    name   = "architecture"
    values = ["x86_64"]
  }
}

resource "aws_key_pair" "operator" {
  key_name   = "${var.name_prefix}-operator"
  public_key = var.public_key
}

# Ingress for 7000/7100 is added by the root module, which knows the IPs of all 8 nodes.
resource "aws_security_group" "node" {
  name        = "${var.name_prefix}-node"
  description = "Totally ordered multicast demo node"
  vpc_id      = data.aws_vpc.default.id

  ingress {
    description = "SSH from the operator"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.operator_cidr]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "node" {
  for_each                    = var.nodes
  ami                         = data.aws_ami.al2023.id
  instance_type               = var.instance_type
  subnet_id                   = data.aws_subnet.zone[each.key].id
  vpc_security_group_ids      = [aws_security_group.node.id]
  key_name                    = aws_key_pair.operator.key_name
  iam_instance_profile        = "LabInstanceProfile" # Learner Lab: no IAM of our own
  associate_public_ip_address = true

  tags = {
    Name    = each.key
    node_id = tostring(each.value.node_id)
    project = "tom-demo"
  }
}
