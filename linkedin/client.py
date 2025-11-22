"""LinkedIn API client for publishing posts."""
import requests
from typing import Dict, Optional
from datetime import datetime

from app.config import settings
from app.telemetry import get_logger

logger = get_logger(__name__)


class LinkedInPermissionsError(Exception):
    """Raised when LinkedIn API permissions are insufficient."""
    pass


def publish_post(text: str) -> Dict:
    """Publish a post to LinkedIn."""
    if not settings.linkedin_access_token or not settings.linkedin_organic_urn:
        raise LinkedInPermissionsError("LinkedIn credentials not configured")
    
    try:
        url = "https://api.linkedin.com/v2/ugcPosts"
        
        headers = {
            "Authorization": f"Bearer {settings.linkedin_access_token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0"
        }
        
        payload = {
            "author": settings.linkedin_organic_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {
                        "text": text
                    },
                    "shareMediaCategory": "NONE"
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
            }
        }
        
        response = requests.post(url, json=payload, headers=headers)
        response.raise_for_status()
        
        result = response.json()
        post_id = result.get("id", "")
        
        logger.info("Post published to LinkedIn", post_id=post_id, char_count=len(text))
        
        return {
            "id": post_id,
            "status": "published",
            "published_at": datetime.utcnow().isoformat()
        }
        
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 403:
            raise LinkedInPermissionsError("Insufficient LinkedIn API permissions")
        else:
            logger.error("LinkedIn API error", status_code=e.response.status_code, error=str(e))
            raise
    
    except Exception as e:
        logger.error("Failed to publish to LinkedIn", error=str(e))
        raise


def get_profile_info() -> Optional[Dict]:
    """Get LinkedIn profile information."""
    if not settings.linkedin_access_token:
        return None
    
    try:
        url = "https://api.linkedin.com/v2/people/~"
        headers = {
            "Authorization": f"Bearer {settings.linkedin_access_token}",
            "Content-Type": "application/json"
        }
        
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        
        return response.json()
        
    except Exception as e:
        logger.error("Failed to get LinkedIn profile", error=str(e))
        return None