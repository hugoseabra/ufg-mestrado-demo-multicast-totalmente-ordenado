output "security_group_id" {
  value = aws_security_group.node.id
}

output "nodes" {
  value = {
    for name, inst in aws_instance.node : name => {
      node_id     = var.nodes[name].node_id
      public_ip   = inst.public_ip
      private_ip  = inst.private_ip
      zone        = inst.availability_zone
      region      = data.aws_region.current.name
      instance_id = inst.id
    }
  }
}
