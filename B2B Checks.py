import csv
import requests
from datetime import datetime
import time

def retrieve_pingdom_checks(api_key):
    """Retrieve all Pingdom checks using the API"""
    url = 'https://api.pingdom.com/api/3.1/checks'
    headers = {'Authorization': f'Bearer {api_key}'}
    
    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        result = response.json()
        return result.get('checks', [])
    except requests.exceptions.RequestException as e:
        print(f"Failed to retrieve Pingdom checks: {e}")
        return []

def get_check_details(api_key, check_id):
    """Get detailed information for a specific check ID"""
    url = f'https://api.pingdom.com/api/3.1/checks/{check_id}'
    headers = {'Authorization': f'Bearer {api_key}'}
    
    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Failed to retrieve check details for ID {check_id}: {e}")
        return None

def has_b2b_tag(tags):
    """Check if the list of tags contains a 'b2b' tag"""
    if tags:
        for tag in tags:
            if tag.get('name') == 'b2b':
                return True
    return False

def extract_url_path(check_details):
    """Extract the URL path from the HTTP check configuration"""
    if check_details and 'check' in check_details:
        check = check_details['check']
        if 'type' in check and 'http' in check['type']:
            return check['type']['http'].get('url', 'N/A')
    return 'N/A'

def main():
    # Get API key
    api_key = 'zEbEAu_VNxQWBkenvLetuQrwhYgm_F0srrpcRLjjAZ-3aKMGO5nK1pRn5vNWeylI6TupRp4'
    
    # Get user input for target URLs
    target_urls_input = input("Enter the target URLs separated by commas: ")
    target_urls = [url.strip() for url in target_urls_input.split(",")]
    
    if not target_urls:
        print("No URLs provided. Exiting.")
        return
    
    # Step 1: Retrieve all Pingdom checks
    print("Retrieving Pingdom checks...")
    all_checks = retrieve_pingdom_checks(api_key)
    
    if not all_checks:
        print("No Pingdom checks found or error retrieving checks.")
        return
    
    # Step 2: Filter checks by the target URLs
    filtered_checks = []
    for check in all_checks:
        hostname = check.get('hostname', '')
        if hostname in target_urls:
            filtered_checks.append(check)
    
    if not filtered_checks:
        print("None of the specified URLs were found in Pingdom checks.")
        return
    
    # Step 3: Get detailed information for each filtered check
    results = []
    total_checks = len(filtered_checks)
    
    print(f"Found {total_checks} matching checks. Retrieving details...")
    
    for i, check in enumerate(filtered_checks, 1):
        check_id = check.get('id')
        check_name = check.get('name')
        hostname = check.get('hostname')
        
        print(f"Processing check {i}/{total_checks}: {check_name} ({hostname})")
        
        # Get detailed check information
        check_details = get_check_details(api_key, check_id)
        
        if check_details:
            # Extract the URL path from HTTP configuration
            url_path = extract_url_path(check_details)
            
            # Check if it has a b2b tag
            has_b2b = "Yes" if has_b2b_tag(check_details.get('check', {}).get('tags', [])) else "No"
            
            # Add result
            results.append([check_name, hostname, url_path, has_b2b])
        else:
            # If we couldn't get details, still add a row with placeholders
            results.append([check_name, hostname, "Error retrieving details", "Unknown"])
        
        # Add a small delay to avoid hitting rate limits
        time.sleep(1)
    
    # Step 4: Write results to CSV
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    filename = f"B2B CHECKS_{timestamp}.csv"
    
    with open(filename, mode='w', newline='') as csv_file:
        csv_writer = csv.writer(csv_file)
        # Write headers
        csv_writer.writerow(['Check Name', 'Target URL', 'URL Path', 'Has B2B Tag'])
        # Write data
        for result in results:
            csv_writer.writerow(result)
    
    print(f"Results have been written to {filename}")
    print(f"Processed {len(results)} checks out of {total_checks} matching checks.")

if __name__ == "__main__":
    main()