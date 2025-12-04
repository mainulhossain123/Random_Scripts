<?php

function perform_pingdom_check($api_key, $target_url, $csv_file) {
    $url = "https://api.pingdom.com/api/3.1/single?type=http&host={$target_url}";
    $headers = [
        "Authorization: Bearer {$api_key}"
    ];

    $ch = curl_init();
    curl_setopt($ch, CURLOPT_URL, $url);
    curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);

    $response = curl_exec($ch);
    $http_status = curl_getinfo($ch, CURLINFO_HTTP_CODE);

    if ($http_status === 200) {
        $result_data = json_decode($response, true)['result'];
        if (!empty($result_data)) {
            $status = $result_data['status'] ?? 'N/A';
            $probedesc = $result_data['probedesc'] ?? 'N/A';
            $statusdesc = $result_data['statusdesc'] ?? 'N/A';
            $statusdesclong = $result_data['statusdesclong'] ?? 'N/A';
            fputcsv($csv_file, [$target_url, $status, $probedesc, $statusdesc, $statusdesclong]);
        } else {
            fputcsv($csv_file, [$target_url, "No result returned"]);
        }
    } else {
        fputcsv($csv_file, [$target_url, "Error: HTTP status code {$http_status}"]);
    }

    curl_close($ch);
}

function main($api_key, $target_urls) {
    $csv_file = fopen('pingdom_results.csv', 'w');
    fputcsv($csv_file, ['Target URL', 'Status', 'Probe Description', 'Status Description', 'Long Status Description']);
    
    foreach ($target_urls as $target_url) {
        perform_pingdom_check($api_key, $target_url, $csv_file);
    }
    
    fclose($csv_file);
}

// Example usage
$api_key = 'zEbEAu_VNxQWBkenvLetuQrwhYgm_F0srrpcRLjjAZ-3aKMGO5nK1pRn5vNWeylI6TupRp4';
$target_urls_input = readline("Enter the target URLs separated by commas: ");
$target_urls = array_map('trim', explode(',', $target_urls_input));

main($api_key, $target_urls);
?>
