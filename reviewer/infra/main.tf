data "azuread_client_config" "current" {}

resource "azurerm_resource_group" "this" {
  name     = "rg-${var.name_prefix}"
  location = var.location
  tags     = var.tags
}

# ---------------------------------------------------------------- Foundry

# A Foundry resource is an AIServices account with project management on.
resource "azurerm_cognitive_account" "foundry" {
  name                       = var.name_prefix
  resource_group_name        = azurerm_resource_group.this.name
  location                   = var.location
  kind                       = "AIServices"
  sku_name                   = "S0"
  custom_subdomain_name      = var.name_prefix
  project_management_enabled = true
  local_auth_enabled         = false # Entra ID only, no API keys
  tags                       = var.tags

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_cognitive_account_project" "reviewer" {
  name                 = "reviewer"
  cognitive_account_id = azurerm_cognitive_account.foundry.id
  location             = var.location
  display_name         = "PR reviewer"
  tags                 = var.tags

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_cognitive_deployment" "model" {
  for_each             = var.deployments
  name                 = each.key
  cognitive_account_id = azurerm_cognitive_account.foundry.id

  model {
    format  = each.value.format
    name    = each.value.name
    version = each.value.version
  }

  sku {
    name     = each.value.sku
    capacity = each.value.capacity
  }
}

# ---------------------------------------------------------------- identity for GitHub Actions

resource "azuread_application_registration" "reviewer" {
  display_name = "${var.name_prefix}-github"
  notes        = "Used by GitHub Actions (OIDC) to call Foundry for the PR reviewer. No client secrets."
}

resource "azuread_service_principal" "reviewer" {
  client_id = azuread_application_registration.reviewer.client_id
  owners    = [data.azuread_client_config.current.object_id]
}

locals {
  # The OIDC subject describes the calling repo's run, not the reusable workflow's repo.
  federated_subjects = merge([
    for r in var.caller_repos : {
      "${replace(r.repo, "/", "--")}--pr"      = "repo:${r.repo}:pull_request"
      "${replace(r.repo, "/", "--")}--comment" = "repo:${r.repo}:ref:refs/heads/${r.default_branch}"
    }
  ]...)
}

resource "azuread_application_federated_identity_credential" "github" {
  for_each       = local.federated_subjects
  application_id = azuread_application_registration.reviewer.id
  display_name   = each.key
  issuer         = "https://token.actions.githubusercontent.com"
  audiences      = ["api://AzureADTokenExchange"]
  subject        = each.value
}

# Data-plane access to models in the Foundry resource (Responses API and the Claude endpoint).
resource "azurerm_role_assignment" "reviewer_ai_user" {
  scope                = azurerm_cognitive_account.foundry.id
  role_definition_name = "Azure AI User"
  principal_id         = azuread_service_principal.reviewer.object_id
  principal_type       = "ServicePrincipal"
}
