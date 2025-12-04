import os
import csv
import sys
import subprocess
from datetime import datetime
from azure.identity import DeviceCodeCredential
from azure.mgmt.resourcegraph import ResourceGraphClient
from azure.mgmt.resourcegraph.models import QueryRequest, QueryRequestOptions
from azure.core.exceptions import ClientAuthenticationError

# Ensure required packages are installed
def ensure_dependencies():
    required_packages = ["azure-identity", "azure-mgmt-resourcegraph", "azure-core"]
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
        except ImportError:
            print(f"{package} not found. Installing...")
            subprocess.run([sys.executable, "-m", "pip", "install", package], check=True)

ensure_dependencies()

def read_query_from_file(file_path):
    """
    Read the query from the specified text file.
    """
    if not file_path:
        print("No file path provided. Exiting.")
        return None
    
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            query = file.read().strip()
        
        print(f"Query loaded from {file_path}:")
        print(query)
        return query
    except Exception as e:
        print(f"Error reading file: {e}")
        return None

def main():
    # Get configuration from environment variables
    tenant_id = os.environ.get('TENANT_ID')
    query_file = os.environ.get('QUERY_FILE', 'query.txt')
    output_dir = os.environ.get('OUTPUT_DIR', '/app')
    
    # Validate required environment variables
    if not tenant_id:
        print("Error: TENANT_ID environment variable is required.")
        sys.exit(1)
    
    # Read query from file
    query = read_query_from_file(query_file)
    if not query:
        sys.exit(1)
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    # Set up authentication
    try:
        print("Attempting device code authentication...")
        
        # Use DeviceCodeCredential with specified tenant
        credential = DeviceCodeCredential(tenant_id=tenant_id)
        
        # Force authentication to happen now to catch issues early
        token = credential.get_token("https://management.azure.com/.default")
        print("Device code authentication successful.")
        
        print("Creating Resource Graph client...")
        resource_graph_client = ResourceGraphClient(credential)
        
        # Setup query options
        options = QueryRequestOptions(result_format="objectArray")
        
        # Create query request
        request = QueryRequest(
            query=query,
            options=options,
            # Leave subscriptions list empty to query all accessible subscriptions in the tenant
            subscriptions=[]
        )
        
        # Execute the query
        print(f"Executing query on directory {tenant_id}...")
        results = resource_graph_client.resources(request)
        print(f"Query executed. Status: {results.total_records} records retrieved.")
        
        # Process and save results
        if results.data:
            print(f"Found {len(results.data)} records.")
            save_to_csv(results.data, output_dir)
        else:
            print("No records found in the specified directory.")
            
    except ClientAuthenticationError as auth_error:
        print(f"Authentication failed: {auth_error}")
        print("Possible causes:")
        print("1. Incorrect Tenant ID")
        print("2. Insufficient account permissions")
        print("3. Authentication was cancelled or failed")
        sys.exit(1)
    except Exception as e:
        print(f"An error occurred: {e}")
        sys.exit(1)

def save_to_csv(data, output_dir):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = os.path.join(output_dir, f"azure_resource_query_results_{timestamp}.csv")
    print(f"Preparing to save data to {filename}...")
    
    # Prepare data for CSV
    flattened_data = []
    for item in data:
        flat_item = {}
        
        # Recursively flatten nested dictionaries
        def flatten_dict(d, parent_key='', sep='_'):
            items = []
            for k, v in d.items():
                new_key = f"{parent_key}{sep}{k}" if parent_key else k
                
                if isinstance(v, dict):
                    items.extend(flatten_dict(v, new_key, sep=sep).items())
                elif isinstance(v, list):
                    # Convert list to string
                    items.append((new_key, ', '.join(map(str, v))))
                else:
                    items.append((new_key, v))
            return dict(items)
        
        # Flatten the dictionary
        flat_item = flatten_dict(item)
        
        flattened_data.append(flat_item)
    
    # Write to CSV
    if flattened_data:
        fieldnames = list(flattened_data[0].keys())
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(flattened_data)
            
            print(f"Results saved to {filename}")
        except Exception as e:
            print(f"Error saving CSV file: {e}")
    else:
        print("No data to save.")

if __name__ == "__main__":
    main()
