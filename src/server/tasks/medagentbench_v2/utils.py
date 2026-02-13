import requests


def _normalize_fhir_sort_for_hapi(url):
    """
    Rewrite _sort parameter values to match HAPI FHIR search parameter names.
    HAPI uses Search Parameter codes for _sort; e.g. Observation uses 'date'
    not 'effectiveDateTime'. This avoids HAPI-1194 400 errors when the agent
    (or function docs) use effectiveDateTime.

    Benchmark comparability: This is a server-environment compatibility fix.
    The semantic request (sort Observation by effective date) is unchanged;
    we do not alter the task, prompt, or evaluation. Results remain comparable.
    """
    # Observation: effectiveDateTime -> date (HAPI valid _sort for Observation)
    if "_sort=-effectiveDateTime" in url:
        url = url.replace("_sort=-effectiveDateTime", "_sort=-date")
    if "_sort=effectiveDateTime" in url:
        url = url.replace("_sort=effectiveDateTime", "_sort=date")
    return url


def verify_fhir_server(fhir_api_base):
    """
    Verify connection to FHIR server. Returns True if everything is good
    """
    res = send_get_request(f'{fhir_api_base}metadata')
    if res.get('status_code', 0) != 200:
        return False
    return True

def send_get_request(url, params=None, headers=None):
    """
    Sends a GET HTTP request to the given URL.

    Args:
        url (str): The URL to send the GET request to.
        params (dict, optional): Query parameters to include in the request. Defaults to None.
        headers (dict, optional): HTTP headers to include in the request. Defaults to None.

    Returns:
        dict: A dictionary containing the response's status code and data.

    Raises:
        requests.exceptions.RequestException: If an error occurs during the request.
    """
    try:
        response = requests.get(url, params=params, headers=headers)
        response.raise_for_status()  # Raises an HTTPError if the response code is 4xx or 5xx
        return {
            "status_code": response.status_code,
            "data": response.json() if response.headers.get('Content-Type') == 'application/json' else response.text
        }
    except Exception as e:
        return {"error": str(e)}
