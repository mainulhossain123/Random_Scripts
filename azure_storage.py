import os
from azure.identity import InteractiveBrowserCredential
from azure.mgmt.resourcegraph import ResourceGraphClient
from azure.mgmt.resourcegraph.models import QueryRequest
from azure.storage.blob import BlobServiceClient

# Define variables
tenant_id = 'c6d260b3-0c63-4ced-b15b-ed462d08c5c4'  # Replace with your tenant ID
subscription_id = 'b6edf362-8bbd-473c-a86c-22d48d59264b'  # Replace with your subscription ID
web_app_name = 'yimatnetcore9rr56inte'  # Replace with your web application name
resource_group_name = 'imatnetcore9rr56inte'  # Replace with your resource group name
container_name = 'testfolder'  # Replace with your container name

# Authenticate using InteractiveBrowserCredential
credential = InteractiveBrowserCredential(tenant_id=tenant_id)

# Initialize Resource Graph client
resource_graph_client = ResourceGraphClient(credential)

# Query to find the storage account associated with the web application
query = f"""
Resources
| where type =~ 'Microsoft.Web/sites'
| where name == '{web_app_name}'
| project properties.siteConfig.azureStorageAccounts
"""
request = QueryRequest(subscriptions=[subscription_id], query=query)
response = resource_graph_client.resources(request)

# Extract storage account name
storage_accounts = response.data[0]['properties_siteConfig_azureStorageAccounts']
if not storage_accounts:
    print(f"No storage accounts found for web application '{web_app_name}'.")
    exit()

# Assuming the first storage account is the desired one
storage_account_name = list(storage_accounts.keys())[0]

# Construct the Blob Service Client
account_url = f"https://{storage_account_name}.blob.core.windows.net"
blob_service_client = BlobServiceClient(account_url, credential=credential)

# Access the specified container
container_client = blob_service_client.get_container_client(container_name)

# List and delete all blobs in the container
blobs = container_client.list_blobs()
for blob in blobs:
    blob_client = container_client.get_blob_client(blob)
    blob_client.delete_blob()
    print(f"Deleted blob: {blob.name}")

print(f"All blobs in container '{container_name}' have been deleted.")
