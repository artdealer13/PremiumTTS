"""Yandex SpeechKit API client"""
import time
import requests
import jwt
import logging
from typing import Dict, Any
from requests.adapters import HTTPAdapter
try:
    from urllib3.util.retry import Retry
except ImportError:
    from requests.packages.urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

class YandexClient:
    """Client for Yandex SpeechKit TTS API"""
    
    IAM_URL = "https://iam.api.cloud.yandex.net/iam/v1/tokens"
    TTS_URL = "https://tts.api.cloud.yandex.net/speech/v1/tts:synthesize"
    
    def __init__(self, service_account: Dict[str, Any]):
        self.service_account = service_account
        self._iam_token = None
        self._token_expires = 0
        
        # Setup session with retry strategy
        self.session = requests.Session()
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["POST", "GET"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
    
    async def get_iam_token(self) -> str:
        """Get or refresh IAM token"""
        now = int(time.time())
        
        # Return cached token if still valid
        if self._iam_token and now < self._token_expires:
            return self._iam_token
        
        # Generate new token
        payload = {
            "aud": self.IAM_URL,
            "iss": self.service_account["service_account_id"],
            "iat": now,
            "exp": now + 360
        }
        
        encoded_jwt = jwt.encode(
            payload,
            self.service_account["private_key"],
            algorithm="PS256",
            headers={"kid": self.service_account["id"]}
        )
        
        try:
            response = self.session.post(
                self.IAM_URL,
                headers={"Content-Type": "application/json"},
                json={"jwt": encoded_jwt},
                timeout=10
            )
            response.raise_for_status()
        except requests.exceptions.Timeout:
            logger.error("IAM token request timeout")
            raise Exception("IAM token request timeout - Yandex API не отвечает")
        except requests.exceptions.RequestException as e:
            logger.error(f"IAM token request failed: {e}")
            raise Exception(f"Failed to get IAM token: {e}")
        
        self._iam_token = response.json()["iamToken"]
        self._token_expires = now + 350  # Refresh before expiry
        return self._iam_token
    
    def synthesize(self, text: str, voice: str, language: str, format: str, 
                   sample_rate: str, folder_id: str, iam_token: str) -> bytes:
        """Synthesize text to speech with error handling and retry"""
        headers = {
            "Authorization": f"Bearer {iam_token}",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        
        data = {
            "text": text,
            "lang": language,
            "voice": voice,
            "format": format,
            "sampleRateHertz": sample_rate,
            "folderId": folder_id
        }
        
        try:
            response = self.session.post(
                self.TTS_URL, 
                headers=headers, 
                data=data, 
                timeout=60  # Longer timeout for synthesis
            )
            
            if response.status_code != 200:
                error_msg = response.text[:200] if response.text else "Unknown error"
                logger.error(f"TTS API error {response.status_code}: {error_msg}")
                raise Exception(f"TTS API error: {response.status_code} - {error_msg}")
            
            if not response.content:
                raise Exception("Empty response from TTS API")
            
            return response.content
            
        except requests.exceptions.Timeout:
            logger.error("TTS synthesis timeout")
            raise Exception("TTS synthesis timeout - Yandex API не отвечает (возможно, текст слишком длинный)")
        except requests.exceptions.RequestException as e:
            logger.error(f"TTS synthesis request failed: {e}")
            raise Exception(f"TTS synthesis failed: {e}")
