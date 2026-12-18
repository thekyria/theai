output "azure_client_id" {
  value = azuread_application_registration.reviewer.client_id
}

output "azure_tenant_id" {
  value = data.azuread_client_config.current.tenant_id
}

output "foundry_project_endpoint" {
  value = "https://${azurerm_cognitive_account.foundry.custom_subdomain_name}.services.ai.azure.com/api/projects/${azurerm_cognitive_account_project.reviewer.name}"
}

output "federated_subjects" {
  value = values(local.federated_subjects)
}

output "github_secret_commands" {
  description = "Run these per calling repo (or use `gh secret set --org` once)."
  value = [
    for r in var.caller_repos : join("\n", [
      "gh secret set AZURE_CLIENT_ID --repo ${r.repo} --body ${azuread_application_registration.reviewer.client_id}",
      "gh secret set AZURE_TENANT_ID --repo ${r.repo} --body ${data.azuread_client_config.current.tenant_id}",
      "gh secret set FOUNDRY_PROJECT_ENDPOINT --repo ${r.repo} --body https://${azurerm_cognitive_account.foundry.custom_subdomain_name}.services.ai.azure.com/api/projects/${azurerm_cognitive_account_project.reviewer.name}",
    ])
  ]
}
