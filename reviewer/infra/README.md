# reviewer/infra

Terraform for the reviewer's Azure side:

- a resource group and a Foundry resource (`AIServices`, project management on, API keys off)
- the `reviewer` Foundry project
- model deployments, from `var.deployments`
- an Entra app registration with federated credentials for each calling repo (OIDC, no client secret)
- the **Azure AI User** role for that app on the Foundry resource

Run it locally. It is not applied from CI.

## First time

1. Create a storage account for state once, by hand. The repo is public, so state
   must never be committed.

   ```bash
   az group create -n rg-tfstate -l eastus2
   ```

   ```bash
   az storage account create -n <unique-name> -g rg-tfstate --sku Standard_LRS --allow-blob-public-access false
   ```

   ```bash
   az storage container create -n tfstate --account-name <unique-name> --auth-mode login
   ```

   Your user needs **Storage Blob Data Contributor** on that account.

2. Copy `backend.hcl.example` to `backend.hcl` and `terraform.tfvars.example` to
   `terraform.tfvars`, then fill them in. Both copies are git-ignored.

3. Apply. You need Owner (or Contributor + User Access Administrator) on the
   subscription, and the right to create app registrations in Entra ID.

   ```bash
   az login && terraform init -backend-config=backend.hcl
   ```

   ```bash
   terraform apply
   ```

4. Set the GitHub secrets in each calling repo. The commands are printed by:

   ```bash
   terraform output -json github_secret_commands
   ```

## Adding a calling repo

Add it to `caller_repos` and apply again. This creates its two federated credentials.
An app registration allows at most 20, so about 10 repos. Past that, flexible
federated credentials (`azuread_application_flexible_federated_identity_credential`)
with a pattern match are an option.

## Known gaps

- `deployments` needs the exact `format`, `name` and `version` from the Foundry catalog.
  These are not confirmed yet for Kimi K3, Claude, Astra 6.3 and Neon.
- Partner models such as Claude may need a marketplace offer accepted before Terraform
  can deploy them. If that fails, deploy them in the portal and leave them out of `deployments`.
- The comment-trigger subject (`ref:refs/heads/<default-branch>`) is based on GitHub's
  documented rules but hasn't been tested yet. If `azure/login` fails, its error shows
  the subject GitHub sent.
