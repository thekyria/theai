variable "subscription_id" {
  description = "Azure subscription to deploy into."
  type        = string
}

variable "location" {
  description = "Azure region. Model availability differs by region; check the Foundry catalog."
  type        = string
  default     = "eastus2"
}

variable "name_prefix" {
  description = "Prefix for resource names. The Foundry subdomain must be globally unique."
  type        = string
  default     = "theai-reviewer"
}

variable "tags" {
  type    = map(string)
  default = {}
}

variable "deployments" {
  description = <<-EOT
    Model deployments, keyed by deployment name (the `deployment` value in models.yaml).
    format/name/version must match the Foundry catalog entry exactly. Models that need a
    marketplace offer accepted first (some partner models) may fail here; deploy those in
    the portal and leave them out of this map.
  EOT
  type = map(object({
    format   = string
    name     = string
    version  = optional(string)
    sku      = optional(string, "GlobalStandard")
    capacity = optional(number, 1)
  }))
  default = {}
}

variable "caller_repos" {
  description = <<-EOT
    GitHub repos ("owner/name") allowed to call the reviewer. Each gets two federated
    credentials: one for pull_request runs, one for issue_comment runs on its default branch.
    An app registration allows at most 20 federated credentials, so about 10 repos.
  EOT
  type = list(object({
    repo           = string
    default_branch = optional(string, "main")
  }))
}
