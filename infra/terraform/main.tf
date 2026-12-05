# Two regions allowed by the AWS Academy Learner Lab: Virginia and Oregon (PRD §10).
# 8 x t3.micro, one replica per instance and per availability zone. No Elastic IP:
# `make wake` re-reads the public IPs after a restart (design §7).
terraform {
  required_version = ">= 1.5"
  required_providers {
    aws   = { source = "hashicorp/aws", version = "~> 5.0" }
    local = { source = "hashicorp/local", version = "~> 2.4" }
  }
}

provider "aws" {
  alias  = "virginia"
  region = "us-east-1"
}

provider "aws" {
  alias  = "oregon"
  region = "us-west-2"
}

locals {
  public_key = file(pathexpand(var.public_key_path))
  virginia = {
    "va-a" = { node_id = 1, zone_suffix = "a" }
    "va-b" = { node_id = 2, zone_suffix = "b" }
    "va-c" = { node_id = 3, zone_suffix = "c" }
    "va-d" = { node_id = 4, zone_suffix = "d" }
  }
  oregon = {
    "or-a" = { node_id = 5, zone_suffix = "a" }
    "or-b" = { node_id = 6, zone_suffix = "b" }
    "or-c" = { node_id = 7, zone_suffix = "c" }
    "or-d" = { node_id = 8, zone_suffix = "d" }
  }
}

module "virginia" {
  source        = "./modules/region"
  providers     = { aws = aws.virginia }
  nodes         = local.virginia
  public_key    = local.public_key
  operator_cidr = var.operator_cidr
}

module "oregon" {
  source        = "./modules/region"
  providers     = { aws = aws.oregon }
  nodes         = local.oregon
  public_key    = local.public_key
  operator_cidr = var.operator_cidr
}

locals {
  all_nodes = merge(module.virginia.nodes, module.oregon.nodes)
  node_cidrs = sort([for n in local.all_nodes : "${n.public_ip}/32"])
  runner_cidr = "${module.virginia.nodes["va-a"].public_ip}/32"
}

# Protocol port 7000: only the 8 nodes. Control port 7100: only va-a (runner and panel).
resource "aws_security_group_rule" "va_protocol" {
  provider          = aws.virginia
  type              = "ingress"
  from_port         = 7000
  to_port           = 7000
  protocol          = "tcp"
  cidr_blocks       = local.node_cidrs
  security_group_id = module.virginia.security_group_id
}

resource "aws_security_group_rule" "or_protocol" {
  provider          = aws.oregon
  type              = "ingress"
  from_port         = 7000
  to_port           = 7000
  protocol          = "tcp"
  cidr_blocks       = local.node_cidrs
  security_group_id = module.oregon.security_group_id
}

resource "aws_security_group_rule" "va_control" {
  provider          = aws.virginia
  type              = "ingress"
  from_port         = 7100
  to_port           = 7100
  protocol          = "tcp"
  cidr_blocks       = [local.runner_cidr]
  security_group_id = module.virginia.security_group_id
}

resource "aws_security_group_rule" "or_control" {
  provider          = aws.oregon
  type              = "ingress"
  from_port         = 7100
  to_port           = 7100
  protocol          = "tcp"
  cidr_blocks       = [local.runner_cidr]
  security_group_id = module.oregon.security_group_id
}

resource "local_file" "inventory" {
  filename        = "${path.module}/../ansible/inventory.yml"
  file_permission = "0644"
  content = yamlencode({
    all = {
      vars = {
        ansible_user                 = "ec2-user"
        ansible_ssh_private_key_file = pathexpand(var.private_key_path)
      }
      children = {
        nodes = {
          hosts = {
            for name, n in local.all_nodes : name => {
              ansible_host = n.public_ip
              private_ip   = n.private_ip
              node_id      = n.node_id
              region       = n.region
              zone         = n.zone
              instance_id  = n.instance_id
            }
          }
        }
        runner = { hosts = { "va-a" = {} } }
      }
    }
  })
}
