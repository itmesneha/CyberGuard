import requests
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

class DriftCatcherClient:
    """Client for interacting with DriftCatcher API"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip('/')
        
    def check_drift(self, csv_path: str) -> Optional[Dict[str, Any]]:
        """
        Check for drift by uploading a CSV file to the DriftCatcher API
        
        Args:
            csv_path: Path to the CSV file to check for drift
            
        Returns:
            Dictionary with drift results including PSI, decision, and notes
            Returns None if request fails
        """
        try:
            with open(csv_path, 'rb') as f:
                files = {'file': (csv_path.split('/')[-1], f, 'text/csv')}
                response = requests.post(
                    f"{self.base_url}/drift/check",
                    files=files,
                    timeout=30
                )
                response.raise_for_status()
                return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"DriftCatcher API request failed: {e}")
            return None
        except Exception as e:
            logger.error(f"Error checking drift: {e}")
            return None
    
    def get_drift_status(self) -> Optional[Dict[str, Any]]:
        """Get current drift detection status from the API"""
        try:
            response = requests.get(f"{self.base_url}/drift/status", timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Error getting drift status: {e}")
            return None
    
    def health_check(self) -> bool:
        """Check if the DriftCatcher API is healthy"""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            return response.status_code == 200
        except Exception:
            return False
