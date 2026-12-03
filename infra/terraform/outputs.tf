output "inventory" {
  value = local.all_nodes
}

output "instance_ids" {
  value = {
    "us-east-1" = [for n in module.virginia.nodes : n.instance_id]
    "us-west-2" = [for n in module.oregon.nodes : n.instance_id]
  }
}
