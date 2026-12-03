variable "nodes" {
  description = "Nodes in this region: name => { node_id, zone_suffix }"
  type = map(object({
    node_id     = number
    zone_suffix = string
  }))
}

variable "instance_type" {
  type    = string
  default = "t3.micro"
}

variable "public_key" {
  description = "SSH public key imported in this region (vockey only exists in us-east-1)"
  type        = string
}

variable "operator_cidr" {
  description = "CIDR allowed to SSH (the operator's machine)"
  type        = string
}

variable "name_prefix" {
  type    = string
  default = "tom"
}
