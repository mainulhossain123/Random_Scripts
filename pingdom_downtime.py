import requests
import datetime
import argparse
from datetime import datetime, timedelta
import csv
import os
import concurrent.futures
from typing import Dict, List, Any, Optional
import getpass

class PingdomDowntimeTracker:
    """
    A tool to track and report downtimes for multiple sites using the Pingdom API.
    """
    
    def __init__(self, api_token: str):
        """
        Initialize the tracker with your Pingdom API token.
        
        Args:
            api_token: Your Pingdom API token
        """
        self.api_token = api_token
        # Updated headers with the proper format for Pingdom API authentication
        self.headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Accept": "application/json"
        }
        # Cache for checks to avoid repeated API calls
        self.checks_cache = None
    
    def get_checks(self) -> List[Dict[str, Any]]:
        """
        Get all checks from Pingdom account.
        
        Returns:
            List of check dictionaries
        """
        # Return cached checks if available
        if self.checks_cache is not None:
            return self.checks_cache
            
        try:
            response = requests.get(
                "https://api.pingdom.com/api/3.1/checks",
                headers=self.headers
            )
            
            response.raise_for_status()  # Raise an exception for 4XX/5XX responses
            
            self.checks_cache = response.json()["checks"]
            return self.checks_cache
        except requests.exceptions.RequestException as e:
            print(f"API Request Error: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response content: {e.response.text}")
            raise Exception(f"Failed to get checks: {str(e)}")
    
    def find_check_id(self, site_name: str) -> Optional[int]:
        """
        Find the check ID for a specific site.
        
        Args:
            site_name: Name of the site to find
            
        Returns:
            Check ID if found, None otherwise
        """
        checks = self.get_checks()
        
        # Try to find an exact match first
        for check in checks:
            if site_name.lower() == check["name"].lower():
                return check["id"]
        
        # If no exact match, look for partial matches
        for check in checks:
            if site_name.lower() in check["name"].lower():
                return check["id"]
            
            # Also check the hostname/URL if available
            if "hostname" in check and site_name.lower() in check["hostname"].lower():
                return check["id"]
        
        return None
    
    def get_outages(self, check_id: int, start_time: int, end_time: int) -> List[Dict[str, Any]]:
        """
        Get outages for a specific check within a time frame.
        
        Args:
            check_id: ID of the check
            start_time: Unix timestamp for start time
            end_time: Unix timestamp for end time
            
        Returns:
            List of outage dictionaries
        """
        try:
            # Using the correct parameter names: timefrom and timeto
            response = requests.get(
                f"https://api.pingdom.com/api/3.1/summary.outage/{check_id}",
                headers=self.headers,
                params={
                    "timefrom": start_time,
                    "timeto": end_time
                }
            )
            
            response.raise_for_status()  # Raise an exception for 4XX/5XX responses
            
            data = response.json()
            return data["summary"]["states"]
        except requests.exceptions.RequestException as e:
            print(f"API Request Error for check ID {check_id}: {e}")
            if hasattr(e, 'response') and e.response is not None:
                print(f"Response content: {e.response.text}")
            raise Exception(f"Failed to get outages: {str(e)}")
        except KeyError as e:
            print(f"Unexpected API response format for check ID {check_id}: {e}")
            print(f"Full response: {response.text}")
            raise Exception(f"API response missing expected data: {str(e)}")
    
    def get_average_response_time(self, check_id: int, start_time: int, end_time: int) -> Optional[float]:
        """
        Get average response time for a specific check within a time frame.
        
        Args:
            check_id: ID of the check
            start_time: Unix timestamp for start time
            end_time: Unix timestamp for end time
            
        Returns:
            Average response time in milliseconds, or None if data unavailable
        """
        try:
            response = requests.get(
                f"https://api.pingdom.com/api/3.1/summary.average/{check_id}",
                headers=self.headers,
                params={
                    "timefrom": start_time,
                    "timeto": end_time,
                    "includeuptime": "true"
                }
            )
            
            response.raise_for_status()
            
            data = response.json()
            # The API returns average response time in the summary
            if "summary" in data and "responsetime" in data["summary"]:
                avg_response = data["summary"]["responsetime"]["avgresponse"]
                return round(avg_response, 2)
            return None
        except requests.exceptions.RequestException as e:
            print(f"Warning: Could not fetch average response time for check ID {check_id}: {e}")
            return None
        except (KeyError, TypeError) as e:
            print(f"Warning: Unexpected response format for average response time: {e}")
            return None
    
    def get_uptime_stats(self, check_id: int, start_time: int, end_time: int) -> Dict[str, Any]:
        """
        Get uptime statistics for a specific check within a time frame.
        
        Args:
            check_id: ID of the check
            start_time: Unix timestamp for start time
            end_time: Unix timestamp for end time
            
        Returns:
            Dictionary with uptime percentage and total uptime, or empty dict if unavailable
        """
        try:
            response = requests.get(
                f"https://api.pingdom.com/api/3.1/summary.average/{check_id}",
                headers=self.headers,
                params={
                    "timefrom": start_time,
                    "timeto": end_time,
                    "includeuptime": "true"
                }
            )
            
            response.raise_for_status()
            
            data = response.json()
            uptime_stats = {}
            
            if "summary" in data:
                summary = data["summary"]
                
                # Get status information
                if "status" in summary:
                    status = summary["status"]
                    if "totalup" in status:
                        # Total uptime in seconds
                        total_uptime_seconds = status["totalup"]
                        uptime_stats["total_uptime_seconds"] = total_uptime_seconds
                        uptime_stats["total_uptime_hours"] = round(total_uptime_seconds / 3600, 2)
                    
                    if "totaldown" in status:
                        total_downtime_seconds = status["totaldown"]
                        uptime_stats["total_downtime_seconds"] = total_downtime_seconds
                        uptime_stats["total_downtime_hours"] = round(total_downtime_seconds / 3600, 2)
                    
                    # Calculate uptime percentage
                    if "totalup" in status and "totaldown" in status:
                        total_up = status["totalup"]
                        total_down = status["totaldown"]
                        total_time = total_up + total_down
                        if total_time > 0:
                            uptime_percentage = (total_up / total_time) * 100
                            uptime_stats["uptime_percentage"] = round(uptime_percentage, 4)
            
            return uptime_stats
        except requests.exceptions.RequestException as e:
            print(f"Warning: Could not fetch uptime stats for check ID {check_id}: {e}")
            return {}
        except (KeyError, TypeError) as e:
            print(f"Warning: Unexpected response format for uptime stats: {e}")
            return {}
    
    def process_site(self, site_name: str, start_date: str, end_date: str, output_dir: str = None) -> Dict[str, Any]:
        """
        Process a single site and generate its downtime report.
        
        Args:
            site_name: Name of the site
            start_date: Start date in format 'YYYY-MM-DD'
            end_date: End date in format 'YYYY-MM-DD'
            output_dir: Directory for output files
            
        Returns:
            Dictionary with results of processing
        """
        result = {
            "site_name": site_name,
            "success": False,
            "downtimes": [],
            "output_file": None,
            "error": None,
            "avg_response_time": None,
            "uptime_stats": {}
        }
        
        try:
            # Convert dates to timestamps (end of day for end_date)
            start_timestamp = int(datetime.strptime(start_date, "%Y-%m-%d").timestamp())
            end_timestamp = int(datetime.strptime(f"{end_date} 23:59:59", "%Y-%m-%d %H:%M:%S").timestamp())
            
            # Find check ID
            check_id = self.find_check_id(site_name)
            
            if not check_id:
                result["error"] = f"Site '{site_name}' not found in your Pingdom account."
                return result
            
            # Get outages
            outages = self.get_outages(check_id, start_timestamp, end_timestamp)
            
            # Get average response time
            avg_response_time = self.get_average_response_time(check_id, start_timestamp, end_timestamp)
            result["avg_response_time"] = avg_response_time
            
            # Get uptime statistics
            uptime_stats = self.get_uptime_stats(check_id, start_timestamp, end_timestamp)
            result["uptime_stats"] = uptime_stats
            
            # Filter to only include down states
            downtimes = [outage for outage in outages if outage["status"] == "down"]
            result["downtimes"] = downtimes
            
            # Export to CSV if there are downtimes
            if downtimes:
                # Clean up site_name for filename (remove http:// etc.)
                clean_site_name = site_name.replace("http://", "").replace("https://", "").replace("/", "_")
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                
                if output_dir:
                    os.makedirs(output_dir, exist_ok=True)
                    output_file = os.path.join(output_dir, f"{clean_site_name}_downtime_report_{timestamp}.csv")
                else:
                    output_file = f"{clean_site_name}_downtime_report_{timestamp}.csv"
                
                self.export_to_csv(downtimes, site_name, output_file)
                result["output_file"] = output_file
            
            result["success"] = True
            return result
            
        except Exception as e:
            result["error"] = str(e)
            return result
    
    def generate_multi_site_report(self, site_names: List[str], start_date: str, end_date: str, 
                                 output_dir: str = None, max_workers: int = 5) -> List[Dict[str, Any]]:
        """
        Generate downtime reports for multiple sites concurrently.
        
        Args:
            site_names: List of site names
            start_date: Start date in format 'YYYY-MM-DD'
            end_date: End date in format 'YYYY-MM-DD'
            output_dir: Directory for output files
            max_workers: Maximum number of concurrent workers
            
        Returns:
            List of result dictionaries, one per site
        """
        results = []
        
        # Pre-cache checks to avoid multiple API calls
        self.get_checks()
        
        # Process sites concurrently
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_site = {
                executor.submit(self.process_site, site, start_date, end_date, output_dir): site
                for site in site_names
            }
            
            for future in concurrent.futures.as_completed(future_to_site):
                site = future_to_site[future]
                try:
                    result = future.result()
                    results.append(result)
                    
                    # Print status
                    if result["success"]:
                        avg_resp = result.get("avg_response_time")
                        resp_info = f", Avg Response: {avg_resp}ms" if avg_resp is not None else ""
                        
                        uptime_stats = result.get("uptime_stats", {})
                        uptime_pct = uptime_stats.get("uptime_percentage")
                        uptime_info = f", Uptime: {uptime_pct}%" if uptime_pct is not None else ""
                        
                        if result["downtimes"]:
                            print(f"✓ {site}: {len(result['downtimes'])} downtimes found{resp_info}{uptime_info}, saved to {result['output_file']}")
                        else:
                            print(f"✓ {site}: No downtimes found in the specified period{resp_info}{uptime_info}")
                    else:
                        print(f"✗ {site}: Error - {result['error']}")
                        
                except Exception as e:
                    print(f"✗ {site}: Processing failed - {str(e)}")
                    results.append({
                        "site_name": site,
                        "success": False,
                        "error": str(e)
                    })
        
        return results
    
    def export_to_csv(self, downtimes: List[Dict[str, Any]], site_name: str, output_file: str = None) -> str:
        """
        Export downtime data to a CSV file.
        
        Args:
            downtimes: List of downtime incidents
            site_name: Name of the site
            output_file: Optional output file name
            
        Returns:
            Path to the output file
        """
        if not output_file:
            # Clean up site_name for filename (remove http:// etc.)
            clean_site_name = site_name.replace("http://", "").replace("https://", "").replace("/", "_")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"{clean_site_name}_downtime_report_{timestamp}.csv"
        
        with open(output_file, 'w', newline='') as csvfile:
            fieldnames = ['Start Time', 'End Time', 'Duration (minutes)', 'Status']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            
            for downtime in downtimes:
                # Using the correct field names from the API response
                start_time = datetime.fromtimestamp(downtime["timefrom"]).strftime('%Y-%m-%d %H:%M:%S')
                end_time = datetime.fromtimestamp(downtime["timeto"]).strftime('%Y-%m-%d %H:%M:%S')
                duration_mins = round((downtime["timeto"] - downtime["timefrom"]) / 60, 2)
                
                writer.writerow({
                    'Start Time': start_time,
                    'End Time': end_time,
                    'Duration (minutes)': duration_mins,
                    'Status': downtime["status"]
                })
        
        return output_file
    
    def generate_summary_report(self, results: List[Dict[str, Any]], output_file: str = None) -> str:
        """
        Generate a summary report of all sites.
        
        Args:
            results: List of result dictionaries from generate_multi_site_report
            output_file: Optional output file name
            
        Returns:
            Path to the summary file
        """
        if not output_file:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"pingdom_summary_report_{timestamp}.csv"
        
        with open(output_file, 'w', newline='') as csvfile:
            fieldnames = ['Site', 'Status', 'Uptime %', 'Uptime (hours)', 'Downtime Incidents', 'Total Downtime (minutes)', 'Avg Response Time (ms)', 'Output File', 'Error']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            
            for result in results:
                site_name = result["site_name"]
                success = result["success"]
                avg_response_time = result.get("avg_response_time", "N/A")
                uptime_stats = result.get("uptime_stats", {})
                uptime_percentage = uptime_stats.get("uptime_percentage", "N/A")
                uptime_hours = uptime_stats.get("total_uptime_hours", "N/A")
                
                if success and "downtimes" in result:
                    downtimes = result["downtimes"]
                    incidents = len(downtimes)
                    total_downtime = sum([(d["timeto"] - d["timefrom"]) for d in downtimes]) / 60
                    total_downtime = round(total_downtime, 2)
                    output_file_name = result.get("output_file", "")
                    error = ""
                else:
                    incidents = 0
                    total_downtime = 0
                    output_file_name = ""
                    error = result.get("error", "Unknown error")
                
                writer.writerow({
                    'Site': site_name,
                    'Status': "Success" if success else "Failed",
                    'Uptime %': uptime_percentage if uptime_percentage != "N/A" else "N/A",
                    'Uptime (hours)': uptime_hours if uptime_hours != "N/A" else "N/A",
                    'Downtime Incidents': incidents,
                    'Total Downtime (minutes)': total_downtime,
                    'Avg Response Time (ms)': avg_response_time if avg_response_time is not None else "N/A",
                    'Output File': output_file_name,
                    'Error': error
                })
        
        return output_file

