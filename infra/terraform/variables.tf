variable "public_key_path" {
  description = "Path to the SSH public key imported into both regions"
  type        = string
  default     = "~/.ssh/tom-demo.pub"
}

variable "private_key_path" {
  description = "Matching private key, written into the Ansible inventory"
  type        = string
  default     = "~/.ssh/tom-demo"
}

variable "operator_cidr" {
  description = "CIDR allowed to SSH into the nodes, e.g. your public IP /32"
  type        = string
}

variable "topology" {
  description = "intra or inter. Informational: all 8 nodes always exist; Ansible decides which run"
  type        = string
  default     = "inter"
}