def get_date_input(prompt, default=None):
    """Helper function to get a valid date input"""
    while True:
        date_str = input(f"{prompt} (YYYY-MM-DD)" + (f" [default: {default}]" if default else "") + ": ")
        if not date_str and default:
            return default
        try:
            # Validate the date format
            datetime.strptime(date_str, "%Y-%m-%d")
            return date_str
        except ValueError:
            print("Invalid date format. Please use YYYY-MM-DD format.")

def main():
    """
    Main function to get user inputs and run the downtime report.
    """
    print("=" * 60)
    print("Pingdom Downtime Tracker - Multiple Sites Version")
    print("=" * 60)
    
    # Get API token (optionally masked)
    api_token = getpass.getpass("Enter your Pingdom API token: ")
    
    # Get sites
    target_urls_input = input("Enter the target URLs/site names separated by commas: ")
    sites = [url.strip() for url in target_urls_input.split(",")]
    
    # Get date range
    today = datetime.now().strftime("%Y-%m-%d")
    thirty_days_ago = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    
    start_date = get_date_input(f"Enter start date", default=thirty_days_ago)
    end_date = get_date_input(f"Enter end date", default=today)
    
    # Get output directory
    output_dir = input("Enter output directory (press Enter for current directory): ")
    if not output_dir:
        output_dir = "reports"  # Default to 'reports' folder
    
    # Get max workers
    max_workers_input = input("Enter maximum number of concurrent workers [default: 5]: ")
    try:
        max_workers = int(max_workers_input) if max_workers_input else 5
    except ValueError:
        print("Invalid number. Using default of 5 workers.")
        max_workers = 5
    
    # Ask for summary report
    generate_summary = input("Generate a summary report? (y/n) [default: y]: ").lower()
    generate_summary = generate_summary != "n"  # Default to yes
    
    try:
        print("\nInitializing Pingdom Downtime Tracker...")
        tracker = PingdomDowntimeTracker(api_token)
        
        print(f"Generating downtime reports for {len(sites)} sites from {start_date} to {end_date}...")
        results = tracker.generate_multi_site_report(
            sites, 
            start_date, 
            end_date, 
            output_dir,
            max_workers
        )
        
        # Count successes and failures
        successes = sum(1 for r in results if r["success"])
        failures = len(results) - successes
        
        # Count total downtimes
        total_incidents = sum(len(r.get("downtimes", [])) for r in results if r["success"])
        
        print(f"\nProcessing complete: {successes} succeeded, {failures} failed.")
        print(f"Total downtime incidents found: {total_incidents}")
        
        # Generate summary report if requested
        if generate_summary and results:
            summary_file = tracker.generate_summary_report(results)
            print(f"\nSummary report generated: {summary_file}")
        
    except Exception as e:
        print(f"Error: {str(e)}")
    
    print("\nPress Enter to exit...")
    input()

if __name__ == "__main__":
    main()